"""Move manifest compatibility fields, feature auto-detection and WASM metadata.

Move manifests extend the shared store listing with family-owned fields:

- ``robots``: compatible robot models, a non-empty subset of ``["4", "4P", "4Q"]``
- ``abi``: host ABI version, kept in sync with the installed SDK's ``MPX_ABI_VERSION``
- ``timeout_ms``: watchdog timeout in milliseconds (``0`` = unlimited, default 60000)
- ``features``: capabilities auto-detected from the compiled module's imports

``mpx move build`` and ``mpx publish`` synchronize those fields and embed the
relevant metadata as an ``"mpx"`` custom section in the ``.wasm`` so the firmware
skill registry and watchdog pick them up without sidecar files.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

ROBOT_MODELS = ("4", "4P", "4Q")
DEFAULT_ROBOTS = ["4", "4P", "4Q"]
DEFAULT_TIMEOUT_MS = 60000
MAX_TIMEOUT_MS = 2_147_483_647
MPX_SECTION_NAME = "mpx"

FEATURE_ORDER = (
    "motion",
    "servos",
    "imu",
    "display",
    "audio",
    "microphone",
    "network",
    "filesystem",
    "rl",
)

# Each feature lists the host functions that use that capability. A function may
# belong to more than one feature (e.g. URL audio streaming uses both audio and
# network). Basic clock/log/param/trace helpers are deliberately not features so
# ``features`` only describes hardware and service capabilities.
_FEATURE_FUNCTIONS: dict[str, tuple[str, ...]] = {
    "motion": (
        "robot_gait", "robot_get_mode", "robot_set_body_pose",
        "robot_set_attitude_speed", "robot_set_attitude_speed_xyz",
        "robot_set_config", "robot_get_period", "robot_get_height",
        "robot_get_up_height", "robot_get_stride", "robot_get_tilt",
        "robot_ik_fr", "robot_ik_fl", "robot_ik_rr", "robot_ik_rl",
        "mpx_control_take", "mpx_control_release", "mpx_control_owner",
        "mpx_drive", "mpx_drive_stop", "mpx_set_walk_speed", "mpx_get_walk_speed",
        "mpx_foot", "mpx_set_all_servo_speed", "mpx_reset_offsets",
        "mpx_overlay", "mpx_overlay_get", "mpx_overlay_clear",
    ),
    "servos": (
        "robot_set_servo_angle", "robot_flush", "robot_set_servo_speed",
        "robot_set_servo_current", "robot_get_servo_current",
        "robot_read_position", "robot_read_angle_cdeg", "robot_read_speed",
        "robot_read_load", "robot_read_voltage", "robot_read_temperature",
        "robot_read_moving", "robot_read_current",
        "robot_set_offset", "robot_get_offset", "robot_ping_servo",
        "servo_lock", "servo_unlock", "servo_is_locked", "servo_set_gain",
        "servo_get_gain", "servo_save_config", "servo_restore_config",
        "servo_stage", "servo_commit", "servo_write_all", "servo_read",
        "servo_read_all", "servo_poll", "servo_direct", "servo_scan",
        "mpx_read_temperature_c", "mpx_board_scale_dd",
    ),
    "imu": ("robot_imu_read", "robot_imu_print"),
    "display": (
        "display_width", "display_height", "display_rgb", "display_clear",
        "display_pixel", "display_rect", "display_circle", "display_line",
        "display_arc", "display_text", "display_blit", "display_show",
        "display_face", "display_show_text", "display_show_emotion",
        "display_set_colors", "display_set_brightness",
    ),
    "audio": (
        "music_play", "music_stop", "mpx_audio_play_file", "mpx_audio_stream_url",
    ),
    "microphone": ("mpx_mic_start", "mpx_mic_read", "mpx_mic_stop"),
    "network": ("mpx_http_get", "mpx_http_post", "mpx_audio_stream_url"),
    "filesystem": ("fs_read", "fs_write", "fs_delete", "fs_exists", "fs_list", "fs_info"),
    "rl": ("mpx_rl_select", "mpx_rl_start", "mpx_rl_cmd", "mpx_rl_stop", "mpx_rl_status"),
}

_CORE_RUNTIME_FUNCTIONS = (
    "mpx_abi_version", "print", "robot_delay_ms", "mpx_millis", "mpx_sleep_until",
    "mpx_tick_every", "mpx_tick_stop", "mpx_trace", "mpx_param_f", "mpx_param_i",
    "robot_get_config", "robot_get_gait",
)

_FEATURE_SETS: dict[str, set[str]] = {}
for _feature, _names in _FEATURE_FUNCTIONS.items():
    for _name in _names:
        _FEATURE_SETS.setdefault(_name, set()).add(_feature)
HOST_FUNCTION_FEATURES: dict[str, frozenset[str]] = {
    k: frozenset(v) for k, v in _FEATURE_SETS.items()
}

# Informational minimum firmware ABI by when the symbol was introduced (used in
# inspect output only; the manifest's ``abi`` is the SDK's MPX_ABI_VERSION).
_ABI_V2_SYMBOLS = (
    "servo_lock", "servo_unlock", "servo_is_locked", "servo_set_gain",
    "servo_get_gain", "servo_save_config", "servo_restore_config",
    "servo_stage", "servo_commit", "servo_write_all", "servo_read",
    "servo_read_all", "servo_poll", "servo_direct", "servo_scan",
)
_ABI_V3_SYMBOLS = (
    "mpx_control_take", "mpx_control_release", "mpx_control_owner",
    "mpx_millis", "mpx_sleep_until", "mpx_drive", "mpx_drive_stop",
    "mpx_set_walk_speed", "mpx_get_walk_speed", "mpx_foot",
    "mpx_set_all_servo_speed", "mpx_reset_offsets", "mpx_read_temperature_c",
    "mpx_param_f", "mpx_param_i",
)
_ABI_V4_SYMBOLS = (
    "mpx_overlay", "mpx_overlay_get", "mpx_overlay_clear",
    "mpx_tick_every", "mpx_tick_stop", "mpx_trace",
)
_ABI_V6_SYMBOLS = (
    *_FEATURE_FUNCTIONS["display"], *_FEATURE_FUNCTIONS["filesystem"],
    "music_play", "music_stop", "robot_get_config", "robot_get_gait",
)


def _since_map() -> dict[str, int]:
    since = {name: 1 for name in (*_CORE_RUNTIME_FUNCTIONS, *HOST_FUNCTION_FEATURES.keys())}
    for version, names in (
        (2, _ABI_V2_SYMBOLS),
        (3, _ABI_V3_SYMBOLS),
        (4, _ABI_V4_SYMBOLS),
        (5, ("mpx_board_scale_dd",)),
        (6, _ABI_V6_SYMBOLS),
        (7, _FEATURE_FUNCTIONS["microphone"]),
        (8, ("mpx_audio_play_file", "mpx_audio_stream_url")),
        (9, ("mpx_http_get", "mpx_http_post")),
        (10, _FEATURE_FUNCTIONS["rl"]),
    ):
        for name in names:
            since[name] = version
    return since


HOST_FUNCTION_SINCE: dict[str, int] = _since_map()
KNOWN_HOST_FUNCTIONS = frozenset(HOST_FUNCTION_SINCE)


class WasmFormatError(ValueError):
    """Raised when a byte string is not a well-formed WebAssembly module."""


def sdk_abi_version() -> int:
    """Return ``MPX_ABI_VERSION`` from this SDK's bundled ``mpx_host.h``."""
    header = (files("mpx_tool.commands.resource.move") / "mpx_host.h").read_text(encoding="utf-8")
    match = re.search(r"^\s*#define\s+MPX_ABI_VERSION\s+(\d+)\s*$", header, re.MULTILINE)
    if not match:
        raise RuntimeError("MPX_ABI_VERSION not found in bundled mpx_host.h")
    return int(match.group(1))


