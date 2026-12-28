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

## Manifest ABI, timeout and embedded metadata

`mpx move build` writes `abi` (the SDK's `MPX_ABI_VERSION`), `timeout_ms`, `robots` and
auto-detected `features` into `manifest.json`, and embeds them inside the `.wasm` in an `"mpx"`
custom section. When the robot runs the uploaded skill it applies that `timeout_ms` as its
watchdog: the default `60000` stops a runaway skill after 60 seconds, and `0` runs until
explicitly stopped. `mpx move inspect <file.wasm>` shows the metadata embedded in a binary.

## ABI reporting to the PWA

`GET /v1/skills/registry` reports the firmware's host ABI version as top-level `abi_version`,
alongside each installed skill's declared `abi` and a `compatible` boolean (`abi` unset or `0`
is treated as compatible/unspecified). The PWA compares the two: a skill whose `abi` is greater
than the firmware's `abi_version` is flagged with an ABI mismatch message, cannot be run from
Skills, is omitted from Home quick actions, and is blocked from Store install or PWA `.wasm`
upload until the firmware is updated. Older firmware that does not report `abi_version` is not
blocked by the PWA.

Next: [publish the skill](PUBLISH.md), or see [Move troubleshooting](TROUBLESHOOTING.md).
