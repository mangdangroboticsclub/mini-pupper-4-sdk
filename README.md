# Mini Pupper 4 SDK

**`mpx`** is a command-line SDK for building Mini Pupper 4 skills: Move animations and
locomotion, trained RL policies, and Web browser automations. Develop on your computer, test on
the robot, and optionally publish through the MangDang skill store.

## Install

Python 3.10 or newer is required.

```sh
pip install "mpx[all] @ https://github.com/mangdangroboticsclub/mini_pupper_4_sdk/archive/refs/heads/main.zip"
mpx doctor
```

> Install from the repository above. The unrelated `mpx` package on PyPI is not this SDK.

[Installation, extras and troubleshooting →](docs/INSTALL.md)

## Create your first skill

Move is the simplest place to start. Connect your computer and robot to the same network and use
the IP address shown on the robot. On its `MP4-XXXXXX` hotspot, `--ip` can be omitted.

```sh
mpx move init my_skill --yes
cd my_skill
mpx move build src/my_skill.c --validate
mpx move upload build/my_skill.wasm --ip <robot-ip>
mpx move run my_skill.wasm --ip <robot-ip>
```

Put the robot on a clear, level surface before running the skill. Edit `src/my_skill.c`, then
build, upload and run again.

[Move quickstart and next steps →](docs/move/README.md)

## Choose a skill family

| Family | Use it for | Documentation |
|---|---|---|
| **Move** | Stand, walk, turn, dance and gesture animations | [Move skills](docs/move/README.md) |
| **RL** | Trained neural-network policies for robust locomotion | [RL skills](docs/rl/README.md) |
| **Web** | JavaScript browser automations using Playwright | [Web skills](docs/web/README.md) |

Each family guide contains its own quickstart, task-specific instructions and troubleshooting.
RL users should read the [safety and robot setup guide](docs/rl/ROBOT.md) before running a policy.

## Examples

- [Hello Dance](examples/hello_dance/) — complete Move skill with source, build and upload steps.
- [RL Walker](examples/rl_walker/) — trained policies, export, robot testing and training links.

## Publish

Publishing is optional for private robot testing. When your skill is ready, see its family
publishing guide and the shared [metadata and manifest reference](docs/PUBLISHING.md).
New store listings start hidden.

## Reference and help

- [Command reference](docs/COMMANDS.md)
- [Move troubleshooting](docs/move/TROUBLESHOOTING.md)
- [RL troubleshooting](docs/rl/TROUBLESHOOTING.md)
- [Web troubleshooting](docs/web/TROUBLESHOOTING.md)
- [Changelog](CHANGELOG.md) · [License](LICENSE)
