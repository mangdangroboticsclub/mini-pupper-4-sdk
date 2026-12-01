# RL skills: from simulation to the real robot

An **RL skill** is a walk policy: a small neural network, trained with reinforcement learning in
simulation, that turns what the robot feels (IMU, joint angles, the command) into servo targets
50 times a second. On Mini Pupper 4 it runs **on the robot's own ESP32**, with no Raspberry Pi
and no PC in the loop. The firmware's RL runner adds the safety layer: tilt and current limits, a
stand-up ramp, a dead-man stop, and logging.

This guide takes you from a trained policy to the robot, then through training your own.

```
 mini_pupper_4_sim         mini_pupper_4_rl                 mpx (this SDK)                Mini Pupper 4
 robot models, servo  ──>  train (GPU) ──> evaluate  ──>  mpx rl export  → .mpxp  ──>  mpx rl upload
 models, scenes             in simulation   ──> export      (packs network +            mpx rl run
                                            policy folder    calibration + checks)      (ESP32, 50 Hz)
```

## Contents

1. [What you need](#what-you-need)
2. [Run the shipped walker (15 minutes)](#run-the-shipped-walker-15-minutes)
3. [Safety](#safety)
4. [Train your own policy](#train-your-own-policy)
5. [From a checkpoint to the robot](#from-a-checkpoint-to-the-robot)
6. [Publish a policy](#publish-a-policy)
7. [Running and measuring](#running-and-measuring)
8. [What the robot accepts](#what-the-robot-accepts)
9. [Troubleshooting](#troubleshooting)

---

## What you need

| Step | Needs |
|---|---|
| Export, upload, run (this SDK) | any computer with Python 3.10+, `pip install "mpx[all] @ …"` ([install](INSTALL.md)), **no Docker, no GPU** |
| Evaluate a policy in simulation | [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) `gpu` install: Linux + NVIDIA GPU |
| Train a policy | the same, and time: about 2-3 h per 1000 iterations on an RTX 5080 |
| The robot | Mini Pupper 4 (SKU1 or SKU2), calibrated, with the current firmware (it has `POST /v1/policy/upload`) |

**Firmware.** Policy upload is in the `firmware-dev` build of the robot firmware
([mini_pupper_4_mcu](https://github.com/mangdangroboticsclub/mini_pupper_4_mcu)). Flash it once.
After that you never rebuild firmware for a new policy. Check with:

```bash
mpx rl status --ip <robot IP>
```

It prints the loaded policy and `this robot: sku1|sku2`, the robot model the firmware was built
for (menuconfig `APP_POLICY_ROBOT`). On an SKU2 it should say `sku2`.

## Run the shipped walker (15 minutes)

[mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) ships exported walker
policies for both robots. Getting one onto your robot proves the whole chain before you train
anything.

```bash
git clone https://github.com/mangdangroboticsclub/mini_pupper_4_rl.git

# 1. Pack it: policies/sku2 for an SKU2, policies/sku1 for an SKU1
mpx rl export mini_pupper_4_rl/mp4_rl/skills/walker/policies/sku2
#   build/walker_sku2.mpxp: walker_sku2 for sku2, net [450, 128, 128, 64, 12], recovery walk (omni, decoder block) ...

# 2. Install it: the robot stores it in flash and self-tests the network
mpx rl upload build/walker_sku2.mpxp --ip <robot IP>
#   ✅ Loaded as 'custom': walker_sku2 (trained for sku2; this robot: sku2)

# 3. Lifted on a stand first: it stands 2 s, then "walks" in the air for 5 s
mpx rl run --vx 0.05 --seconds 5 --ip <robot IP>

# 4. On the floor, with space around it
mpx rl run --vx 0.10 --seconds 10 --ip <robot IP>
mpx rl log -o run.csv --ip <robot IP>
```

The robot keeps the uploaded policy in flash, but after a reboot it starts with its built-in walk
again. Run `mpx rl use custom` (or `mpx rl run --policy custom …`) to switch back. In the app it
appears as **Your uploaded policy** under **Skills → RL skills** (tap **Open** to run it), and
as **Your policy** on the RL Walk page.

The export is exact: the walker exported from mini_pupper_4_rl is byte for byte the policy built
into the firmware, except its name.

## Safety

The robot moves on its own. Before every first run of a new policy:

- **Lift it on a stand** (all four feet free) and run it there first. Only then the floor.
- **Hands off and still at the start:** the runner measures the gyro's bias in the first
  second. A robot that moves then refuses to start.
- **Keep Ctrl+C ready.** `mpx rl run` stops the robot at once on Ctrl+C. If the laptop loses
  Wi-Fi or sleeps, the robot stops by itself within 2 s: `mpx rl run` sends a keepalive every
  0.25 s, and the firmware's dead-man ends the run without it.
- **Clear space, soft floor.** The runner stops on a tilt over its limit, on over-current and on
  over-temperature, and then goes limp. It may still fall.
- **Let the servos cool between runs**, with the robot on its stand.
- **`--dry`** computes everything and moves no servo: a safe first check of a new file.

## Train your own policy

Training happens in **mini_pupper_4_rl** on a Linux machine with an NVIDIA GPU. Follow its
[README](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) and
[docs/INSTALL.md](https://github.com/mangdangroboticsclub/mini_pupper_4_rl/blob/main/docs/INSTALL.md)
for the details. The short version:

```bash
cd mini_pupper_4_rl
bash scripts/install/install.sh             # .venv with mp4-sim (mini_pupper_4_sim), mjlab, torch
```

**1. Start from a working policy.** Fine-tuning the shipped walker is much faster than training
from zero. Each recipe is a shell script that lists every setting in its header:

```bash
sh mp4_rl/skills/walker/recipes/sku2/step1.sh          # → runs/walker_step1/<run>/model_<k>.pt
```

Change one thing at a time: the command ranges, a reward weight, the terrain. Keep
the recipe's anchor to the parent policy, so the gait stays close to one that already works on the
robot.

**2. Evaluate in simulation** before anything touches the robot:

```bash
.venv/bin/python -m mp4_rl.common.export runs/walker_step1/<run>/model_<k>.pt runs/exports/my_walker
sh mp4_rl/skills/walker/eval/sku2.sh runs/eval_my_walker omni_s21 push_s21
.venv/bin/python mp4_rl/skills/walker/eval/score.py runs/eval_my_walker
```

Compare the tables with the shipped walker's. Speeds should track the commands, with no falls and
the shoves ridden out.

**3. Check it the way the robot will run it** (CPU, no robot):

```bash
.venv/bin/python -m mp4_rl.deploy.runner check --policy runs/exports/my_walker
```

To make a new kind of policy (not a walker), see mini_pupper_4_rl's
[docs/ADDING_A_POLICY.md](https://github.com/mangdangroboticsclub/mini_pupper_4_rl/blob/main/docs/ADDING_A_POLICY.md)
and [What the robot accepts](#what-the-robot-accepts) below.

## From a checkpoint to the robot

`mpx rl export` takes the **exported policy folder**, which mini_pupper_4_rl's
`python -m mp4_rl.common.export` writes:

```
runs/exports/my_walker/
  policy.npz              the network and its metadata (kind, bounds, observation layout)
  config.json             the training options
  sku2_contract.json      the calibration it was trained with
  sku2_joint_limits.json
```

```bash
mpx rl export runs/exports/my_walker --name my_walker -o my_walker.mpxp
mpx rl upload my_walker.mpxp --ip <robot IP>
mpx rl run --vx 0.05 --seconds 5 --ip <robot IP>     # lifted first
```

| `mpx rl export` option | Default |
|---|---|
| `--robot sku1\|sku2` | from `policy.npz`, else the contract's file name |
| `--name` | the bank layout's name (`walker_sku2`), else the folder's; shown by `mpx rl status` |
| `--contract` | the folder's `*_contract.json` |
| `--mount` | the MP4 ESP32 board's IMU mounting (the same board in SKU1 and SKU2) |
| `-o` | `build/<name>.mpxp` |

**Calibration.** A policy trained for this robot model runs on **this robot's own calibration
offsets**, set with the app's calibration. The firmware moves the policy's joint bounds to
match them and refuses a calibration that would put a target near a potentiometer's track end.
Calibrate the robot before the first run.

## Publish a policy

Test the exact `.mpxp` on the robot before publishing it. From the intended project root, generate
its marketplace manifest, review the metadata, and publish:

```bash
mpx rl manifest build/my_walker.mpxp --slug my-walker --title "My Walker"
mpx rl update-manifest . --readme "An omni-directional walker for Mini Pupper 4 SKU2."
mpx publish .
mpx visibility <username>~my-walker public       # when the listing is ready
```

`mpx rl manifest` reads the policy name, robot model and kind directly from the MPXP header and
records the artifact's size and SHA-256. `mpx publish` validates the size, declared length and
checksum, then recomputes that metadata before upload. The artifact stays inside the project and
is sent as the normal base64 `artifact` in `POST /v1/publish`, with `skill_type: RL`.

The gateway and app must support RL listings before the store workflow is available. Their
required changes are specified in [RL publishing: server integration](RL_PUBLISHING_BACKEND.md).
Prices and visibility work the same way as for other skills; see [Publishing](PUBLISHING.md).

## Running and measuring

```bash
mpx rl status                          # loaded policy, the built-ins, the last stop reason
mpx rl run --vx 0.10 --seconds 10      # forward
mpx rl run --vy 0.05 --seconds 5       # sideways (omni policies)
mpx rl run --wz 1.0 --seconds 5        # turn in place
mpx rl run --seconds 0                 # stand and balance until Ctrl+C
mpx rl stop
mpx rl log -o run.csv                  # the last run, one CSV line per 20 ms policy step
mpx rl use walk                        # back to a built-in walk
```

**Compare with simulation.** The shipped walker on the SKU1 walks at 0.64-0.85 × the simulated
speed for the same command (mini_pupper_4_rl's
[robot guide](https://github.com/mangdangroboticsclub/mini_pupper_4_rl/blob/main/mp4_rl/skills/getup/docs/ROBOT_SKU1.md)
has the tables). Measure yours the same way: tape measure, a fixed command, the run's time.
Then check the run log for late steps, current spikes or a tilt that grows.

## What the robot accepts

| | |
|---|---|
| Kind | **walk** policies (`kind: walk`, the walker's interface). A get-up policy is refused on upload: get-ups are built into the firmware. |
| Network | fully connected layers with ELU, as mini_pupper_4_rl exports. The robot times and self-tests it on upload (32-, 16- or 8-bit weights). |
| Timing | 50 Hz policy, 200 Hz servo tick. Other timings are refused. |
| Size | up to 2 MB (the walker is 384 KB) |
| Slots | one uploaded policy, `custom`. A new upload replaces it. |
| Robot model | trained for the firmware's `APP_POLICY_ROBOT`. Another model runs only with `--force`, on the calibration in the file. |

## Troubleshooting

| Message | Meaning and fix |
|---|---|
| `no *_contract.json in …` | give the exported policy folder (the one with `policy.npz` and `skuN_contract.json`), or `--contract` |
| `cannot tell which robot the policy is for` | add `--robot sku1` or `--robot sku2` |
| `mpx rl export needs numpy` | `pip install "mpx[rl]"` |
| upload: `HTTP 404` | the firmware has no policy upload: flash the current firmware-dev build |
| upload: `a get-up policy, not a walk` | only walk policies can be uploaded |
| upload: `…-bit self-test failed` | the robot computes different actions than training expects: re-export from the same mini_pupper_4_rl version, or report it with the file |
| upload: `out of memory …` | reboot the robot (voice and other skills hold memory), then upload again |
| run: `trained for sku1, this robot is sku2` | export from `policies/<your robot>`. `--force` only if you know it fits. |
| run refused: the robot moved during the bias measurement | hands off, robot still, run again |
| the run stops after ~2 s with a dead-man reason | Wi-Fi drops: move closer to the robot, or use its hotspot |
| after a reboot `mpx rl run` walks the built-in | the selection is not kept across a reboot: `mpx rl use custom` |
