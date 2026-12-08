# Publish Web skills

[Web quickstart](README.md) · [Write actions](ACTIONS.md) · [Sessions](SESSIONS.md)

```sh
mpx login <username>
mpx publish shop.example.com
```

Publishing detects the Web manifest and uploads `skill.js`. Use `mpx update-manifest` or
`mpx web update-manifest` to edit listing metadata. See [Skill metadata and manifests](../PUBLISHING.md)
for artwork, pricing and visibility.

After publishing, assign the skill to the robot in the app before starting a
[Web session](SESSIONS.md#sessions-and-actions).
