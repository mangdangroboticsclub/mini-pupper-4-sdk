# Example: the RL walker (an RL skill)

A walk policy trained with reinforcement learning in simulation, running on the robot's own
ESP32 at 50 Hz. It walks in every direction, turns in place and rides out shoves. This folder has
the trained walker for both robots, ready to put on the robot. No GPU is needed for this
example.

```
rl_walker/
  policies/sku2/       the walker for the SKU2 (long body): policy.npz + its calibration
  policies/sku1/       the walker for the SKU1 (short body)
  walk_pattern.py      script a walk (forward, turn, sideways) from Python
  SOURCE.md            where the policies come from
```

## 1. Export: pack the policy for the robot

With `mpx` installed ([install](../../docs/INSTALL.md)). Pick the folder for your robot:

```bash
cd examples/rl_walker
mpx rl export policies/sku2            # SKU2; use policies/sku1 for an SKU1
```

```
build/rl_walker_sku2.mpxp: rl_walker_sku2 for sku2, net [450, 128, 128, 64, 12], recovery walk (omni, decoder block), ...
✅ Exported build/rl_walker_sku2.mpxp  (384 KB)
```

The `.mpxp` file holds the network, the calibration it was trained with, the safety limits,
and test inputs. The robot uses those test inputs to check its own maths.

## 2. Upload it to the robot

The robot needs the current firmware (with policy upload). Put it on the same Wi-Fi as your
computer, and **read the IP on its screen**: that is `<robot IP>` below. It can change from day
to day, so check it each time. On its own hotspot `MP4-XXXXXX` you can leave out `--ip`.

```bash
mpx rl upload build/rl_walker_sku2.mpxp --ip <robot IP>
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
mpx rl run --vx 0.05 --seconds 5 --ip <robot IP>
```

It stands for 2 s, then steps for 5 s and stops. **Ctrl+C stops it at once.** If your laptop
loses Wi-Fi, the robot stops by itself within 2 s.

**Then on the floor**, with space around it:

```bash
mpx rl run --vx 0.10 --seconds 10 --ip <robot IP>     # forward
mpx rl run --wz 1.0  --seconds 5  --ip <robot IP>     # turn in place
mpx rl run --vy 0.05 --seconds 5  --ip <robot IP>     # sideways
mpx rl run --seconds 0 --ip <robot IP>                # stand and balance until Ctrl+C: push it gently
mpx rl log -o run.csv --ip <robot IP>                 # the last run, one line per 20 ms
```

After a reboot the robot starts with its built-in walk. Switch back with
`mpx rl use custom --ip <robot IP>`. In the app it is under **Skills → RL skills** as **Your
uploaded policy** (tap **Open** to run it from the phone).

## 4. Publish it (after testing)

Generate the marketplace manifest above the policy, review its metadata, then publish through a
store with RL support:

```bash
mpx rl manifest build/rl_walker_sku2.mpxp --slug my-walker
mpx publish .
```

New listings start hidden. Use `mpx visibility <your-username>~my-walker public` to make one public.
The policy stays private to you unless you change its visibility. See
[docs/PUBLISHING.md](../../docs/PUBLISHING.md) for metadata and pricing.

## 5. Script it from Python

`walk_pattern.py` drives the walker through a pattern: stand, forward, turn left, forward,
sideways, stand. It uses the SDK's `RobotClient`:

```bash
python walk_pattern.py --ip <robot IP> --dry     # check: computes everything, no servo moves
python walk_pattern.py --ip <robot IP>
```

Edit `PATTERN` at the top to make your own route. Keep speeds at or below 0.15 m/s and
1.5 rad/s at first.

## 6. Train your own

The walker was trained in [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl)
on the robot models of [mini_pupper_4_sim](https://github.com/mangdangroboticsclub/mini_pupper_4_sim).
To make your own version, fine-tune it there (Linux + NVIDIA GPU) and export it. That gives you a
folder like `policies/sku2`, and steps 1-4 above are then the same:

```bash
# in mini_pupper_4_rl
sh mp4_rl/skills/walker/recipes/sku2/step1.sh
.venv/bin/python -m mp4_rl.common.export runs/walker_step1/<run>/model_<k>.pt runs/exports/my_walker

# here
mpx rl export ../mini_pupper_4_rl/runs/exports/my_walker --name my_walker
mpx rl upload build/my_walker.mpxp
```

More detail: [robot safety and controls](../../docs/rl/ROBOT.md) ·
[policy export](../../docs/rl/EXPORT.md) · [troubleshooting](../../docs/rl/TROUBLESHOOTING.md).
