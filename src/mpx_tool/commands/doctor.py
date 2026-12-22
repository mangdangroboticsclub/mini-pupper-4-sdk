"""mpx doctor — what this computer can do, and what to install for the rest.

Checks Python, Docker, the local toolchains for Move skills (no Docker
needed with ``pip install "mpx-sdk[local]"``), numpy for RL skills, and
optionally the robot.
"""

from __future__ import annotations

import argparse
import importlib.util
import platform
import sys

from mpx_tool import __version__
from mpx_tool.config import DEFAULT_ROBOT_HOST, DEFAULT_ROBOT_PORT


def add_doctor_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("doctor", help="Check this computer's setup (toolchains, Docker, robot)")
    p.add_argument("--robot", action="store_true", help="Also check the robot (GET /v1/robot/status, /v1/policy)")
    p.add_argument("--ip", "-i", default=None, help=f"Robot IP address (default: {DEFAULT_ROBOT_HOST})")
    p.add_argument("--port", "-p", type=int, default=None, help=f"Robot HTTP port (default: {DEFAULT_ROBOT_PORT})")


def _line(ok: bool | None, label: str, detail: str) -> None:
    mark = "✅" if ok else ("⚠️ " if ok is None else "❌")
    print(f"  {mark} {label:<26s} {detail}")


def cmd_doctor(args: argparse.Namespace) -> None:
    from mpx_tool.commands.move.build import _docker_ready, detect_all
    from mpx_tool.sdk.docker import docker_available

    print(f"mpx {__version__} — Python {platform.python_version()} on {platform.system()} {platform.machine()}\n")
    tc = detect_all()
    docker = _docker_ready()

    print("Move skills (C / WAT / TS → .wasm)")
    _line(True if docker else None, "Docker", "running" if docker else
          ("installed but not running (optional)" if docker_available() else "not installed (optional)"))
    c_ok = bool(tc["zig"] or tc["wasi"])
    c_local = tc["wasi"] or (tc["zig"] and "zig, from the ziglang package")
    _line(c_ok or docker, "C compiler", c_local or ("Docker image" if docker else
          'missing → pip install "mpx-sdk[local]"'))
    wat_ok = bool(tc["wabt"] or tc["wasmtime"])
    _line(wat_ok or docker, "WAT compiler", tc["wabt"] or tc["wasmtime"] or ("Docker image" if docker else
          'missing → pip install "mpx-sdk[local]"'))
    _line(True if tc["asc"] else (True if docker else None), "TypeScript (asc)",
          tc["asc"] or ("Docker image" if docker else "optional → npm install -g assemblyscript"))

    print("\nRL skills")
    np_ok = importlib.util.find_spec("numpy") is not None
    _line(np_ok, "numpy (mpx rl export)", "installed" if np_ok else 'missing → pip install "mpx-sdk[rl]"')
    _line(None, "Training", "mini_pupper_4_rl, on Linux with an NVIDIA GPU (see docs/rl/TRAINING.md)")

    print("\nWeb skills")
    _line(docker or None, "Docker (mpx web up)", "running" if docker else "needed only to test Web skills locally")

    if args.robot:
        from mpx_tool.sdk.robot import RobotClient, RobotError, health_line, health_warnings

        client = RobotClient(host=args.ip or DEFAULT_ROBOT_HOST, port=args.port or DEFAULT_ROBOT_PORT)
        print(f"\nRobot {client.host}:{client.port}")
        try:
            client.get_status()
            _line(True, "Reachable", "yes")
        except RobotError as e:
            _line(False, "Reachable", f"{e}  (same Wi-Fi? or join the robot's 'MP4-XXXXXX' hotspot: 192.168.2.1)")
            return
        try:
            st = client.policy_status()
            _line(True, "RL runner", f"robot {st.get('this_robot')}, policies: {', '.join(st.get('builtins') or [])}")
        except RobotError as e:
            _line(False, "RL runner", str(e))
        h = client.health()
        warns = (h or {}).get("warnings") or []
        storage_ok = None if not h else ("storage_full" not in warns and "storage_low" not in warns)
        _line(storage_ok if storage_ok is not None else None, "Storage and RAM", health_line(h))
        for w in health_warnings(h):
            print(f"     ⚠️  {w}")

    ready = (c_ok or docker) and np_ok
    print("\n" + ("All set." if ready else 'Tip: pip install "mpx-sdk[all]" installs everything that needs no Docker.'))
    sys.stdout.flush()
