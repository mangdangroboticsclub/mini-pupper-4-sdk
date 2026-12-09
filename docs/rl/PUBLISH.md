# Publish RL policies

[RL quickstart](README.md) · [Export policies](EXPORT.md) · [Robot operation](ROBOT.md)

[Export the policy](EXPORT.md) and [test it on the robot](ROBOT.md) first. Then run this from the
directory that will contain `manifest.json`, normally the project root:

```sh
mpx rl manifest build/my_walker.mpxp --slug my-walker
mpx publish .
mpx visibility <username>~my-walker public
```

The policy must be inside the manifest's directory. The manifest records its relative artifact
path, robot model, policy name, kind and format. Existing manifests are not overwritten unless
`mpx rl manifest` receives `--force`.

During publish, the SDK derives policy compatibility and digest metadata from the binary again,
so replacing the `.mpxp` cannot leave stale compatibility fields in the upload. Publishing creates
a store release rather than deploying to the robot; install published releases through the MPX app.
See [Skill metadata and manifests](../PUBLISHING.md) for common metadata, artwork, pricing and
visibility.
