# Move skills

Move skills are small WebAssembly programs that run on the robot. Use them for dances, gestures,
poses and locomotion. You can write them in C, WAT or TypeScript (AssemblyScript).

## Create your first skill

Connect your computer to the robot. Use `192.168.2.1` on its `MP4-XXXXXX` hotspot, or the IP
address shown on its screen.

```sh
mpx move init my_skill --yes
cd my_skill
mpx doctor --robot --ip <robot-ip>
mpx move build src/my_skill.c --validate
mpx move upload build/my_skill.wasm --ip <robot-ip>
mpx move run my_skill.wasm --ip <robot-ip>
```

The build uses a pinned Docker toolchain when Docker is running. Without Docker, the `[local]`
install extra supplies a local C compiler.

## Edit and repeat

- `src/my_skill.c` — skill behavior; `on_start()` runs when the skill starts.
- `include/mpx_host.h` — robot functions available to C skills.
- `manifest.json` — store name, description, version and other metadata.
- `GUIDE.md` — language-specific instructions included in your project.

After editing the source:

```sh
mpx move build src/my_skill.c --validate
mpx move upload build/my_skill.wasm --ip <robot-ip>
mpx move run my_skill.wasm --ip <robot-ip>
```

You can also try the compiled `.wasm` file in the browser-based
[Move Skill Tester](https://md-robotics-mp4-skill-tester.hf.space/) before using the robot.

## Learn more

- [Build and test](BUILD.md) — languages, toolchains, host functions and build options.
- [Run on the robot](ROBOT.md) — upload, run, manage skills and check host ABI compatibility.
- [Publish Move skills](PUBLISH.md) · [Move troubleshooting](TROUBLESHOOTING.md).
- [Command reference](../COMMANDS.md#move-commands) · [Complete dance example](../../examples/hello_dance/).
- [Move guide index](GUIDE.md).
