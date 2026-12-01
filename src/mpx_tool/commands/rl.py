"""mpx rl — RL skills: export a trained policy, put it on the robot, run it.

    mpx rl export <policy dir> [-o walker.mpxp]   pack it (numpy only)
    mpx rl manifest walker.mpxp                   generate its marketplace manifest
    mpx rl upload walker.mpxp                     the robot saves and self-tests it ("custom", or its get-up)
    mpx rl status                                 what the robot has loaded, its built-ins, the last run
    mpx rl use <name>                             switch the skill: custom, or a built-in
    mpx rl run --vx 0.05 --seconds 10             run it: a walk with its command, a one-shot once (Ctrl+C stops)
    mpx rl getup [--builtin]                      the get-up from where the robot lies (--builtin: forget an uploaded one)
    mpx rl stop                                   stop a run
    mpx rl log -o run.csv                         the last run, one line per 20 ms step

Any skill, not only walks: the .mpxp file says which inputs the network
reads and how the robot runs it (a walk, a one-shot motion such as a jump, a
get-up), and the robot follows it, with no firmware change for a new skill
(the firmware's docs/RL_SKILL_CONTRACT.md). A get-up upload becomes the
robot's get-up; anything else becomes "custom".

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
from mpx_tool.sdk.robot import STORAGE_RESERVE_BYTES, RobotClient, RobotError, health_line, health_warnings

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
    sk = p.add_argument_group("the skill (default: the policy's meta; needed for a kind other than walk / getup)")
    sk.add_argument("--mode", choices=["continuous", "oneshot", "after_fall"],
                    help="how it runs: continuous (a walk), oneshot (a motion once: a jump), after_fall (a get-up)")
    sk.add_argument("--title", default=None, help="What the app shows (default: from the kind)")
    sk.add_argument("--summary", default=None, help="One line under the title")
    sk.add_argument("--length", type=float, default=None, help="A one-shot's motion length, s (its phase 0 -> 1)")
    sk.add_argument("--settle", type=float, default=None, help="A one-shot: hold the end this long, s (default 1)")
    sk.add_argument("--hold-in", type=float, default=None, help="A one-shot: stand this long first, s (default 1)")
    sk.add_argument("--tilt-grace", type=float, default=None,
                    help="A one-shot: the tilt may be over its stop this long, s (max 0.6)")
    sk.add_argument("--tilt-limit", type=float, default=None, help="A one-shot's tilt stop, deg (default 60, max 75)")
    sk.add_argument("--max-seconds", type=float, default=None, help="A continuous skill's longest run, s")
    # dest: not "command", the CLI's own (mpx <command>)
    sk.add_argument("--command", dest="skill_command", choices=["none", "velocity"], default=None,
                    help="A one-shot's command (default none)")
    sk.add_argument("--controls", choices=["stick", "forward", "start_stop"], default=None,
                    help="The app's controls (default: from the command)")
    sk.add_argument("--inputs", default=None,
                    help="The network's input blocks in order, e.g. gyro,gravity,phase,joint_pos,joint_vel,prev_action")
    sk.add_argument("--on-stand", dest="on_stand", action="store_true", default=None,
                    help="The app asks to lift the robot onto a stand first (default: one-shots)")
    sk.add_argument("--no-stand", dest="on_stand", action="store_false")
    sk.add_argument("--format", type=int, choices=[1, 2], default=None,
                    help="2 (default); 1 for firmware from before the skill contract (walks and get-ups only)")

    p = sub.add_parser("upload", help="Upload a .mpxp policy to the robot ('custom', or its get-up)")
    p.add_argument("mpxp", help="Policy file from `mpx rl export`")
    _robot_args(p)

    p = sub.add_parser("status", help="Show the robot's RL state: loaded policy, built-ins, last run")
    p.add_argument("--json", action="store_true", help="Print the raw JSON")
    _robot_args(p)

    p = sub.add_parser("use", help="Load a walk policy on the robot: 'custom' or a built-in name")
    p.add_argument("name", help="custom | a built-in (see `mpx rl status`)")
    _robot_args(p)

    p = sub.add_parser("run", help="Run the loaded skill on the robot (Ctrl+C stops)")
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

    p = sub.add_parser("getup", help="Run the get-up from where the robot lies (Ctrl+C stops)")
    p.add_argument("--builtin", action="store_true",
                   help="Forget the uploaded get-up and use the built-in one (does not run it)")
    p.add_argument("--force", action="store_true", help="Run a get-up trained for the other robot model")
    p.add_argument("--yes", "-y", action="store_true", help="Skip the 3 s countdown")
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


MODE_TEXT = {"continuous": "runs until Stop or its time", "oneshot": "a motion, once", "after_fall": "a get-up"}
CONTROLS_TEXT = {"stick": "speed and turn", "forward": "forward speed only", "start_stop": "Start / Stop only"}


def _skill(st: dict) -> dict:
    """The selected skill as the robot describes it; firmware from before the skill contract: a walk."""
    sk = st.get("skill")
    if isinstance(sk, dict) and sk.get("mode"):
        return sk
    omni = st.get("omni", True)
    return {"mode": "continuous", "controls": "stick" if omni else "forward", "command": "velocity", "title": "",
            "length_s": 0, "inputs": [], "legacy": True}


def _skill_line(sk: dict) -> str:
    title = sk.get("title") or ("walk" if sk.get("mode") == "continuous" else sk.get("mode", "?"))
    length = f", {sk['length_s']:g} s" if sk.get("mode") == "oneshot" and sk.get("length_s") else ""
    line = (f"{title}: {MODE_TEXT.get(sk.get('mode'), sk.get('mode'))}{length}; "
            f"controls {CONTROLS_TEXT.get(sk.get('controls'), sk.get('controls'))}")
    if sk.get("on_stand"):
        line += "; first run on a stand"
    return line


def _is_getup_file(path: Path) -> bool:
    """A .mpxp whose header says get-up (flags at byte 124, bit 1): the robot makes it its get-up."""
    head = path.read_bytes()[:128]
    return len(head) >= 128 and head[:4] == b"MPXP" and bool(int.from_bytes(head[124:128], "little") & 2)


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
    skill = meta.get("skill") or {}
    manifest = {
        "slug": slug,
        # a skill's own title ("Hop forward"); the generic ones ("Walk") say less than the policy's name
        "title": args.title or (str(skill["title"]) if skill.get("title") and str(skill["title"]).lower()
                                not in ("walk", "get up", "getup") else f"{name} — Mini Pupper 4 RL skill"),
        "skill_type": "RL",
        "source_language": "mpxp",
        "version": version,
        "readme": args.readme or skill.get("summary") or f"An RL {kind} policy for Mini Pupper 4 {robot.upper()}.",
        "tags": [],
        "icon_url": "",
        "banner_url": "",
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
    skill = {k: getattr(args, k, None) for k in ("mode", "title", "summary", "length", "settle", "hold_in",
                                                  "tilt_grace", "tilt_limit", "max_seconds", "controls",
                                                  "inputs", "format")}
    skill["command"] = getattr(args, "skill_command", None)
    try:
        path = export_policy(pdir, out, robot=args.robot, name=args.name, contract=args.contract, mount=args.mount,
                             on_stand=getattr(args, "on_stand", None), **skill)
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
    getup = _is_getup_file(path)
    size = path.stat().st_size
    # Room on the robot first: a clear answer now rather than a refusal after the transfer
    free = client.storage_free()
    if free is not None and free < size + STORAGE_RESERVE_BYTES:
        _fail(f"Not enough room on the robot: {path.name} needs {(size + STORAGE_RESERVE_BYTES) / 1024:.0f} KB, "
              f"{free / 1024:.0f} KB free.\n   Delete skills, GIFs or Lua scripts in the app (or mpx move delete "
              "<skill>), then upload again.")
    print(f"📤 Uploading {path.name} ({size / 1024:.0f} KB) to {client.host}:{client.port} …")
    print("   The robot saves it and self-tests the network (a few seconds).")
    try:
        st = client.upload_policy(str(path))
    except RobotError as e:
        _fail(_no_rl_hint(e))
    if getup:
        print(f"✅ Now the robot's get-up: {st.get('getup_name') or path.stem}")
        print("   It gets the robot up from the Get up button, after falls (never stays down) and lying still.")
        print("   Next: mpx rl getup   (back to the built-in one: mpx rl getup --builtin)")
        return
    print(f"✅ Loaded as 'custom': {_describe(st)}")
    sk = _skill(st)
    if not sk.get("legacy"):
        print(f"   Skill: {_skill_line(sk)}")
    if st.get("robot") and st.get("this_robot") and st["robot"] != st["this_robot"]:
        print("⚠️  Trained for the other robot model: `mpx rl run` needs --force (check the robot first!).")
    if sk.get("controls") == "start_stop":
        print("   Next: mpx rl run   (start with the robot lifted on a stand)")
    else:
        print("   Next: mpx rl run --vx 0.05 --seconds 10   (start with the robot lifted on a stand)")


def cmd_rl_status(args: argparse.Namespace) -> None:
    client = _client(args)
    try:
        st = client.policy_status()
    except RobotError as e:
        _fail(_no_rl_hint(e))
    if args.json:
        import json

        print(json.dumps(st, indent=2))
        return
    print(f"State:      {st.get('state')}{' (running)' if st.get('active') else ''}")
    print(f"Policy:     {_describe(st)}{'' if st.get('loaded') else '  [not loaded yet]'}")
    print(f"Selected:   {st.get('builtin')}")
    sk = _skill(st)
    if not sk.get("legacy"):
        print(f"Skill:      {_skill_line(sk)}")
        if sk.get("inputs"):
            print(f"Inputs:     {', '.join(sk['inputs'])}")
    print(f"Available:  {', '.join(st.get('builtins') or []) or '-'}")
    if st.get("cmd_max"):
        print(f"Max cmd:    vx/vy/wz {st['cmd_max']}")
    if st.get("last_stop"):
        print(f"Last stop:  {st['last_stop']}")
    if "getup_ready" in st:
        print(f"Get-up:     {'ready' if st.get('getup_ready') else 'not loaded'}"
              f"{' (' + st['getup_name'] + ')' if st.get('getup_name') else ''}"
              f"{', uploaded' if st.get('getup_custom') else ''}")
        if st.get("getup_error"):
            print(f"            {st['getup_error']}")
    h = st.get("health") if isinstance(st.get("health"), dict) and st["health"] else client.health()
    print(f"Robot:      {health_line(h)}")
    if st.get("log_error"):
        print(f"⚠️  {st['log_error']}")
    for w in health_warnings(h):
        print(f"⚠️  {w}")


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
    client = _client(args)
    try:
        text = client.policy_log()
    except RobotError as e:
        _fail(_no_rl_hint(e))
    Path(args.out).write_text(text, encoding="utf-8")
    rows = max(0, len(text.splitlines()) - 1)
    print(f"✅ Saved {args.out} ({rows} steps)")
    # A log the robot could not keep whole (its storage full), or fewer rows than the run logged
    try:
        st = client.policy_status()
    except RobotError:
        return
    if st.get("log_error"):
        print(f"⚠️  The robot says: {st['log_error']} — after a reboot this log is gone.")
    logged = st.get("log_steps")
    if isinstance(logged, (int, float)) and logged > 0 and rows < logged:
        print(f"⚠️  The file has {rows} of the {int(logged)} steps the run logged: it may be cut short.")
    if st.get("log_dropped"):
        print(f"ℹ️  The log holds the run's first {rows} steps; its last {int(st['log_dropped'])} were not logged "
              "(the robot's log was full).")


def _countdown(args: argparse.Namespace) -> None:
    if not args.yes and sys.stdin.isatty():
        print("   Hands off, robot still (the gyro is calibrated at the start). Ctrl+C stops at any time.")
        for n in (3, 2, 1):
            print(f"   {n} …", flush=True)
            time.sleep(1)


def _follow(client: RobotClient, r: dict, cmd: dict, limit: float, no_log: bool) -> None:
    """Keep the run alive (the dead-man) until it ends, Ctrl+C or `limit` s; then how it ended."""
    print("▶️  Running — Ctrl+C to stop")
    started = time.monotonic()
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
    if not no_log:
        print("   Log: mpx rl log -o run.csv")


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

    # The skill decides what the command means (the file's skill block, docs/RL_SKILL_CONTRACT.md)
    sk = _skill(st)
    controls, mode = sk.get("controls"), sk.get("mode")
    if mode == "after_fall":
        _fail("The selected skill is a get-up: run it with `mpx rl getup`")
    if controls == "start_stop" and (args.vx or args.vy or args.wz):
        _fail(f"'{sk.get('title') or 'this skill'}' takes no command (Start / Stop only): drop --vx / --vy / --wz")
    if controls == "forward" and (args.vy or args.wz):
        _fail("This skill walks forward only: drop --vy / --wz")

    if mode == "oneshot":
        total = float(sk.get("length_s") or 0) + float(sk.get("settle_s") or 0)
        what = f"its motion once ({sk.get('length_s', 0):g} s, then it settles), then back to the stand"
        limit = total + 30.0
    else:
        what = "until Ctrl+C" if args.seconds <= 0 else f"for {args.seconds:g} s"
        if sk.get("max_s") and (args.seconds <= 0 or args.seconds > sk["max_s"]):
            what = f"for {sk['max_s']:g} s (the skill's longest run)"
        if controls != "start_stop":
            what = f"vx {args.vx:+.2f} vy {args.vy:+.2f} wz {args.wz:+.2f} {what}"
        limit = (args.seconds if args.seconds > 0 else 1e9) + args.hold + 15.0
    print(f"🐕 {st.get('builtin')}: {_describe(st)}")
    if not sk.get("legacy"):
        print(f"   {_skill_line(sk)}")
    hold = "its own stand time" if mode == "oneshot" else f"stand {args.hold:g} s"
    print(f"   {hold}, then {what}{'  [DRY: no servo moves]' if args.dry else ''}")
    if sk.get("on_stand"):
        print("   ⚠️  First run: lift the robot onto a stand, legs free.")
    _countdown(args)

    cmd = {"vx": args.vx, "vy": args.vy, "wz": args.wz}
    try:
        r = client.policy_action("run", timeout=60, seconds=max(0.0, args.seconds), hold=args.hold,
                                 force=args.force, dry=args.dry, log=not args.no_log, **cmd)
    except RobotError as e:
        _fail(f"Run refused: {e}")
    _follow(client, r, cmd, limit, args.no_log)


def cmd_rl_getup(args: argparse.Namespace) -> None:
    client = _client(args)
    if args.builtin:
        try:
            st = client.policy_action("getup_builtin", timeout=120)
        except RobotError as e:
            _fail(_no_rl_hint(e))
        print(f"✅ The built-in get-up from now on{': ' + st['getup_name'] if st.get('getup_name') else ''}")
        return
    try:
        st = client.policy_status()
    except RobotError as e:
        _fail(_no_rl_hint(e))
    if st.get("active"):
        _fail("A run is already on (mpx rl stop)")
    print(f"🐕 Get-up{' (uploaded)' if st.get('getup_custom') else ''}: from where the robot lies to the stand")
    _countdown(args)
    try:
        r = client.policy_action("getup", timeout=120, force=args.force, log=True)
    except RobotError as e:
        _fail(f"Get-up refused: {e}")
    _follow(client, r, {"vx": 0.0, "vy": 0.0, "wz": 0.0}, 60.0, False)


RL_COMMANDS = {
    "manifest": cmd_rl_manifest,
    "export": cmd_rl_export,
    "upload": cmd_rl_upload,
    "status": cmd_rl_status,
    "use": cmd_rl_use,
    "run": cmd_rl_run,
    "stop": cmd_rl_stop,
    "log": cmd_rl_log,
    "getup": cmd_rl_getup,
}