def validate_robots(value: object) -> list[str]:
    """Validate and normalize a ``robots`` list into canonical model order."""
    if not isinstance(value, list) or not value:
        raise ValueError(f"'robots' must be a non-empty list drawn from {list(ROBOT_MODELS)}")
    normalized: set[str] = set()
    by_upper = {m.upper(): m for m in ROBOT_MODELS}
    for item in value:
        upper = item.strip().upper() if isinstance(item, str) else ""
        if upper not in by_upper:
            raise ValueError(f"Invalid robot model {item!r} in 'robots'; expected any of {list(ROBOT_MODELS)}")
        normalized.add(by_upper[upper])
    return [m for m in ROBOT_MODELS if m in normalized]


def validate_timeout_ms(value: object) -> int:
    """Validate ``timeout_ms``: integer 0..2^31-1, where 0 means no watchdog."""
    if isinstance(value, bool) or not isinstance(value, int) or not (0 <= value <= MAX_TIMEOUT_MS):
        raise ValueError(f"'timeout_ms' must be an integer between 0 and {MAX_TIMEOUT_MS} (0 = no timeout)")
    return value


def _read_uleb(buf: bytes, pos: int, end: int, max_bits: int = 32) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        if pos >= end or shift >= max_bits + 7:
            raise WasmFormatError("Malformed or truncated LEB128 integer in WASM module")
        byte = buf[pos]
        pos += 1
        result |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            return result, pos
        shift += 7


