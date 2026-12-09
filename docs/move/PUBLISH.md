# Publish Move skills

[Move quickstart](README.md) · [Build and test](BUILD.md) · [Robot operation](ROBOT.md)

After testing, review `manifest.json`, add artwork if desired, and publish from the project:

```sh
mpx login <username>
mpx publish .
```

Publishing detects `skill_type: WASM`, infers `source_language`, and uses the compiled artifact
from `build/*.wasm` or `src/*.wasm`. It uploads a store release rather than deploying to the robot;
install published releases through the MPX app.

Use `mpx update-manifest` or `mpx move update-manifest` to edit listing metadata interactively.
See [Skill metadata and manifests](../PUBLISHING.md) for versions, artwork, pricing and visibility.
