# Example: RL walker (RL skill)

This example exports a walk policy trained in simulation and runs it on the robot's ESP32 at
50 Hz. The robot can walk in any direction, turn in place and maintain balance. Policies for both
robot models are included; no GPU is needed.

```
rl_walker/
  policies/sku2/       the walker for the SKU2 (long body): policy.npz + its calibration
  policies/sku1/       the walker for the SKU1 (short body)
  walk_pattern.py      script a walk (forward, turn, sideways) from Python
  SOURCE.md            where the policies come from
```

## 1. Export: pack the policy for the robot

Install `mpx` ([instructions](../../docs/INSTALL.md)), then choose the folder for your robot:

```bash
cd examples/rl_walker
mpx rl export policies/sku2            # SKU2; use policies/sku1 for an SKU1
```

```
build/rl_walker_sku2.mpxp: rl_walker_sku2 for sku2, net [450, 128, 128, 64, 12], recovery walk (omni, decoder block), ...
✅ Exported build/rl_walker_sku2.mpxp  (384 KB)
```

The `.mpxp` file holds the network, training calibration, safety limits and test inputs. The
robot uses those inputs to verify its policy calculations.

## 2. Upload it to the robot

The robot needs firmware with RL policy upload support. Connect it and your computer to the same
Wi-Fi, then read the IP on its screen; it can change between sessions. On the robot's
`MP4-XXXXXX` hotspot, omit `--ip`.

```bash
mpx rl upload build/rl_walker_sku2.mpxp --ip <robot-ip>
```

```
📤 Uploading rl_walker_sku2.mpxp (384 KB) to 192.168.1.50:80 …
✅ Loaded as 'custom': rl_walker_sku2 (trained for sku2; this robot: sku2)
```

The robot saves it in flash as the policy `custom`, then self-tests it.

## 3. Run it: lifted first, then on the floor

**First run: robot lifted on a stand, all four feet free.** Hands off and keep it still at the
start (it measures its gyro in the first second).

```bash
mpx rl run --vx 0.05 --seconds 5 --ip <robot-ip>
```

It stands for 2 seconds, walks for 5 seconds and stops. Press **Ctrl+C** to stop the run. If
the computer loses Wi-Fi, the robot stops automatically within 2 seconds.

**Then on the floor**, with space around it:

```bash
mpx rl run --vx 0.10 --seconds 10 --ip <robot-ip>     # forward
mpx rl run --wz 1.0  --seconds 5  --ip <robot-ip>     # turn in place
mpx rl run --vy 0.05 --seconds 5  --ip <robot-ip>     # sideways
mpx rl run --seconds 0 --ip <robot-ip>                # stand and balance until Ctrl+C
mpx rl log -o run.csv --ip <robot-ip>                 # the last run, one line per 20 ms
```

After a reboot, the robot may start with its built-in walk. Switch back with
`mpx rl use custom --ip <robot-ip>`. In the app, find it under **Skills → RL skills** as **Your
uploaded policy** and tap **Open** to run it.

## 4. Publish it (after testing)

Generate a store manifest in the project root, review its metadata, then publish through a store
with RL support:

```bash
mpx rl manifest build/rl_walker_sku2.mpxp --slug my-walker
mpx publish .
```

New listings start hidden. Use `mpx visibility <your-username>~my-walker public` to make yours public.
The policy stays private to you unless you change its visibility. See
[docs/PUBLISHING.md](../../docs/PUBLISHING.md) for metadata and pricing.

## 5. Script it from Python

`walk_pattern.py` drives the walker through a pattern: stand, forward, turn left, forward,
sideways, stand. It uses the SDK's `RobotClient`:

```bash
python walk_pattern.py --ip <robot-ip> --dry     # check: computes everything, no servo moves
python walk_pattern.py --ip <robot-ip>
```

Edit `PATTERN` at the top to make your own route. Keep speeds at or below 0.15 m/s and
1.5 rad/s at first.

## 6. Train your own

The walker was trained in [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl)
with robot models from [mini_pupper_4_sim](https://github.com/mangdangroboticsclub/mini_pupper_4_sim).
Fine-tune it there on Linux with an NVIDIA GPU, then export the result to a folder like
`policies/sku2` and follow steps 1–4:

```bash
# in mini_pupper_4_rl
sh mp4_rl/skills/walker/recipes/sku2/step1.sh
.venv/bin/python -m mp4_rl.common.export runs/walker_step1/<run>/model_<k>.pt runs/exports/my_walker

# here
mpx rl export ../mini_pupper_4_rl/runs/exports/my_walker --name my_walker
mpx rl upload build/my_walker.mpxp
```

See also: [robot safety and controls](../../docs/rl/ROBOT.md) ·
[policy export](../../docs/rl/EXPORT.md) · [troubleshooting](../../docs/rl/TROUBLESHOOTING.md).
