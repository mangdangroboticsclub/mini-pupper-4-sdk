# Move skills

A **Move skill** is a small program that runs on the robot's ESP32 inside a WebAssembly sandbox.
You write it in **C**, **WAT** or **TypeScript** (AssemblyScript). It controls the robot only
through host functions (walk, poses, servos, IMU, display, sound, HTTP, …), so it cannot crash
the firmware.

## Contents

1. [Create a project](#create-a-project)
2. [Write the skill](#write-the-skill)
3. [Build](#build)
4. [Upload and run](#upload-and-run)
5. [Test without a robot](#test-without-a-robot)
6. [Upgrading mpx](#upgrading-mpx)
7. [Upgrading to a new host ABI](#upgrading-to-a-new-host-abi)
8. [Limits](#limits)

## Create a project

```bash
mpx move init dance --lang c      # or --lang wat, --lang ts
```

```
dance/
  src/dance.c          your skill: on_start() is called when it runs
  include/mpx_host.h   every host function (C); mpx_env.ts (TS), host_functions.md (WAT)
  manifest.json        store metadata (docs/PUBLISHING.md)
  media/README.md      optional icon/banner artwork instructions
  GUIDE.md             this project's guide
  Makefile             build / upload / run / publish shortcuts
```

| `init` flag | Meaning |
|---|---|
| `--dir/-d DIR` | output directory (default `./<name>`) |
| `--slug/-s SLUG` | store slug (default from the name) |
| `--title/-t TITLE` | store title |
| `--version V` | initial version, `X.Y.Z` (default `1.0.0`) |
| `--yes/-y` | accept the defaults, never prompt |

On a terminal without `--yes`, it prompts for the slug, the title and the version, and warns
when the slug is already taken in the store. An existing target directory fails with exit code 1.

## Write the skill

```c
#include "mpx_host.h"

void on_start(void)
{
    print((int)"Hello!\n", 7);
    robot_gait((int)"advance");      /* walk forward */
    robot_delay_ms(2000);
    robot_gait((int)"none");         /* stop */
    display_show_emotion((int)"happy");
}
```

`include/mpx_host.h` documents every host function. Most return `int`: 0, or a negative error
code. Strings are passed as pointers into the skill's memory: `(int)"text"`.

## Build

```bash
mpx move build src/dance.c                # → build/dance.wasm
mpx move build src/dance.c --validate     # check the module
mpx move build src/dance.c --inspect      # list its imports and exports with their types
```

The build uses Docker when it is installed and running. Otherwise, or with `--local`, it uses a
local toolchain: zig for C and wasmtime for WAT, both from `pip install "mpx[local]"`, so no
Docker is needed. [INSTALL.md](INSTALL.md#what-each-extra-installs) lists the order in which
toolchains are tried. `mpx doctor` shows what this computer has.

A good build's `--inspect` looks like this:

```
  import env.print : (i32, i32) -> i32
  import env.robot_gait : (i32) -> i32
  export memory : memory, 2 page(s) of 64 KB
  export on_start : () -> nil
```

## Upload and run

```bash
mpx move upload build/dance.wasm --ip <robot IP>
mpx move run dance.wasm --ip <robot IP>
mpx move list --ip <robot IP>
mpx move delete dance.wasm --ip <robot IP>
```

`<robot IP>` is the IP on the robot's screen. It can change from day to day, so read it again
each time ([Connect to the robot](../README.md#connect-to-the-robot)). On the robot's own hotspot
(`MP4-XXXXXX`), the default `192.168.2.1` works without `--ip`.

## Test without a robot

The [Move Skill Tester](https://md-robotics-mp4-skill-tester.static.hf.space/) runs a `.wasm` in
the browser against a simulated robot. `mpx move build` prints its link.

## Upgrading mpx

`mpx` ships the SDK header (`mpx_host.h`): the bundled C, AssemblyScript and WAT declarations
cover all 107 functions in host ABI v9. `mpx move init` copies it into your project's
`include/`, and the build compiles against that copy. A firmware release that changes
host-function signatures reaches your skills only after you:

1. upgrade `mpx` ([INSTALL.md](INSTALL.md#updating-and-uninstalling));
2. copy the new header into the project. `mpx move build` warns when `include/mpx_host.h`
   differs from the one it ships, and prints where the new one is;
3. rebuild from clean: `rm -rf build && mpx move build src/<name>.c`.

Binaries built by the previous version keep the old import types. Uploading them again does not
fix them.

## Upgrading to a new host ABI

The firmware registers each host function as a WAMR native symbol with an exact signature string
(`($i)i`, `(fff)i`, `()i`, …). WAMR requires the type a skill *imports* to match it character
for character. A mismatch does not warn at build time. It fails at run time on the robot, on the
first call:

```
failed to check signature '($i)i' and resolve pointer params for import function (env print)
warning: failed to link import function (env, print)
E wasm_sandbox: WASM execution failed: Exception: failed to call unlinked import function (env, print)
```

Those three lines mean one thing: **the binary was built against an older SDK header than the
firmware implements**. Nothing is wrong with the upload, the network or the store.

1. Upgrade `mpx` and the project's header ([Upgrading mpx](#upgrading-mpx)).
2. Delete the stale output: `rm -rf build`.
3. Rebuild: `mpx move build src/<name>.c`.
4. Check: `mpx move build src/<name>.c --inspect`. Every host import must show its return type,
   e.g. `env.print : (i32, i32) -> i32`, not `-> nil`.
5. Upload and run again.
6. If it still traps, the firmware and `mpx` disagree on the ABI version. Call
   `mpx_abi_version()` in the skill and upgrade whichever side is older. Since host ABI v2,
   `print`, `robot_gait`, `robot_set_config`, `robot_delay_ms`, the `robot_ik_*` family and the
   other setters return `int` (0 or a negative error code) instead of `void`.

A v1 binary never runs on v2 firmware, and a v2 binary never runs on v1 firmware: recompile, do not
re-upload. Publish the rebuild so the store stops serving the old bytes.

## Limits

| | |
|---|---|
| Size | up to 256 KB per `.wasm` upload |
| Memory | 128 KB linear memory (PSRAM) |
| Time | a run is stopped after 60 s |
| Concurrency | one skill at a time (`409`: another skill is running) |
| Hardware | only through host functions |
