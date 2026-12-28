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

The runtime limits linear memory to **128 KB** and execution to **60 seconds** by default (see
`timeout_ms` below).

## Manifest fields

Besides the common listing fields, Move `manifest.json` carries:

| Field | Meaning |
|---|---|
| `robots` | Compatible robot models: a non-empty subset of `["4", "4P", "4Q"]`. New projects default to all three. |
| `abi` | Host ABI version. Managed automatically: set to the installed SDK's `MPX_ABI_VERSION` on build and publish. |
| `timeout_ms` | Watchdog timeout in milliseconds. `0` means unlimited (no watchdog); default `60000` (60 s). Must be `0` to `2147483647`. |
| `features` | Capabilities auto-detected from the compiled module's host imports (see below). |

`mpx move build` and `mpx publish` refresh `abi` and `features`, validate `robots` and
`timeout_ms`, and write the changes back to `manifest.json`. They also embed metadata (`slug`,
`title`, `version`, `readme`, `tags`, `abi`, `timeout_ms`, `robots`, `features`) as a custom
section named `"mpx"` inside the `.wasm` itself. Firmware reads that section to populate its
skill registry and run the skill under your `timeout_ms` watchdog — so `0` really runs until
stopped, and a positive value overrides the default 60 s limit. Rebuild after changing code so
the embedded metadata stays current.

### Feature auto-detection

Feature detection parses the `.wasm` import section (no external tools needed). Every `env`
function import is mapped to the capabilities it uses:

| Feature | Example host functions |
|---|---|
| `motion` | `robot_gait`, `robot_set_body_pose`, `mpx_drive`, `mpx_foot`, `robot_ik_*`, `mpx_overlay*` |
| `servos` | `servo_*` direct bus access, `robot_set_servo_*`, `robot_read_*`, `robot_set_offset` |
| `imu` | `robot_imu_read`, `robot_imu_print` |
| `display` | `display_*` canvas, face and brightness calls |
| `audio` | `music_play`, `music_stop`, `mpx_audio_play_file`, `mpx_audio_stream_url` |
| `microphone` | `mpx_mic_start`, `mpx_mic_read`, `mpx_mic_stop` |
| `network` | `mpx_http_get`, `mpx_http_post`, `mpx_audio_stream_url` |
| `filesystem` | `fs_read`, `fs_write`, `fs_delete`, `fs_exists`, `fs_list`, `fs_info` |
| `rl` | `mpx_rl_select`, `mpx_rl_start`, `mpx_rl_cmd`, `mpx_rl_stop`, `mpx_rl_status` |

A function can contribute to more than one feature: `mpx_audio_stream_url` reports both
`audio` and `network`. Basic logging, clock, sleep, tick, trace and parameter functions are
treated as core runtime and do not add a feature on their own. Note that detection is based on
imported functions, not runtime string arguments — for example, `music_play` playing an HTTP
URL at runtime only shows `audio` unless an HTTP or streaming import is also present.

Inspect any `.wasm` at any time (without rebuilding or modifying files):

```sh
mpx move inspect build/my_skill.wasm          # human-readable report
mpx move inspect build/my_skill.wasm --json   # machine-readable JSON
```

The report shows detected features with the exact functions that triggered each one, the
minimum firmware ABI implied by those imports, the current SDK ABI, and any embedded `"mpx"`
metadata. Build also warns about unknown `env` function imports or non-`env` imports (such as
WASI calls) that firmware may not provide.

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
| `--inspect` | Show WebAssembly imports and exports via objdump (see `mpx move inspect` for feature detection). |
| `--show-toolchains` | List detected local tools and exit. |
| `--local` | Use local tools even when Docker is available. |

For projects generated with a Makefile, `make build`, `make upload` and `make run` wrap the same
commands. Set the robot address with `MPX_HOST=<robot-ip>`.

## Test without a robot

Load the compiled `.wasm` file in the
[Move Skill Tester](https://md-robotics-mp4-skill-tester.hf.space/) to check its behavior before
uploading. Then test movement carefully on the robot.

Next: [upload and run on the robot](ROBOT.md).
