# Command reference

Use `mpx <command> --help` for the authoritative options in your installed SDK version. This page
is a quick index; the family guides explain complete workflows.

## Global commands

| Command | Purpose |
|---|---|
| `mpx doctor [--robot] [--ip <address>] [--port <port>]` | Check Python, build tools, Docker and optionally the robot. |
| `mpx signup <username>` | Create a store account. |
| `mpx login <username>` | Sign in to the store. |
| `mpx logout` | Sign out on this computer. |
| `mpx publish [dir]` | Publish the skill in `dir`, defaulting to the current directory. |
| `mpx visibility <skill> public\|hidden` | Show or hide one of your published skills. |
| `mpx search [query]` | Browse or search store skills. |
| `mpx info <skill_id>` | Show store listing details. |
| `mpx versions <skill_id>` | List published versions. |
| `mpx update-manifest [dir]` | Edit skill listing metadata. |

`search`, `info` and `versions` support `--json`. Publishing supports `--price`, `--currency`,
`--clear-icon`, `--clear-banner` and `--force`.

Global options include `--version`, `--gateway <url>` and `--worker-url <url>`. Most users do not
need to override service URLs.

## Move commands

See [Building Move skills](move/BUILD.md) and [Move robot commands](move/ROBOT.md).

| Command | Purpose |
|---|---|
| `mpx move init <name> [--lang c\|wat\|ts]` | Create a Move project. |
| `mpx move build <source>` | Compile C, WAT or TypeScript to `.wasm`. |
| `mpx move upload <file.wasm>` | Upload a skill to the robot. |
| `mpx move run <file.wasm>` | Run an uploaded skill. |
| `mpx move list [--all]` | List uploaded skills; `--all` includes other files. |
| `mpx move delete <file.wasm>` | Delete an uploaded skill. |
| `mpx move update-manifest [dir]` | Edit Move listing metadata. |

Move robot commands accept `--ip` and `--port`. Build options include `-o`, `--validate`,
`--inspect`, `--show-toolchains` and `--local`. Project creation also supports `--dir`, `--slug`,
`--title`, `--version` and `--yes`.

## RL commands

See [Exporting RL policies](rl/EXPORT.md) and [RL robot commands](rl/ROBOT.md).

| Command | Purpose |
|---|---|
| `mpx rl export <policy_dir>` | Pack a trained policy folder into `.mpxp`. |
| `mpx rl manifest <policy.mpxp>` | Generate a store manifest above the policy artifact. |
| `mpx rl upload <policy.mpxp>` | Upload and self-test a policy on the robot. |
| `mpx rl status [--json]` | Show loaded policy, built-ins and last run. |
| `mpx rl use <custom\|builtin>` | Select an uploaded or built-in policy. |
| `mpx rl run` | Run the loaded policy; Ctrl-C stops. |
| `mpx rl stop` | Stop a run. |
| `mpx rl getup [--builtin]` | Run recovery, or select the built-in get-up. |
| `mpx rl log [-o run.csv]` | Download the last run log. |
| `mpx rl update-manifest [dir]` | Edit RL listing metadata. |

Robot-facing RL commands accept `--ip` and `--port`. Run options include `--vx`, `--vy`, `--wz`,
`--seconds`, `--hold`, `--policy`, `--force`, `--dry`, `--no-log` and `--yes`.

Export options cover output path, robot model, policy name, calibration, mounting, policy format
and skill behavior. Run `mpx rl export --help` for the complete set.

## Web commands

See [Writing Web actions](web/ACTIONS.md) and [Web sessions](web/SESSIONS.md).

| Command | Purpose |
|---|---|
| `mpx web init <domain>` | Create a Web skill project. |
| `mpx web up` | Start the local Web runtime with Docker. |
| `mpx web down` | Stop the local Web runtime. |
| `mpx web seed <domain>` | Upload local project files to the local runtime. |
| `mpx web list` | List locally seeded skills. |
| `mpx web delete <domain>` | Delete a locally seeded skill. |
| `mpx web readme <skill_id> [--json]` | Show a published skill's action documentation. |
| `mpx web update-manifest [dir]` | Edit Web listing metadata. |
| `mpx web session start <skill_id> --robot <uuid>` | Start a browser session. |
| `mpx web session list` | Show worker status and active session count. |
| `mpx web session get <session_id>` | Show session status. |
| `mpx web session action <session_id> <action> [params_json]` | Dispatch an action. |
| `mpx web session end <session_id>` | Close a session. |

Web project creation also supports `--dir`, `--slug`, `--title`, `--version` and `--yes`.

## Store examples

```sh
mpx search walker
mpx info mangdang~walker
mpx versions mangdang~walker
mpx visibility my-user~my-skill public
mpx visibility my-user~my-skill hidden
```

Replace example IDs with your own username and skill slug.
