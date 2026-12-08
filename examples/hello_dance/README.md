# Example: Hello Dance (a Move skill)

Mini Pupper says hello. It shows a happy face, looks left and right, wiggles, walks forward,
turns left, and then stands still again. The whole skill takes about 12 seconds and is written in
C, in about 60 lines.

```
hello_dance/
  src/hello_dance.c     the skill: on_start() runs when you start it
  include/mpx_host.h    every robot function you can call
  manifest.json         its name and description for the skill store
  Makefile              shortcuts: make build / upload / run
```

## 1. Build

From this folder, with `mpx` installed ([install](../../docs/INSTALL.md)):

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

You don't need Docker: without it, `mpx` builds with zig from `pip install "mpx[local]"`.

## 2. Try it in the browser (optional)

Open the [Move Skill Tester](https://md-robotics-mp4-skill-tester.hf.space/) and load
`build/hello_dance.wasm`.

## 3. Upload it to the robot

Put the robot on the floor with some space around it, on the same Wi-Fi as your computer.
**Read the IP on the robot's screen** and use it as `<robot IP>` below. It can change from
day to day, so check it each time. On the robot's own hotspot `MP4-XXXXXX` you can leave out
`--ip`.

```bash
mpx move upload build/hello_dance.wasm --ip <robot IP>
#   ✅ Uploaded to 'hello_dance.wasm'
```

## 4. Run it

```bash
mpx move run hello_dance.wasm --ip <robot IP>
#   ✅ started
```

The skill stays on the robot. In the app it appears under **Skills → Move skills** as
**Hello Dance** ("Installed on the robot"): run it from there, or put it on a controller button
(Home → the pencil on the pad). Run it again whenever you like, or see what is installed with
`mpx move list --ip <robot IP>`. Remove it with `mpx move delete hello_dance.wasm --ip <robot IP>`.

With `make` (macOS, Linux): `make build upload run MPX_HOST=<robot IP>`.

## 5. Make it yours

Open `src/hello_dance.c` and change the dance. The robot's functions are all in
`include/mpx_host.h`. Some to start with:

| Call | Does |
|---|---|
| `robot_gait((int)"advance")` … `robot_gait((int)"none")` | start a built-in move, then stop it (`back`, `left`, `right`, `turnL`, `turnR`, `wiggle`, `lookup`, `jump`, …) |
| `robot_delay_ms(1000)` | wait 1 s |
| `display_show_emotion((int)"happy")` | a face on the screen |
| `display_show_text((int)"Hi!")` | text on the screen |
| `robot_set_body_pose(...)`, `robot_set_servo_deg(...)` | poses and single joints (see the header) |

Then build, upload and run again. To share it in the skill store, give it your own `slug` and
`title` in `manifest.json` and see [docs/PUBLISHING.md](../../docs/PUBLISHING.md).

More about Move skills: [build and test](../../docs/move/BUILD.md) ·
[robot operation](../../docs/move/ROBOT.md) · [troubleshooting](../../docs/move/TROUBLESHOOTING.md).
