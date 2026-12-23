# Run Move skills on the robot

[Move quickstart](README.md) · [Build and test](BUILD.md) · [Troubleshooting](TROUBLESHOOTING.md)

## Upload and run

Put the robot on a clear, level surface and connect it to the same network as your computer. Read
its current IP from the screen. On its `MP4-XXXXXX` hotspot, `--ip` can be omitted.

```sh
mpx move upload build/my_skill.wasm --ip <robot-ip>
mpx move run my_skill.wasm --ip <robot-ip>
mpx move list --ip <robot-ip>
mpx move delete my_skill.wasm --ip <robot-ip>
```

The uploaded skill remains on the robot and appears under **Skills → Move skills** in the app.
Use `mpx move list --all` to include non-WASM files. `delete` asks for confirmation unless `--yes`
is supplied.

`mpx move upload`, `run`, `list` and `delete` accept `--port` when the robot uses a non-default
HTTP port.

## Host ABI compatibility

Robot host functions use a versioned application binary interface (ABI). If the firmware reports
an ABI mismatch, install the SDK version matching that firmware, rebuild the skill, and upload the
new `.wasm` file. Do not reuse a binary built against an incompatible host ABI.

| SDK release | Move host ABI |
|---|---|
| 0.3.x | v9 |
| 0.4.x | v10 |

ABI v10 adds `mpx_rl_select`, `mpx_rl_start`, `mpx_rl_cmd`, `mpx_rl_stop` and `mpx_rl_status` for
on-device RL policies. Existing imports are unchanged, so skills built for v9 continue to run on
v10 firmware. Firmware on v9 should use SDK 0.3.4:

```sh
python -m pip install "mpx-sdk[all]==0.3.4"
```

A module importing any v10 function requires v10 firmware. Calling `mpx_abi_version()` before that
function does not provide a v9 fallback: WAMR resolves all imports before `on_start` can run. Build
the skill without v10 imports for older firmware.

Next: [publish the skill](PUBLISH.md), or see [Move troubleshooting](TROUBLESHOOTING.md).
