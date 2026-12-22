# Example: Hello Dance (Move skill)

Mini Pupper shows a happy face, looks left and right, wiggles, walks forward, turns left and
stands still. The C source is about 60 lines, and the routine takes about 12 seconds.

```
hello_dance/
  src/hello_dance.c     skill source; on_start() is its entry point
  include/mpx_host.h    available robot host functions
  manifest.json         name and description for the skill store
  Makefile              shortcuts: make build / upload / run
```

## 1. Build

Install `mpx` ([instructions](../../docs/INSTALL.md)), then run from the repository root:

```bash
cd examples/hello_dance
mpx move build src/hello_dance.c --validate
```

```
  🦎 C compiler: zig (from the ziglang package)
✅ Compiled hello_dance.c → build/hello_dance.wasm
   📦 Size: 0.6 KB
✅ hello_dance.wasm is valid
```

Without Docker, `mpx` builds with zig from `pip install "mpx-sdk[local]"`.

## 2. Try it in the browser (optional)

Open the [Move Skill Tester](https://md-robotics-mp4-skill-tester.hf.space/) and load
`build/hello_dance.wasm`.

## 3. Upload it to the robot

Place the robot on a clear, level surface and connect it and your computer to the same Wi-Fi.
Read the IP on the robot's screen; it can change between sessions. On the robot's `MP4-XXXXXX`
hotspot, omit `--ip`.

```bash
mpx move upload build/hello_dance.wasm --ip <robot-ip>
#   ✅ Uploaded to 'hello_dance.wasm'
```

## 4. Run it

```bash
mpx move run hello_dance.wasm --ip <robot-ip>
#   ✅ started
```

The skill remains on the robot under **Skills → Move skills** as **Hello Dance**. Run it from
the app or assign it to a controller button (**Home → pad pencil**). List installed skills with
`mpx move list --ip <robot-ip>`; remove this one with
`mpx move delete hello_dance.wasm --ip <robot-ip>`.

With `make` (macOS, Linux): `make build upload run MPX_HOST=<robot-ip>`.

## 5. Customize the dance

Edit `src/hello_dance.c`. The available robot functions are in `include/mpx_host.h`:

| Call | Purpose |
|---|---|
| `robot_gait((int)"advance")` … `robot_gait((int)"none")` | start a built-in move, then stop it (`back`, `left`, `right`, `turnL`, `turnR`, `wiggle`, `lookup`, `jump`, …) |
| `robot_delay_ms(1000)` | wait 1 s |
| `display_show_emotion((int)"happy")` | a face on the screen |
| `display_show_text((int)"Hi!")` | text on the screen |
| `robot_set_body_pose(...)`, `robot_set_servo_deg(...)` | poses and single joints (see the header) |

Then build, upload and run again. To share it in the skill store, give it your own `slug` and
`title` in `manifest.json` and see [docs/PUBLISHING.md](../../docs/PUBLISHING.md).

See also: [build and test](../../docs/move/BUILD.md) ·
[robot operation](../../docs/move/ROBOT.md) · [troubleshooting](../../docs/move/TROUBLESHOOTING.md).
