# RL troubleshooting

[RL quickstart](README.md) · [Export policies](EXPORT.md) · [Robot operation](ROBOT.md)

| Symptom | What to do |
|---|---|
| Robot RL endpoint is missing | Install current firmware with RL policy upload support. |
| Upload fails validation | Check that `policy.npz`, calibration contract and policy metadata belong to the same export. |
| Wrong robot model | Export for `sku1` or `sku2` to match the robot. Avoid `--force` during initial testing. |
| Policy not loaded after reboot | Run `mpx rl use custom`, then check `mpx rl status`. |
| Robot stops during a run | Check Wi-Fi and keep the computer awake; loss of keepalive stops the run. |
| Unsafe or unstable movement | Stop with Ctrl-C, return to the lifted test, and reduce speed. |
| Need raw state or run data | Use `mpx rl status --json` and `mpx rl log -o run.csv`. |

See [installation troubleshooting](../INSTALL.md#troubleshooting) for SDK setup issues.
