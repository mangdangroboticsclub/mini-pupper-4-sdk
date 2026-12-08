# Export RL policies

[RL quickstart](README.md) · [Train a policy](TRAINING.md) · [Robot operation](ROBOT.md)

## Export a policy

`mpx rl export` packs a trained policy folder into a `.mpxp` file. The folder contains
`policy.npz`, its calibration contract and policy metadata.

```sh
mpx rl export policies/sku2
mpx rl export policies/sku2 -o build/my_walker.mpxp
mpx rl export /path/to/policy --robot sku2 --name my_walker
```

The artifact contains the network, calibration, safety limits and test inputs. The robot uses the
test inputs to check its calculations during upload.

| Option | Purpose |
|---|---|
| `-o <file>` | Choose output; default is `build/<name>.mpxp`. |
| `--robot sku1\|sku2` | Set the robot model when it cannot be inferred. |
| `--name <name>` | Set the name shown on the robot. |
| `--contract <file>` | Choose the calibration contract JSON. |
| `--mount <file>` | Choose the IMU mounting JSON. |
| `--format 1\|2` | Select policy format; default is 2. Format 1 supports older walk/get-up firmware. |

Use the [included walker](../../examples/rl_walker/) to try export without training.

## Continuous, one-shot and get-up skills

The `.mpxp` skill contract tells the robot how to run the network:

- `continuous` — a walking policy that runs until stopped or its time limit;
- `oneshot` — a motion such as a jump, performed once;
- `after_fall` — a get-up policy.

For policies whose metadata does not already define the skill, export options include:

| Option | Purpose |
|---|---|
| `--mode continuous\|oneshot\|after_fall` | Set how the policy runs. |
| `--title`, `--summary` | Set text shown in the app. |
| `--length`, `--settle`, `--hold-in` | Set one-shot timing. |
| `--tilt-grace`, `--tilt-limit` | Set one-shot tilt protection. |
| `--max-seconds` | Limit a continuous skill's run time. |
| `--command none\|velocity` | Set a one-shot command type. |
| `--controls stick\|forward\|start_stop` | Select app controls. |
| `--inputs <list>` | Declare ordered network input blocks. |
| `--on-stand`, `--no-stand` | Control whether the app asks for a stand first. |

Run `mpx rl export --help` for defaults and accepted values. Keep policy inputs and calibration
identical to training.

Next: [upload and run the exported policy](ROBOT.md).
