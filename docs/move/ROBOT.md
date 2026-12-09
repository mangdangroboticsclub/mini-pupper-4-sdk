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

Next: [publish the skill](PUBLISH.md), or see [Move troubleshooting](TROUBLESHOOTING.md).
