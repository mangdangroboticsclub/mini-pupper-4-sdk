# Build and test Move skills

[Move quickstart](README.md) · [Guide index](GUIDE.md) · [Robot operation](ROBOT.md)

## Prerequisites

Run `mpx doctor` to inspect your setup. Move builds use one of these toolchains:

| Setup | Best for |
|---|---|
| Docker Desktop or Engine | Automatic, pinned C/WAT/TypeScript build environment. |
| `pip install "mpx-sdk[local]"` | C and WAT builds without Docker. |
| WASI SDK | Local C builds; install `clang` under `/opt/wasi-sdk` or set `WASI_CC`. |
| AssemblyScript | Local TypeScript builds; install with `npm install -g assemblyscript`. |

Docker is optional for Move. It is used automatically when available unless you pass `--local`.

## Create a project

```sh
mpx move init my_skill                 # C, the default
mpx move init my_skill --lang wat      # WebAssembly text
mpx move init my_skill --lang ts       # TypeScript / AssemblyScript
```

Use `--dir` to choose another output directory or `--yes` to accept metadata defaults. Other
metadata options are `--slug`, `--title` and `--version`.

A C project contains:

```text
my_skill/
├── src/my_skill.c       Skill source; on_start() is its entry point
├── include/mpx_host.h   Available robot host functions
├── manifest.json        Store listing metadata
├── GUIDE.md             Language-specific guide
├── media/               Optional store artwork
├── Makefile             Build, upload, run and publish shortcuts
└── build/               Compiled .wasm output
```

## Write a skill

C skills include the generated host header:

```c
#include "mpx_host.h"
```

The header documents display, movement, pose, servo, delay and other functions. WAT projects include
`include/host_functions.md`; TypeScript projects include `include/mpx_env.ts`.

Move skills have no direct hardware access. They call firmware host functions for display,
movement, poses and servos:

```mermaid
flowchart LR
    Source["C, WAT or TypeScript"] -->|"mpx move build"| Wasm[".wasm skill"]
    Wasm -->|"upload + run"| Runtime
    subgraph Robot["Mini Pupper 4"]
        Runtime["Move runtime"] -->|"host calls through<br/>the versioned ABI"| Host["Robot firmware"]
        Host --> Hardware["Display, servos<br/>and built-in gaits"]
    end
```

The runtime limits linear memory to **128 KB** and execution to **60 seconds**.

## Build

```sh
mpx move build src/my_skill.c
mpx move build src/my_skill.c --validate
mpx move build src/my_skill.c --inspect
```

By default, output goes to `build/my_skill.wasm`.

| Option | Purpose |
|---|---|
| `-o <path>` | Choose the output `.wasm` path. |
| `--validate` | Validate the compiled WebAssembly. |
| `--inspect` | Show WebAssembly imports and exports. |
| `--show-toolchains` | List detected local tools and exit. |
| `--local` | Use local tools even when Docker is available. |

For projects generated with a Makefile, `make build`, `make upload` and `make run` wrap the same
commands. Set the robot address with `MPX_HOST=<robot-ip>`.

## Test without a robot

Load the compiled `.wasm` file in the
[Move Skill Tester](https://md-robotics-mp4-skill-tester.hf.space/) to check its behavior before
uploading. Then test movement carefully on the robot.

Next: [upload and run on the robot](ROBOT.md).
