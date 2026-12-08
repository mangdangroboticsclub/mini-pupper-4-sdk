# Web troubleshooting

[Web quickstart](README.md) · [Write actions](ACTIONS.md) · [Sessions](SESSIONS.md)

| Symptom | What to do |
|---|---|
| `mpx web up` fails | Install and start Docker, then retry. Run `mpx doctor` to inspect Docker. |
| Local changes have no effect | Run `mpx web seed <domain>` again after editing. |
| Action times out | Simplify the action, use appropriate selector waits, and stay below 30 seconds. |
| Selector cannot be found | Check the CSS selector and wait for the relevant element after navigation. |
| Session start says skill not found | Publish first and verify the full `<username>~<slug>` ID. |
| Session start says skill not assigned | Assign that skill to the robot in the app. |
| Invalid action parameters | Pass a JSON object, for example `'{"query":"puppy"}'`. |
| Sandbox rejects the script | Remove process, filesystem, dynamic evaluation or other blocked access; use `$awa`. |

See [installation troubleshooting](../INSTALL.md#troubleshooting) for SDK setup issues.
