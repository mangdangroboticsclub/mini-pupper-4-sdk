"""RL skills: policies trained in simulation, run by the robot's ESP32.

A policy folder (``policy.npz`` + its ``<robot>_contract.json``, as
mini_pupper_4_rl's ``python -m mp4_rl.common.export`` writes it) is packed
into one ``.mpxp`` file (:func:`export_policy`), uploaded to the robot
(``POST /v1/policy/upload``) and run there (``/v1/policy``). See
docs/rl/EXPORT.md and docs/rl/ROBOT.md.

Any skill, not only walks: the file says which inputs the network reads and
how the robot runs it (a walk, a one-shot motion such as a jump, a get-up),
so a new skill needs no firmware change (the firmware's
docs/RL_SKILL_CONTRACT.md). The policy's meta says it (``kind``, and for a
new kind ``skill``: ``mode``, ``length_s``, ...), or :data:`SKILL_OPTIONS`
passed to :func:`export_policy`.
"""

from __future__ import annotations

import hashlib
import importlib.resources
import importlib.util
import json
import struct
import zlib
from pathlib import Path

ROBOTS = ("sku1", "sku2")
POLICY_HEADER_SIZE = 640
MAX_POLICY_BYTES = 2 * 1024 * 1024
# The .mpxp container versions the firmware runs: 1 (walks, get-ups, climbs) and 2 (1 + the skill block, the
# default of `mpx rl export`; docs/rl/EXPORT.md "Continuous, one-shot and get-up skills").
FORMAT_VERSIONS = (1, 2)
# Format 2's skill block, the last SKILL_BLOCK_BYTES of the file (firmware docs/RL_SKILL_CONTRACT.md)
SKILL_BLOCK_BYTES = 340
SKILL_MAGIC = b"SKL1"
SKILL_MODES = {0: "continuous", 1: "oneshot", 2: "after_fall"}
SKILL_CONTROLS = {0: "stick", 1: "forward", 2: "start_stop"}

# export_policy(**skill): the exporter's skill options (export_mpxp.py --mode ...), keyword -> flag
SKILL_OPTIONS = {
    "mode": "--mode",               # continuous | oneshot | after_fall
    "title": "--title",
    "summary": "--summary",
    "length": "--length",           # a one-shot's motion, s
    "settle": "--settle",
    "hold_in": "--hold-in",
    "tilt_grace": "--tilt-grace",
    "tilt_limit": "--tilt-limit",
    "max_seconds": "--max-seconds",
    "command": "--command",         # a one-shot's: none | velocity
    "controls": "--controls",       # stick | forward | start_stop
    "inputs": "--inputs",           # "gyro,gravity,phase,joint_pos,joint_vel,prev_action"
    "format": "--format",           # 2 (default) | 1 for firmware from before the skill contract
}


class ExportError(Exception):
    """The policy folder cannot be packed (missing file, unknown robot)."""


class PolicyValidationError(ValueError):
    """An .mpxp file is not a complete, supported policy container."""


def _skill_block(data: bytes) -> dict[str, object]:
    """Format 2: the skill block's title, summary, mode, controls and motion length (the last 340 bytes)."""
    blk = data[-SKILL_BLOCK_BYTES:]
    if len(data) < POLICY_HEADER_SIZE + SKILL_BLOCK_BYTES or blk[:4] != SKILL_MAGIC:
        raise PolicyValidationError("Invalid .mpxp format 2 policy: its skill block is missing")
    mode, _command, controls = struct.unpack_from("<3I", blk, 140)
    length_s = struct.unpack_from("<f", blk, 156)[0]
    if mode not in SKILL_MODES or controls not in SKILL_CONTROLS:
        raise PolicyValidationError(f"Invalid .mpxp skill block: mode {mode}, controls {controls}")
    try:
        title = blk[12:44].split(b"\0", 1)[0].decode("utf-8")
        summary = blk[44:140].split(b"\0", 1)[0].decode("utf-8")
    except UnicodeDecodeError as e:
        raise PolicyValidationError("Invalid .mpxp skill block title or summary") from e
    return {"title": title, "summary": summary, "mode": SKILL_MODES[mode], "controls": SKILL_CONTROLS[controls],
            "length_s": round(float(length_s), 3)}


def policy_kind(flags: int, skill: dict[str, object] | None) -> str:
    """The marketplace kind: getup (GETUP flag), climb (CLIMB flag), oneshot (a format 2 one-shot motion: a hop,
    a jump), else walk. The gateway derives the same from the bytes."""
    if flags & 2:
        return "getup"
    if flags & 8:
        return "climb"
    if skill and skill.get("mode") == "oneshot":
        return "oneshot"
    return "walk"


