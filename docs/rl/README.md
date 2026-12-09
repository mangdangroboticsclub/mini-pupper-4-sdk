# RL skills

RL skills run trained neural-network policies directly on Mini Pupper 4's ESP32 at 50 Hz. Use
the included walker without a GPU; train a policy only when you need different behavior.

The network runs on the robot, not on your computer. During a run, the SDK sends commands and
keepalives while the firmware handles the 50 Hz control loop:

```mermaid
sequenceDiagram
    participant CLI as mpx on your computer
    participant Robot as Mini Pupper 4 firmware
    CLI->>Robot: Upload .mpxp and select policy
    CLI->>Robot: Start run with velocity and duration
    par Robot control loop
        loop Every 20 ms (50 Hz)
            Robot->>Robot: Read sensors, evaluate policy, update servos
        end
    and SDK keepalives
        loop Every 0.25 seconds
            CLI->>Robot: Keepalive
        end
    end
    Note over Robot: Stop within 2 seconds if keepalives stop
```

## Try the example

Connect to the robot and read its IP address from the screen. On its own hotspot, you can omit
`--ip` to use `192.168.2.1`.

Choose the folder matching your robot: `policies/sku1` for SKU1 or `policies/sku2` for SKU2.

```sh
cd examples/rl_walker
mpx rl export policies/sku2
mpx rl upload build/rl_walker_sku2.mpxp --ip <robot-ip>
```

The robot saves the uploaded policy as `custom` and self-tests it.

## Operate safely

> **First run:** lift the robot on a stand with all four feet free. Keep hands off and keep the
> robot still while it starts and measures its gyro. Use a clear, level floor only after this
> test succeeds.

Start slowly:

```sh
mpx rl run --vx 0.05 --seconds 5 --ip <robot-ip>
```

The robot stands for two seconds, walks for five, then stops. **Ctrl-C** stops the run. If the
computer loses Wi-Fi, the robot stops automatically within two seconds.

After a reboot, select the uploaded policy again if necessary:

```sh
mpx rl use custom --ip <robot-ip>
```

## Train and export your own policy

Training uses [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) on
Linux with an NVIDIA GPU. Once training produces a policy folder containing `policy.npz` and its
calibration contract, the workflow is the same:

```sh
mpx rl export /path/to/my_policy --name my_walker
mpx rl upload build/my_walker.mpxp --ip <robot-ip>
mpx rl run --policy custom --vx 0.05 --seconds 5 --ip <robot-ip>
```

## Learn more

- [Export policies](EXPORT.md) — package networks and configure skill behavior.
- [Run on the robot](ROBOT.md) — safety, controls, recovery and logs.
- [Train your own policy](TRAINING.md) — training requirements and example projects.
- [Publish RL policies](PUBLISH.md) · [RL troubleshooting](TROUBLESHOOTING.md).
- [Command reference](../COMMANDS.md#rl-commands) · [Walker example](../../examples/rl_walker/).
- [RL guide index](GUIDE.md).
