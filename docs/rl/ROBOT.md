# Run RL policies on the robot

[RL quickstart](README.md) · [Export policies](EXPORT.md) · [Troubleshooting](TROUBLESHOOTING.md)

## Safety and firmware

Use firmware with RL policy upload support. Connect the computer and robot to the same network and
read the robot's current IP from its screen.

For every new policy:

1. Lift the robot on a stand with all four feet free.
2. Keep hands off and hold the robot still while it starts and measures its gyro.
3. Begin with a short, slow run and keep **Ctrl-C** ready.
4. Test on a clear, level floor only after the lifted test succeeds.

The SDK sends a keepalive command every 0.25 seconds during a run. If Wi-Fi drops or the computer
sleeps, the robot stops by itself within two seconds.

## Upload and select

```sh
mpx rl upload build/my_walker.mpxp --ip <robot-ip>
mpx rl status --ip <robot-ip>
mpx rl use custom --ip <robot-ip>
```

An ordinary uploaded policy becomes `custom`; an uploaded get-up policy becomes the robot's get-up.
The robot saves and self-tests the policy. After a reboot, the robot may start with its built-in
walk, so select `custom` again when needed.

`mpx rl status` shows the loaded policy, built-ins and last run. Add `--json` for raw output.

## Run and stop

```sh
mpx rl run --vx 0.05 --seconds 5 --ip <robot-ip>
mpx rl run --policy custom --vx 0.10 --seconds 10 --ip <robot-ip>
mpx rl stop --ip <robot-ip>
```

| Option | Meaning |
|---|---|
| `--vx` | Forward speed in m/s; default 0 stands and balances. |
| `--vy` | Sideways speed in m/s; positive is left, for omnidirectional policies. |
| `--wz` | Turn rate in rad/s; positive is left. |
| `--seconds` | Walking time; default 10, and 0 runs until Ctrl-C. |
| `--hold` | Stand still before walking; default 2 seconds. |
| `--policy` | Load `custom` or a built-in policy before running. |
| `--force` | Run a policy trained for the other robot model. Not recommended for initial tests. |
| `--dry` | Compute the run without moving any servo. |
| `--no-log` | Do not record the run log. |
| `--yes` | Skip the three-second countdown. |

Start with speeds at or below **0.15 m/s** and **1.5 rad/s**. Increase only after stable tests.
`mpx rl stop` ramps to a stand and then goes limp.

## Get up and inspect logs

```sh
mpx rl getup --ip <robot-ip>
mpx rl getup --builtin --ip <robot-ip>
mpx rl log -o run.csv --ip <robot-ip>
```

`getup` runs recovery from where the robot lies. `--builtin` selects the built-in get-up instead of
an uploaded one; it does not run it. `log` downloads the last run as CSV with one row per 20 ms step.