def inspect_policy(path: str | Path) -> dict[str, object]:
    """Validate an MPXP envelope (format 1 or 2) and return its marketplace metadata.

    This deliberately uses only the stdlib so manifest generation and publish
    do not need the RL/numpy extra. The robot remains the authority on network
    semantics; this checks container integrity and compatibility metadata.
    """
    policy_path = Path(path)
    try:
        data = policy_path.read_bytes()
    except OSError as e:
        raise PolicyValidationError(f"Cannot read policy {policy_path}: {e}") from e
    if len(data) < POLICY_HEADER_SIZE:
        raise PolicyValidationError(f"Invalid .mpxp policy {policy_path}: truncated header")
    if len(data) > MAX_POLICY_BYTES:
        raise PolicyValidationError(
            f"Policy too large ({len(data)} bytes) — max is {MAX_POLICY_BYTES} bytes (2 MB)"
        )
    if data[:4] != b"MPXP":
        raise PolicyValidationError(f"Invalid .mpxp policy {policy_path}: missing MPXP magic")

    format_version, declared_size, expected_crc = struct.unpack_from("<III", data, 4)
    if format_version not in FORMAT_VERSIONS:
        raise PolicyValidationError(
            f"Unsupported .mpxp format version {format_version}; expected one of {', '.join(map(str, FORMAT_VERSIONS))}"
        )
    if declared_size != len(data):
        raise PolicyValidationError(
            f"Invalid .mpxp size: header says {declared_size} bytes, file has {len(data)}"
        )
    actual_crc = zlib.crc32(data[16:]) & 0xFFFFFFFF
    if actual_crc != expected_crc:
        raise PolicyValidationError("Invalid .mpxp checksum: the file is corrupt or incomplete")

    try:
        name = data[16:64].split(b"\0", 1)[0].decode("utf-8")
        robot = data[64:80].split(b"\0", 1)[0].decode("ascii")
    except UnicodeDecodeError as e:
        raise PolicyValidationError("Invalid .mpxp policy name or robot metadata") from e
    if not name:
        raise PolicyValidationError("Invalid .mpxp policy: empty policy name")
    if robot not in ROBOTS:
        raise PolicyValidationError(f"Unsupported .mpxp robot {robot!r}; expected sku1 or sku2")

    flags = struct.unpack_from("<I", data, 124)[0]
    skill = _skill_block(data) if format_version == 2 else None
    return {
        "name": name,
        "robot": robot,
        "kind": policy_kind(flags, skill),
        "format_version": format_version,
        "flags": flags,
        "skill": skill,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def bundled_mount() -> Path:
    """The IMU mounting of the MP4 ESP32 board (the same board in SKU1 and SKU2)."""
    return Path(str(importlib.resources.files("mpx_tool.rl") / "data" / "imu_mount.json"))


def find_contract(policy_dir: Path) -> Path:
    """The calibration contract exported next to the policy (``sku2_contract.json`` ...)."""
    found = sorted(policy_dir.glob("*_contract.json"))
    if len(found) == 1:
        return found[0]
    if not found:
        raise ExportError(
            f"no *_contract.json in {policy_dir}: export the policy with mini_pupper_4_rl "
            "(python -m mp4_rl.common.export ...), or pass --contract"
        )
    raise ExportError(f"several contracts in {policy_dir} ({', '.join(p.name for p in found)}): pass --contract")


def detect_robot(policy_dir: Path, contract: Path) -> str | None:
    """sku1 / sku2: the policy's metadata, else the contract's file name."""
    try:
        import numpy as np

        meta = json.loads(str(np.load(policy_dir / "policy.npz", allow_pickle=False)["meta"]))
        robot = meta.get("robot")
        if robot:
            return "sku1" if robot.startswith("sku1") else robot
    except Exception:  # unreadable here: export_mpxp reports it properly
        pass
    for robot in ROBOTS:
        if contract.name.startswith(robot):
            return robot
    return None


def default_name(policy_dir: Path) -> str:
    """``…/skills/walker/policies/sku2`` -> ``walker_sku2``; otherwise the folder's name (max 47 characters)."""
    policy_dir = policy_dir.resolve()   # "policies/sku2" given from inside the skill's folder
    if policy_dir.parent.name == "policies":
        return f"{policy_dir.parent.parent.name}_{policy_dir.name}"[:47]
    return policy_dir.name[:47]


def export_policy(
    policy_dir: str | Path,
    out: str | Path,
    robot: str | None = None,
    name: str | None = None,
    contract: str | Path | None = None,
    mount: str | Path | None = None,
    on_stand: bool | None = None,
    **skill,
) -> Path:
    """Pack a policy folder into a .mpxp file the robot runs. Returns the file.

    ``skill``: what the policy's meta does not say (see :data:`SKILL_OPTIONS`), e.g. ``mode="oneshot",
    length=1.2, title="Jump"`` for a kind of skill the exporter does not know. ``on_stand``: the app asks to lift
    the robot onto a stand first (default: one-shots)."""
    unknown = sorted(set(skill) - set(SKILL_OPTIONS))
    if unknown:
        raise ExportError(f"unknown skill option(s): {', '.join(unknown)} (one of {', '.join(SKILL_OPTIONS)})")
    pdir = Path(policy_dir)
    if not (pdir / "policy.npz").is_file():
        raise ExportError(f"{pdir} has no policy.npz: give the exported policy folder (…/policies/sku2)")
    if importlib.util.find_spec("numpy") is None:
        raise ExportError('mpx rl export needs numpy:  pip install "mpx-sdk[rl]"')
    from mpx_tool.rl import export_mpxp

    contract_path = Path(contract) if contract else find_contract(pdir)
    robot = robot or detect_robot(pdir, contract_path)
    if robot not in ROBOTS:
        raise ExportError("cannot tell which robot the policy is for: pass --robot sku1 or sku2")
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    argv = [
        str(pdir),
        "--contract", str(contract_path),
        "--mount", str(mount or bundled_mount()),
        "--robot", robot,
        "--out", str(out_path),
    ]
    argv += ["--name", name or default_name(pdir)]
    for key, value in skill.items():
        if value is not None:
            argv += [SKILL_OPTIONS[key], str(value)]
    if on_stand is not None:
        argv.append("--on-stand" if on_stand else "--no-stand")
    try:
        export_mpxp.main(argv)
    except SystemExit as e:  # the exporter reports refusals with SystemExit("reason")
        if e.code not in (None, 0):
            raise ExportError(str(e.code)) from None
    return out_path
