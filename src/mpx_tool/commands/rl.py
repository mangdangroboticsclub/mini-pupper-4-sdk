"""mpx rl — RL skills: export a trained walk policy, put it on the robot, run it.

    mpx rl export <policy dir> [-o walker.mpxp]   pack it (numpy only)
    mpx rl manifest walker.mpxp                   generate its marketplace manifest
    mpx rl upload walker.mpxp                     the robot saves and self-tests it as "custom"
    mpx rl status                                 what the robot has loaded, its built-ins, the last run
    mpx rl use <name>                             switch the walk: custom, or a built-in
    mpx rl run --vx 0.05 --seconds 10             walk it (Ctrl+C stops)
    mpx rl stop                                   stop a run
    mpx rl log -o run.csv                         the last run, one line per 20 ms step

The policy runs on the robot's ESP32 at 50 Hz (firmware /v1/policy). During
a run this tool sends the command every 0.25 s: the robot stops by itself
within 2 s when that stream stops (Wi-Fi lost, laptop asleep).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from mpx_tool.config import DEFAULT_ROBOT_HOST, DEFAULT_ROBOT_PORT
from mpx_tool.sdk.robot import RobotClient, RobotError

KEEPALIVE_S = 0.25


# ── parsers ──────────────────────────────────────────────────────

def _robot_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--ip", "-i", default=None, help=f"Robot IP address (default: {DEFAULT_ROBOT_HOST}, env MPX_HOST)")
    p.add_argument("--port", "-p", type=int, default=None, help=f"Robot HTTP port (default: {DEFAULT_ROBOT_PORT})")


def add_rl_parsers(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("manifest", help="Generate manifest.json for an exported .mpxp policy")
    p.add_argument("mpxp", help="Policy file from `mpx rl export`")
    p.add_argument("-o", "--out", default="manifest.json",
                   help="Manifest path (default: ./manifest.json; the policy must be below its directory)")
    p.add_argument("--slug", "-s", default=None, help="Marketplace slug (default: the policy name)")
    p.add_argument("--title", "-t", default=None, help="Marketplace title")
    p.add_argument("--version", default="1.0.0", help="Initial version (default: 1.0.0)")
    p.add_argument("--readme", default=None, help="One-paragraph marketplace summary")
    p.add_argument("--force", action="store_true", help="Overwrite an existing manifest")

    p = sub.add_parser("export", help="Pack a trained policy folder into a .mpxp file")
    p.add_argument("policy", help="Policy folder with policy.npz (e.g. mp4_rl/skills/walker/policies/sku2)")
    p.add_argument("-o", "--out", default=None, help="Output file (default: build/<name>.mpxp)")
    p.add_argument("--robot", choices=["sku1", "sku2"], default=None,
                   help="Robot it was trained for (default: from the policy / its contract)")
    p.add_argument("--name", default=None, help="Name shown on the robot (default: e.g. walker_sku2)")
    p.add_argument("--contract", default=None, help="Calibration contract JSON (default: the folder's *_contract.json)")
    p.add_argument("--mount", default=None, help="IMU mounting JSON (default: the MP4 ESP32 board's)")

    p = sub.add_parser("upload", help="Upload a .mpxp walk policy to the robot (it becomes 'custom')")
    p.add_argument("mpxp", help="Policy file from `mpx rl export`")
    _robot_args(p)

    p = sub.add_parser("status", help="Show the robot's RL state: loaded policy, built-ins, last run")
    p.add_argument("--json", action="store_true", help="Print the raw JSON")
    _robot_args(p)

    p = sub.add_parser("use", help="Load a walk policy on the robot: 'custom' or a built-in name")
    p.add_argument("name", help="custom | a built-in (see `mpx rl status`)")
    _robot_args(p)

    p = sub.add_parser("run", help="Run the loaded walk policy on the robot (Ctrl+C stops)")
    p.add_argument("--vx", type=float, default=0.0, help="Forward speed m/s (default 0: stand and balance)")
    p.add_argument("--vy", type=float, default=0.0, help="Sideways speed m/s, + is left (omni policies)")
    p.add_argument("--wz", type=float, default=0.0, help="Turn rate rad/s, + is left")
    p.add_argument("--seconds", type=float, default=10.0, help="Walking time; 0 = until Ctrl+C (default 10)")
    p.add_argument("--hold", type=float, default=2.0, help="Stand still this long before walking (default 2)")
    p.add_argument("--policy", default=None, help="Load this policy first (custom or a built-in)")
    p.add_argument("--force", action="store_true", help="Run a policy trained for the other robot model")
    p.add_argument("--dry", action="store_true", help="Dry run: compute everything, move no servo")
    p.add_argument("--no-log", action="store_true", help="Do not record the run log")
    p.add_argument("--yes", "-y", action="store_true", help="Skip the 3 s countdown")
    _robot_args(p)

    p = sub.add_parser("stop", help="Stop a run (the robot ramps to its stand and goes limp)")
    _robot_args(p)

    p = sub.add_parser("log", help="Download the last run's log (CSV, one line per 20 ms step)")
    p.add_argument("-o", "--out", default="rl_run.csv", help="Output file (default: rl_run.csv)")
    _robot_args(p)


# ── helpers ──────────────────────────────────────────────────────

def _client(args: argparse.Namespace) -> RobotClient:
    return RobotClient(host=args.ip or DEFAULT_ROBOT_HOST, port=args.port or DEFAULT_ROBOT_PORT)


def _fail(msg: str) -> None:
    print(f"❌ {msg}")
    raise SystemExit(1)


def _no_rl_hint(e: RobotError) -> str:
    if "HTTP 404" in str(e) or "(HTTP 404)" in str(e):
        return f"{e} — this firmware has no RL runner (or no upload yet): flash the current firmware-dev build"
    return str(e)


def _describe(st: dict) -> str:
    # After a reboot the robot reads the policy file only when a run starts: not loaded yet is normal.
    name = st.get("name") or "(loads when the run starts)"
    robot = st.get("robot") or "?"
    return f"{name} (trained for {robot}; this robot: {st.get('this_robot', '?')})"


# ── commands ─────────────────────────────────────────────────────

def cmd_rl_manifest(args: argparse.Namespace) -> None:
    """Generate a portable RL project manifest without requiring numpy."""
    from mpx_tool.commands.scaffold import derive_slug, require_semver, require_slug
    from mpx_tool.manifest import write_manifest
    from mpx_tool.rl import PolicyValidationError, inspect_policy

    policy_path = Path(args.mpxp).resolve()
    manifest_path = Path(args.out).resolve()
    if manifest_path.exists() and not args.force:
        _fail(f"{manifest_path} already exists; pass --force to overwrite it")
    if not policy_path.is_file():
        _fail(f"File not found: {policy_path}")
    try:
        meta = inspect_policy(policy_path)
    except PolicyValidationError as e:
        _fail(str(e))

    project_dir = manifest_path.parent
    try:
        artifact = policy_path.relative_to(project_dir).as_posix()
    except ValueError:
        _fail(
            f"Policy {policy_path} is outside the manifest directory {project_dir}. "
            "Move it into the project or write the manifest above it."
        )

    name = str(meta["name"])
    slug = require_slug(args.slug or derive_slug(name))
    version = require_semver(args.version)
    kind = str(meta["kind"])
    robot = str(meta["robot"])
    manifest = {
        "slug": slug,
        "title": args.title or f"{name} — Mini Pupper 4 RL skill",
        "skill_type": "RL",
        "source_language": "mpxp",
        "version": version,
        "readme": args.readme or f"An RL {kind} policy for Mini Pupper 4 {robot.upper()}.",
        "tags": [],
        "icon_url": "",
        "artifact": artifact,
        "robot": robot,
        "policy_name": name,
        "policy_kind": kind,
        "policy_format_version": meta["format_version"],
        "artifact_sha256": meta["sha256"],
        "artifact_size_bytes": meta["size_bytes"],
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    write_manifest(manifest_path, manifest)
    print(f"✅ Generated {manifest_path}")
    print(f"   Policy: {artifact} ({robot}, {kind}, {meta['size_bytes']} bytes)")
    print(f"   Next: mpx publish {project_dir}")


def cmd_rl_export(args: argparse.Namespace) -> None:
    from mpx_tool.rl import ExportError, default_name, export_policy

    pdir = Path(args.policy)
    out = Path(args.out) if args.out else Path("build") / f"{args.name or default_name(pdir)}.mpxp"
    try:
        path = export_policy(pdir, out, robot=args.robot, name=args.name, contract=args.contract, mount=args.mount)
    except ExportError as e:
        _fail(str(e))
    print(f"✅ Exported {path}  ({path.stat().st_size / 1024:.0f} KB)")
    print(f"   Test: mpx rl upload {path}")
    print(f"   Publish: mpx rl manifest {path} --slug <slug>, then mpx publish .")


def cmd_rl_upload(args: argparse.Namespace) -> None:
    path = Path(args.mpxp)
    if not path.is_file():
        _fail(f"File not found: {path}")
    client = _client(args)
    print(f"📤 Uploading {path.name} ({path.stat().st_size / 1024:.0f} KB) to {client.host}:{client.port} …")
    print("   The robot saves it and self-tests the network (a few seconds).")
    try:
        st = client.upload_policy(str(path))
    except RobotError as e:
        _fail(_no_rl_hint(e))
    print(f"✅ Loaded as 'custom': {_describe(st)}")
    if st.get("robot") and st.get("this_robot") and st["robot"] != st["this_robot"]:
        print("⚠️  Trained for the other robot model: `mpx rl run` needs --force (check the robot first!).")
    print("   Next: mpx rl run --vx 0.05 --seconds 10   (start with the robot lifted on a stand)")


def cmd_rl_status(args: argparse.Namespace) -> None:
    try:
        st = _client(args).policy_status()
    except RobotError as e:
        _fail(_no_rl_hint(e))
    if args.json:
        import json

        print(json.dumps(st, indent=2))
        return
    print(f"State:      {st.get('state')}{' (running)' if st.get('active') else ''}")
    print(f"Policy:     {_describe(st)}{'' if st.get('loaded') else '  [not loaded yet]'}")
    print(f"Selected:   {st.get('builtin')}")
    print(f"Available:  {', '.join(st.get('builtins') or []) or '-'}")
    if st.get("cmd_max"):
        print(f"Max cmd:    vx/vy/wz {st['cmd_max']}")
    if st.get("last_stop"):
        print(f"Last stop:  {st['last_stop']}")
    if "getup_ready" in st:
        print(f"Get-up:     {'ready' if st.get('getup_ready') else 'not loaded'}"
              f"{' (' + st['getup_name'] + ')' if st.get('getup_name') else ''}")


def cmd_rl_use(args: argparse.Namespace) -> None:
    client = _client(args)
    print(f"⏳ Loading '{args.name}' (self-test) …")
    try:
        st = client.policy_action("policy", name=args.name, timeout=120)
    except RobotError as e:
        _fail(_no_rl_hint(e))
    print(f"✅ {_describe(st)}")


def cmd_rl_stop(args: argparse.Namespace) -> None:
    try:
        _client(args).policy_action("stop")
    except RobotError as e:
        _fail(str(e))
    print("⏹️  Stopped.")


def cmd_rl_log(args: argparse.Namespace) -> None:
    try:
        text = _client(args).policy_log()
    except RobotError as e:
        _fail(_no_rl_hint(e))
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"✅ Saved {args.out} ({max(0, len(text.splitlines()) - 1)} steps)")


def cmd_rl_run(args: argparse.Namespace) -> None:
    client = _client(args)
    try:
        if args.policy:
            print(f"⏳ Loading '{args.policy}' …")
            client.policy_action("policy", name=args.policy, timeout=120)
        st = client.policy_status()
    except RobotError as e:
        _fail(_no_rl_hint(e))

    if st.get("active"):
        _fail("A run is already on (mpx rl stop)")
    other = st.get("robot") and st.get("this_robot") and st.get("loaded") and st["robot"] != st["this_robot"]
    if other and not args.force:
        _fail(f"The loaded policy was trained for {st['robot']}, this robot is {st['this_robot']}: add --force "
              "only if you know it fits")

    walk = "until Ctrl+C" if args.seconds <= 0 else f"for {args.seconds:g} s"
    print(f"🐕 {st.get('builtin')}: {_describe(st)}")
    print(f"   stand {args.hold:g} s, then vx {args.vx:+.2f} vy {args.vy:+.2f} wz {args.wz:+.2f} {walk}"
          f"{'  [DRY: no servo moves]' if args.dry else ''}")
    if not args.yes and sys.stdin.isatty():
        print("   Hands off, robot still (the gyro is calibrated at the start). Ctrl+C stops at any time.")
        for n in (3, 2, 1):
            print(f"   {n} …", flush=True)
            time.sleep(1)

    cmd = {"vx": args.vx, "vy": args.vy, "wz": args.wz}
    try:
        r = client.policy_action("run", timeout=60, seconds=max(0.0, args.seconds), hold=args.hold,
                                 force=args.force, dry=args.dry, log=not args.no_log, **cmd)
    except RobotError as e:
        _fail(f"Run refused: {e}")
    print("▶️  Running — Ctrl+C to stop")

    started = time.monotonic()
    limit = (args.seconds if args.seconds > 0 else 1e9) + args.hold + 15.0
    last_phase = None
    seen_active = bool(r.get("active"))
    try:
        while time.monotonic() - started < limit:
            time.sleep(KEEPALIVE_S)
            try:
                r = client.policy_action("cmd", timeout=5, **cmd)   # the dead-man keepalive
            except RobotError as e:
                print(f"\n⚠️  {e} — the robot stops by itself within 2 s")
                continue
            phase = r.get("phase") or r.get("state")
            if phase != last_phase:
                print(f"   {time.monotonic() - started:5.1f} s  {phase}")
                last_phase = phase
            seen_active = seen_active or bool(r.get("active"))
            if seen_active and not r.get("active"):
                break
            if not seen_active and time.monotonic() - started > 5:
                break
    except KeyboardInterrupt:
        print("\n⏹️  Stopping …")
        try:
            client.policy_action("stop")
        except RobotError:
            pass

    try:
        st = client.policy_status()
    except RobotError as e:
        _fail(str(e))
    if st.get("active"):
        try:
            client.policy_action("stop")
        except RobotError:
            pass
    print(f"✅ Done: {st.get('last_stop') or st.get('state')}")
    if st.get("steps"):
        print(f"   {st['steps']} policy steps, {st.get('late_steps', 0)} late")
    if not args.no_log:
        print("   Log: mpx rl log -o run.csv")


RL_COMMANDS = {
    "manifest": cmd_rl_manifest,
    "export": cmd_rl_export,
    "upload": cmd_rl_upload,
    "status": cmd_rl_status,
    "use": cmd_rl_use,
    "run": cmd_rl_run,
    "stop": cmd_rl_stop,
    "log": cmd_rl_log,
}
