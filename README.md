# Mini Pupper 4 SDK

**`mpx`** is a Python SDK and command-line tool for Mini Pupper 4. Use it to create, build, test
and publish Move animations and locomotion, reinforcement-learning (RL) policies, and Web browser
automations.

## How the pieces fit

Move and RL skills run on the robot. Web skills run in a sandboxed browser on a local or cloud
Agentic Web Actions (AWA) worker, not on the robot. The MPX app installs and runs robot skills and
assigns Web skills to robots. Cloud services provide accounts, the MangDang skill store and the
core gateway used for publishing.

```mermaid
flowchart LR
    Source["Move, RL or Web<br/>skill source"] --> CLI["MPX Python SDK / mpx CLI<br/>on your computer"]
    CLI -->|"direct LAN upload<br/>.wasm or .mpxp"| Robot["Mini Pupper 4<br/>Move and RL runtime"]
    CLI -->|"seed local project files"| Local["Local AWA worker<br/>Docker on your computer"]
    CLI -->|"publish Move, RL or Web"| Services["Cloud services<br/>skill store + core gateway"]
    CLI -->|"start / action for robot UUID<br/>configured cloud worker"| Cloud["Cloud AWA worker<br/>Web runtime"]
    Services -->|"published Web package<br/>+ assignment check"| Cloud
    Services -->|"published Web package<br/>+ assignment check"| Local
    Services -->|"download Move / RL releases"| App["MPX app"]
    App -->|"run installed robot skills"| Robot
    App -->|"assign Web skill to robot"| Services
    Local --> Sites["Websites"]
    Cloud --> Sites
```

Publishing distributes a release; it does not upload directly to the robot. Store visibility and
robot assignment are separate settings. Every Web session requires a published, assigned skill;
the robot UUID supplies authorization context while the browser runs on the worker. Move and RL
development does not require publishing.

## Install

Python 3.10 or newer is required.

```sh
python -m pip install "mpx-sdk[all]"
mpx doctor
```

To install an exact version, use for example `python -m pip install "mpx-sdk[all]==0.3.4"`.
The PyPI distribution is named `mpx-sdk`; the unrelated `mpx` package on PyPI is not this SDK.
Versioned wheels and source archives are also available from
[GitHub Releases](https://github.com/mangdangroboticsclub/mpx-sdk/releases).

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
| **RL** | Trained neural-network policies for locomotion and recovery | [RL skills](docs/rl/README.md) |
| **Web** | JavaScript browser automations using Playwright | [Web skills](docs/web/README.md) |

Each family guide includes a quickstart, task-specific instructions and troubleshooting. Read the
[RL safety and robot setup guide](docs/rl/ROBOT.md) before running a policy.

## Examples

- [Hello Dance](examples/hello_dance/) — complete Move skill with source, build and upload steps.
- [RL Walker](examples/rl_walker/) — trained policies, export, robot testing and training links.

## Publish

Publishing is optional for private robot testing. When your skill is ready, see its family
publishing guide and the shared [metadata and manifest reference](docs/PUBLISHING.md).

## Reference and help

- [Command reference](docs/COMMANDS.md)
- [Move troubleshooting](docs/move/TROUBLESHOOTING.md)
- [RL troubleshooting](docs/rl/TROUBLESHOOTING.md)
- [Web troubleshooting](docs/web/TROUBLESHOOTING.md)
- [Changelog](CHANGELOG.md) · [License](LICENSE)
