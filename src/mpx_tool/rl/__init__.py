"""RL skills: walk policies trained in simulation, run by the robot's ESP32.

A policy folder (``policy.npz`` + its ``<robot>_contract.json``, as
mini_pupper_4_rl's ``python -m mp4_rl.common.export`` writes it) is packed
into one ``.mpxp`` file (:func:`export_policy`), uploaded to the robot
(``POST /v1/policy/upload``) and run there (``/v1/policy``). See
docs/RL_SKILLS.md.
"""

from __future__ import annotations

import importlib.resources
import importlib.util
import json
from pathlib import Path

ROBOTS = ("sku1", "sku2")


class ExportError(Exception):
    """The policy folder cannot be packed (missing file, unknown robot)."""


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
) -> Path:
    """Pack a policy folder into a .mpxp file the robot runs. Returns the file."""
    pdir = Path(policy_dir)
    if not (pdir / "policy.npz").is_file():
        raise ExportError(f"{pdir} has no policy.npz: give the exported policy folder (…/policies/sku2)")
    if importlib.util.find_spec("numpy") is None:
        raise ExportError('mpx rl export needs numpy:  pip install "mpx[rl]"')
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
    try:
        export_mpxp.main(argv)
    except SystemExit as e:  # the exporter reports refusals with SystemExit("reason")
        if e.code not in (None, 0):
            raise ExportError(str(e.code)) from None
    return out_path
