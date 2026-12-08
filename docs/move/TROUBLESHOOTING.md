# Move troubleshooting

[Move quickstart](README.md) · [Build and test](BUILD.md) · [Robot operation](ROBOT.md)

| Symptom | What to do |
|---|---|
| No C compiler | Start Docker, or install the SDK with the `local` extra. Run `mpx doctor`. |
| TypeScript compiler missing | Start Docker, or run `npm install -g assemblyscript`. |
| Robot unreachable | Check Wi-Fi and the IP on its screen. Run `mpx doctor --robot --ip <robot-ip>`. |
| Wrong filename at run time | `mpx move run` takes the uploaded filename, such as `my_skill.wasm`, not the source path. |
| Validation fails | Rebuild with `--validate`; use `--inspect` to check imports and exports. |
| Skill exceeds a runtime limit | Keep linear memory below 128 KB and execution below 60 seconds. |
| Skill does not appear in the app | Confirm upload succeeded and look under **Skills → Move skills**. |

See [installation troubleshooting](../INSTALL.md#troubleshooting) for Python and pip issues.