def _encode_uleb(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def _read_name(buf: bytes, pos: int, end: int) -> tuple[str, int]:
    length, pos = _read_uleb(buf, pos, end)
    if length > end - pos:
        raise WasmFormatError("Truncated name in WASM import/section")
    raw = buf[pos : pos + length]
    try:
        name = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise WasmFormatError("Non-UTF-8 name in WASM module") from e
    return name, pos + length


@dataclass(frozen=True)
class WasmImport:
    module: str
    name: str
    kind: int  # 0=func, 1=table, 2=memory, 3=global, 4=tag


def _skip_limits(buf: bytes, pos: int, end: int) -> int:
    flags, pos = _read_uleb(buf, pos, end)
    _, pos = _read_uleb(buf, pos, end, max_bits=64 if flags & 0x04 else 32)
    if flags & 0x01:
        _, pos = _read_uleb(buf, pos, end, max_bits=64 if flags & 0x04 else 32)
    if pos > end:
        raise WasmFormatError("Truncated limits in WASM import")
    return pos


def _skip_reftype(buf: bytes, pos: int, end: int) -> int:
    if pos >= end:
        raise WasmFormatError("Truncated reftype in WASM import")
    byte = buf[pos]
    if byte in (0x63, 0x64):
        _, pos = _read_uleb(buf, pos + 1, end)
        return pos
    return pos + 1


def _iter_sections(wasm: bytes):
    """Yield ``(section_id, raw_start, section_end)`` for each section."""
    if len(wasm) < 8 or wasm[:4] != b"\0asm" or wasm[4:8] != b"\x01\0\0\0":
        raise WasmFormatError("Not a WebAssembly binary module (bad magic or version)")
    pos = 8
    size = len(wasm)
    while pos < size:
        raw_start = pos
        section_id = wasm[pos]
        pos += 1
        section_len, pos = _read_uleb(wasm, pos, size)
        section_end = pos + section_len
        if section_end > size:
            raise WasmFormatError("Section length exceeds WASM module size")
        yield section_id, pos, section_end, raw_start
        pos = section_end


def read_wasm_imports(wasm: bytes) -> list[WasmImport]:
    """Return all imports in a WASM binary, bounds-checked and stdlib-only."""
    imports: list[WasmImport] = []
    for section_id, pos, end, _ in _iter_sections(wasm):
        if section_id != 2:
            continue
        count, pos = _read_uleb(wasm, pos, end)
        for _ in range(count):
            module, pos = _read_name(wasm, pos, end)
            name, pos = _read_name(wasm, pos, end)
            if pos >= end:
                raise WasmFormatError("Truncated import descriptor")
            kind = wasm[pos]
            pos += 1
            if kind == 0:
                _, pos = _read_uleb(wasm, pos, end)
            elif kind == 1:
                pos = _skip_reftype(wasm, pos, end)
                pos = _skip_limits(wasm, pos, end)
            elif kind == 2:
                pos = _skip_limits(wasm, pos, end)
            elif kind == 3:
                pos = _skip_reftype(wasm, pos, end)  # valtype encoding
                if pos >= end:
                    raise WasmFormatError("Truncated global mutability")
                pos += 1
            elif kind == 4:
                if pos >= end:
                    raise WasmFormatError("Truncated tag attribute")
                pos += 1
                _, pos = _read_uleb(wasm, pos, end)
            else:
                raise WasmFormatError(f"Unknown WASM import kind {kind}")
            if pos > end:
                raise WasmFormatError("Import descriptor extends past import section")
            imports.append(WasmImport(module=module, name=name, kind=kind))
    return imports


def get_custom_section(wasm: bytes, name: str) -> bytes | None:
    """Return the payload (after the name) of the first custom section ``name``."""
    target = name.encode("utf-8")
    for section_id, pos, end, _ in _iter_sections(wasm):
        if section_id != 0:
            continue
        section_name, body_start = _read_name(wasm, pos, end)
        if section_name.encode("utf-8") == target:
            return wasm[body_start:end]
    return None


def read_mpx_metadata(wasm: bytes) -> dict | None:
    """Parse the embedded ``"mpx"`` JSON metadata, or None if absent/invalid."""
    payload = get_custom_section(wasm, MPX_SECTION_NAME)
    if not payload:
        return None
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def set_custom_section(wasm: bytes, name: str, payload: bytes) -> bytes:
    """Insert or replace custom section ``name`` (appended at module end).

    Other sections are preserved byte-for-byte. Replacing removes all prior
    sections with the same name, so calling this repeatedly is idempotent.
    """
    encoded_name = name.encode("utf-8")
    kept: list[bytes] = []
    for section_id, pos, end, raw_start in _iter_sections(wasm):
        if section_id == 0:
            section_name, _ = _read_name(wasm, pos, end)
            if section_name.encode("utf-8") == encoded_name:
                continue
        kept.append(wasm[raw_start:end])

    body = _encode_uleb(len(encoded_name)) + encoded_name + payload
    new_section = b"\x00" + _encode_uleb(len(body)) + body
    return b"\0asm\x01\0\0\0" + b"".join(kept) + new_section


@dataclass
class FeatureAnalysis:
    features: list[str] = field(default_factory=list)
    feature_functions: dict[str, list[str]] = field(default_factory=dict)
    host_imports: list[str] = field(default_factory=list)
    unknown_host_imports: list[str] = field(default_factory=list)
    other_env_imports: list[str] = field(default_factory=list)
    external_imports: list[str] = field(default_factory=list)
    min_abi: int = 1

    def to_dict(self) -> dict:
        return {
            "features": list(self.features),
            "feature_functions": {k: list(v) for k, v in self.feature_functions.items()},
            "host_imports": list(self.host_imports),
            "unknown_host_imports": list(self.unknown_host_imports),
            "other_env_imports": list(self.other_env_imports),
            "external_imports": list(self.external_imports),
            "min_abi": self.min_abi,
        }


def analyze_wasm(wasm: bytes) -> FeatureAnalysis:
    """Classify a module's imports into capability features and ABI floor."""
    imports = read_wasm_imports(wasm)
    env_funcs = {i.name for i in imports if i.module == "env" and i.kind == 0}
    host_funcs = sorted(env_funcs & KNOWN_HOST_FUNCTIONS)
    unknown = sorted(env_funcs - KNOWN_HOST_FUNCTIONS)
    other_env = sorted(
        f"{i.name} (kind {i.kind})" for i in imports
        if i.module == "env" and i.kind != 0
    )
    external = sorted(
        f"{i.module}.{i.name}" for i in imports if i.module != "env"
    )

    feature_functions: dict[str, list[str]] = {}
    features: list[str] = []
    for feat in FEATURE_ORDER:
        matched = sorted(n for n in host_funcs if feat in HOST_FUNCTION_FEATURES.get(n, ()))
        if matched:
            features.append(feat)
            feature_functions[feat] = matched

    min_abi = max((HOST_FUNCTION_SINCE[n] for n in host_funcs), default=1)
    return FeatureAnalysis(
        features=features,
        feature_functions=feature_functions,
        host_imports=host_funcs,
        unknown_host_imports=unknown,
        other_env_imports=other_env,
        external_imports=external,
        min_abi=min_abi,
    )


def sync_move_manifest(manifest: dict, wasm: bytes) -> tuple[dict, FeatureAnalysis, bytes]:
    """Validate family fields, refresh auto fields, and embed WASM metadata.

    Returns ``(updated_manifest, analysis, wasm_with_mpx_section)``.
    Raises ``ValueError`` for invalid ``robots``/``timeout_ms`` and
    ``WasmFormatError`` for malformed modules.
    """
    analysis = analyze_wasm(wasm)
    updated = dict(manifest)
    robots = validate_robots(updated["robots"]) if "robots" in updated else list(DEFAULT_ROBOTS)
    timeout_ms = validate_timeout_ms(updated["timeout_ms"]) if "timeout_ms" in updated else DEFAULT_TIMEOUT_MS
    updated["robots"] = robots
    updated["timeout_ms"] = timeout_ms
    updated["abi"] = sdk_abi_version()
    updated["features"] = analysis.features

    payload = embedded_metadata(updated)
    new_wasm = set_custom_section(
        wasm, MPX_SECTION_NAME, json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    return updated, analysis, new_wasm


def embedded_metadata(manifest: dict) -> dict:
    """Subset of the Move manifest embedded into the ``.wasm`` ``"mpx"`` section."""
    keys = ("slug", "title", "version", "readme", "tags", "abi", "timeout_ms", "robots", "features")
    return {k: manifest[k] for k in keys if k in manifest}


def find_move_manifest(start_dirs: list[Path]) -> Path | None:
    """Find the nearest ``manifest.json`` above any of ``start_dirs`` or cwd."""
    seen: set[Path] = set()
    for base in [*start_dirs, Path.cwd()]:
        try:
            current = base.resolve()
        except OSError:
            continue
        for directory in (current, *current.parents):
            if directory in seen:
                break
            seen.add(directory)
            candidate = directory / "manifest.json"
            if candidate.is_file():
                try:
                    data = json.loads(candidate.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    data = None
                if isinstance(data, dict) and str(data.get("skill_type", "")).upper() == "WASM":
                    return candidate
    return None
