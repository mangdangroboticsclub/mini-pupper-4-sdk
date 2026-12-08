# Train your own RL policy

[RL quickstart](README.md) · [Export policies](EXPORT.md) · [Robot safety](ROBOT.md#safety-and-firmware)

The example policies were trained with
[mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) and robot models from
[mini_pupper_4_sim](https://github.com/mangdangroboticsclub/mini_pupper_4_sim). Training requires
a NVIDIA GPU. Export training output to a folder with `policy.npz` and its contract,
then use the same SDK workflow above.

The [walker example](../../examples/rl_walker/) shows the training commands and includes
`walk_pattern.py`, which scripts a route with the SDK's `RobotClient`:

```sh
python walk_pattern.py --ip <robot-ip> --dry
python walk_pattern.py --ip <robot-ip>
```

Next: [export the trained policy](EXPORT.md), then follow the
[robot safety and testing steps](ROBOT.md).
