# Mini Pupper 4 SDK (`mpx`)

**The developer toolkit for Mini Pupper 4.** One command-line tool, `mpx`, to create skills
for the robot, try them on the real robot, and publish them in the MangDang skill store.

| Skill type | What it is | Runs on | Docker needed? |
|---|---|---|---|
| **Move skills** | Robot programs in C, WAT or TypeScript, compiled to WebAssembly | the robot's ESP32 | **No** |
| **RL skills** | Walk policies trained with reinforcement learning in simulation | the robot's ESP32, at 50 Hz | **No** |
| **Web skills** | JavaScript automations run by the MangDang cloud worker | the cloud | only to test locally |

```
 your computer                                   Mini Pupper 4
 ┌─────────────────────────────────┐   Wi-Fi    ┌────────────────────────────┐
 │ mpx move build  → skill.wasm    │ ─────────> │ /v1/skills  (WASM sandbox)  │
 │ mpx rl export   → policy.mpxp   │ ─────────> │ /v1/policy  (RL runner)     │
 │ mpx publish     → skill store   │            │ ESP32-S3, mpx-dog firmware  │
 └─────────────────────────────────┘            └────────────────────────────┘
```

---

## Contents

1. [Requirements](#requirements)
2. [Install](#install)
3. [Connect to the robot](#connect-to-the-robot)
4. [Quick start: a Move skill](#quick-start-a-move-skill)
5. [Quick start: an RL skill](#quick-start-an-rl-skill)
6. [Quick start: a Web skill](#quick-start-a-web-skill)
7. [Examples](#examples)
8. [Command reference](#command-reference)
9. [Documentation](#documentation)
10. [Troubleshooting](#troubleshooting)
11. [Related repositories](#related-repositories)

---

## Requirements

| | Needed for |
|---|---|
| **Python 3.10+** (Windows, macOS or Linux) | everything |
| A Mini Pupper 4 with the current firmware (`mpx-dog`) | running skills on the robot |
| Linux + NVIDIA GPU | *training* RL policies only (in [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl)) |
| Docker (optional) | testing Web skills locally; an alternative toolchain for Move skills |

**You do not need Docker** to build Move skills or to export and run RL skills: the `local`
extra installs a complete WebAssembly toolchain with `pip` (zig for C, wasmtime for WAT).

## Install

Create a virtual environment and install `mpx` with everything that needs no Docker:

**Windows (PowerShell)**
```powershell
py -m venv $HOME\mpx-venv
& $HOME\mpx-venv\Scripts\Activate.ps1
pip install "mpx[all] @ https://github.com/mangdangroboticsclub/mini_pupper_4_sdk/archive/refs/heads/main.zip"
```

**macOS / Linux**
```bash
python3 -m venv ~/mpx-venv
source ~/mpx-venv/bin/activate
pip install "mpx[all] @ https://github.com/mangdangroboticsclub/mini_pupper_4_sdk/archive/refs/heads/main.zip"
```

Then check the setup:
```bash
mpx --version
mpx doctor
```

| Install | Packages | For |
|---|---|---|
| base install | `Pillow` | publishing local artwork as WebP |
| `mpx[local]` | `ziglang`, `wasmtime` | building Move skills without Docker |
| `mpx[rl]` | `numpy` | `mpx rl export` |
| `mpx[all]` | both | recommended |

> Do not run `pip install mpx` on its own: the `mpx` name on PyPI belongs to an unrelated
> package. Install from this repository as shown above.

Other ways to install (from a clone for development, with `pipx`, with Docker) and per-OS
notes are in [docs/INSTALL.md](docs/INSTALL.md).

## Connect to the robot

`mpx` talks to the robot over HTTP, so every command that talks to the robot needs its
address. Put the robot and your computer on the same Wi-Fi, then:

1. **Read the IP on the robot's screen**, for example `192.168.1.50`. It can change from day
   to day (your router gives it out), so read it again each time you start working.
2. **Add `--ip <that IP>` to every robot command**: `upload`, `run`, `list`, `delete`, and
   every `mpx rl` command except `export`.

```bash
mpx doctor --robot --ip 192.168.1.50          # check: ✅ Reachable
mpx move upload build/hello.wasm --ip 192.168.1.50
mpx rl run --vx 0.05 --seconds 5 --ip 192.168.1.50
```

`build`, `init` and `rl export` work on your computer only and take no `--ip`.

| How you connect | Robot address | `--ip` |
|---|---|---|
| Same Wi-Fi as your computer | the IP on the robot's screen | **needed**, every time |
| The robot's own hotspot `MP4-XXXXXX` | always `192.168.2.1` | not needed (the default) |

`--ip` always wins. To skip typing it for a whole terminal session, you can set it once with
`$env:MPX_HOST = "192.168.1.50"` (PowerShell) or `export MPX_HOST=192.168.1.50`
(macOS, Linux). That setting is forgotten when you close the terminal.

## Quick start: a Move skill

```bash
mpx move init hello --lang c --yes      # create a project: src/hello.c, include/, manifest.json
cd hello
mpx move build src/hello.c --validate   # → build/hello.wasm (no Docker needed)
mpx move upload build/hello.wasm --ip <robot IP>   # copy it to the robot (IP: on its screen)
mpx move run hello.wasm --ip <robot IP>            # run it: the robot walks forward for 2 s
```

The robot's API (`robot_gait`, `robot_set_body_pose`, servos, IMU, display, sound, …) is declared in
`include/mpx_host.h`. The whole workflow is in [docs/MOVE_SKILLS.md](docs/MOVE_SKILLS.md):
languages, the API, testing in the browser, and upgrading.

## Quick start: an RL skill

RL skills are walk policies trained in simulation
([mini_pupper_4_sim](https://github.com/mangdangroboticsclub/mini_pupper_4_sim) +
[mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl)). The robot's
ESP32 runs them itself at 50 Hz. Try the shipped walker first:

```bash
git clone https://github.com/mangdangroboticsclub/mini_pupper_4_rl.git
mpx rl export mini_pupper_4_rl/mp4_rl/skills/walker/policies/sku2   # → build/walker_sku2.mpxp
mpx rl upload build/walker_sku2.mpxp --ip <robot IP>    # saved and self-tested as "custom"
mpx rl run --vx 0.05 --seconds 10 --ip <robot IP>       # stand 2 s, walk 10 s; Ctrl+C stops at once
mpx rl log -o run.csv --ip <robot IP>                   # the run, step by step
mpx rl manifest build/walker_sku2.mpxp --slug my-walker # generate manifest.json
mpx publish .                                           # requires an RL-enabled gateway
```

Use `policies/sku1` for an SKU1 robot. The same walker is in
[examples/rl_walker](examples/rl_walker/), so you can skip the clone. **Start every new policy
with the robot lifted on a stand.** Training your own policy, evaluating it in simulation, safety and troubleshooting:
[docs/RL_SKILLS.md](docs/RL_SKILLS.md).

## Quick start: a Web skill

```bash
mpx web init shop.example.com      # manifest.json, skill.js, GUIDE.md
mpx web up                         # local AWA worker + storage (Docker)
mpx web seed shop.example.com      # load the skill into the local worker
mpx web session start <skill_id> --robot <uuid>
```

See the generated `GUIDE.md`, and [docs/PUBLISHING.md](docs/PUBLISHING.md) to publish.

## Examples

Ready-to-run projects in [`examples/`](examples/), each with a step-by-step README:

| Example | Type | What it shows |
|---|---|---|
| [hello_dance](examples/hello_dance/) | Move skill (C) | a face, a look around, a wiggle, a walk and a turn: build → upload → run, then make it yours |
| [rl_walker](examples/rl_walker/) | RL skill | the trained walker for SKU1 and SKU2: export → upload → run, and `walk_pattern.py` to script a route from Python |

```bash
cd examples/hello_dance
mpx move build src/hello_dance.c
mpx move upload build/hello_dance.wasm --ip <robot IP>
mpx move run hello_dance.wasm --ip <robot IP>

cd ../rl_walker
mpx rl export policies/sku2
mpx rl upload build/rl_walker_sku2.mpxp --ip <robot IP>
mpx rl run --vx 0.05 --seconds 5 --ip <robot IP>
```

## Command reference

| Command | Description |
|---|---|
| `mpx doctor [--robot]` | check Python, toolchains, Docker and (optionally) the robot |
| **Move skills** | |
| `mpx move init <name> --lang c\|wat\|ts` | create a project |
| `mpx move build <src> [--validate] [--inspect] [--local]` | compile to `.wasm` (Docker if running, else local) |
| `mpx move upload <x.wasm>` · `mpx move run <x.wasm>` | install on the robot · run it |
| `mpx move list` · `mpx move delete <x.wasm>` | manage the robot's skills |
| **RL skills** | |
| `mpx rl export <policy dir> [-o x.mpxp]` | pack a trained policy for the robot |
| `mpx rl manifest <x.mpxp>` | generate its marketplace `manifest.json` |
| `mpx rl upload <x.mpxp>` | install it on the robot as `custom` |
| `mpx rl status` · `mpx rl use <name>` | what the robot has loaded · switch policy |
| `mpx rl run [--vx --vy --wz --seconds --dry]` · `mpx rl stop` | run it (Ctrl+C stops) · stop |
| `mpx rl log [-o run.csv]` | download the last run's log |
| **Web skills** | |
| `mpx web init\|seed\|session\|list\|readme\|delete\|up\|down` | build and test Web skills |
| **Store** | |
| `mpx signup` · `mpx login` · `mpx logout` | your developer account |
| `mpx publish [dir] [--price N --currency ISO]` | publish or update a skill |
| `mpx visibility <id> public\|hidden` | show or hide a listing |
| `mpx search` · `mpx info <id>` · `mpx versions <id>` | browse the store |
| `mpx update-manifest [dir]` | edit `manifest.json` metadata |

Every command has `--help`. Robot commands take `--ip` / `--port` (environment: `MPX_HOST`,
`MPX_PORT`).

## Documentation

| Guide | Contents |
|---|---|
| [docs/INSTALL.md](docs/INSTALL.md) | installing on Windows, macOS and Linux, with or without Docker |
| [docs/MOVE_SKILLS.md](docs/MOVE_SKILLS.md) | writing, building, testing and upgrading Move skills |
| [docs/RL_SKILLS.md](docs/RL_SKILLS.md) | from training in simulation to the real robot |
| [docs/PUBLISHING.md](docs/PUBLISHING.md) | manifest metadata, prices, visibility, the store |
| [docs/RL_PUBLISHING_BACKEND.md](docs/RL_PUBLISHING_BACKEND.md) | gateway, storage and app changes for RL publishing |
| [docs/001-consolidated-cli-design.md](docs/001-consolidated-cli-design.md) | design of the CLI |

## Troubleshooting

| Problem | Fix |
|---|---|
| `No C compiler for WebAssembly` | `pip install "mpx[local]"`, then `mpx doctor` |
| `Docker is installed but not running` | fine: `mpx` builds locally. Start Docker Desktop only if you want the Docker toolchain. |
| `Connection to 192.168.2.1:80 failed` | you left out `--ip`: add `--ip` with the IP on the robot's screen (or join its hotspot) |
| `Connection to 192.168.1.x:80 failed` | the robot's IP changed: read it on its screen again; same Wi-Fi as your computer? |
| `failed to call unlinked import function` on the robot | the skill was built against an older SDK: upgrade `mpx` and rebuild ([details](docs/MOVE_SKILLS.md#upgrading-to-a-new-host-abi)) |
| `mpx rl upload`: `HTTP 404` | the robot's firmware has no policy upload yet: flash the current firmware |
| `mpx rl run`: `trained for sku1, this robot is sku2` | export the policy for your robot model (`policies/sku2`), or use `--force` if you know it fits |

More in each guide's troubleshooting section.

## Related repositories

| Repository | What it holds |
|---|---|
| [mini_pupper_4_sim](https://github.com/mangdangroboticsclub/mini_pupper_4_sim) | robot models, measured data, servo models, simulation scenes (`mp4_sim`) |
| [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) | RL policies (walker, get-up): training, evaluation, export |
| [mini_pupper_4_mcu](https://github.com/mangdangroboticsclub/mini_pupper_4_mcu) | the robot firmware (ESP32-S3) |

Developer portal: <https://pay.mangdang.org/> · Move skill tester:
<https://md-robotics-mp4-skill-tester.hf.space/>

## License

Apache-2.0. See [LICENSE](LICENSE).
