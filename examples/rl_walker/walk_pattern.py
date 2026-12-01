#!/usr/bin/env python3
"""walk_pattern.py — drive the RL walker through a pattern from your own program.

`mpx rl run` walks one command. This script shows how to script a sequence
with the SDK's RobotClient: stand, forward, turn, forward, sideways, stand.
It is the same /v1/policy API the CLI uses:

    {"action": "run", ...}    start the policy (it stands first: --hold)
    {"action": "cmd", ...}    the command, every 0.25 s. It is also the dead-man
                              keepalive: without it the robot stops within 2 s.
    {"action": "stop"}        ramp to the stand and go limp

Upload a policy first (README.md), then:

    python walk_pattern.py --ip <robot IP>
    python walk_pattern.py --ip <robot IP> --dry      # compute only, no servo moves

Ctrl+C stops the robot at once.
"""

import argparse
import time

from mpx_tool.sdk.robot import RobotClient, RobotError

KEEPALIVE_S = 0.25

# (seconds, vx m/s forward, vy m/s left, wz rad/s left, what)
PATTERN = [
    (2.0, 0.00, 0.00, 0.0, "stand"),
    (3.0, 0.08, 0.00, 0.0, "forward"),
    (3.0, 0.00, 0.00, 1.0, "turn left"),
    (3.0, 0.08, 0.00, 0.0, "forward"),
    (2.0, 0.00, 0.05, 0.0, "sideways left"),
    (2.0, 0.00, 0.00, 0.0, "stand"),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", default="192.168.2.1", help="robot IP (default: its hotspot address)")
    ap.add_argument("--port", type=int, default=80)
    ap.add_argument("--policy", default="custom", help="policy to load first (default: the uploaded one)")
    ap.add_argument("--force", action="store_true", help="run a policy trained for the other robot model")
    ap.add_argument("--dry", action="store_true", help="compute everything, move no servo")
    args = ap.parse_args()

    robot = RobotClient(args.ip, args.port)
    print(f"Loading '{args.policy}' …")
    st = robot.policy_action("policy", name=args.policy, timeout=120)
    print(f"Policy: {st.get('name')} (trained for {st.get('robot')}, this robot: {st.get('this_robot')})")

    walk_s = sum(step[0] for step in PATTERN)
    # seconds: a little longer than the pattern, so the run ends by itself even if this script dies
    robot.policy_action("run", seconds=walk_s + 2.0, hold=2.0, force=args.force, dry=args.dry, log=True,
                        vx=0.0, vy=0.0, wz=0.0, timeout=60)
    print("Running — Ctrl+C stops")
    try:
        time.sleep(2.0)                                   # it stands up (the hold) first
        for seconds, vx, vy, wz, what in PATTERN:
            print(f"  {what:<14s} vx {vx:+.2f}  vy {vy:+.2f}  wz {wz:+.1f}")
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                status = robot.policy_action("cmd", vx=vx, vy=vy, wz=wz, timeout=5)
                if not status.get("active"):
                    print(f"The robot stopped: {status.get('last_stop') or status.get('state')}")
                    return
                time.sleep(KEEPALIVE_S)
    except KeyboardInterrupt:
        print("\nStopping …")
    except RobotError as e:
        print(f"\n{e} — the robot stops by itself within 2 s")
    finally:
        try:
            robot.policy_action("stop")
        except RobotError:
            pass
    print("Done. The run's log: mpx rl log -o walk_pattern.csv")


if __name__ == "__main__":
    main()
