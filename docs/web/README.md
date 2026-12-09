# Web skills

Web skills, also called Agentic Web Actions (AWA), automate websites with JavaScript. Each
session gives the action handlers a persistent browser page, so state carries over between actions.
The browser runs in an AWA worker, not on the robot.

```mermaid
flowchart LR
    Caller["mpx CLI or agent"] -->|"start session / call action"| Worker
    Worker["AWA worker<br/>local Docker or cloud"]
    Worker -->|"invoke action"| Handler["skill.js handler"]
    Handler -->|"$awa browser API"| Browser["Persistent browser<br/>context and page"]
    Browser -->|"page data"| Handler
    Browser --> Site["Website"]
    Handler -->|"JSON result"| Worker
    Worker -->|"action response"| Caller
```

An AWA worker can run locally in Docker or in the cloud. Every session requires a published skill
assigned to a robot; the assignment authorizes the session.

## Create a skill

```sh
mpx web init shop.example.com
```

This creates `shop.example.com/` with:

- `skill.js` — browser action handlers and their documentation;
- `manifest.json` — store listing metadata;
- `GUIDE.md` — detailed AWA development reference.

Edit the example handlers in `skill.js`. Keep each entry in `manifest.actions` synchronized with
the matching function in `handlers`.

## Run locally

Docker must be installed and running.

```sh
mpx web up
mpx web seed shop.example.com
mpx web list
```

`mpx web up` starts the local runtime. `mpx web seed` uploads the skill to its local storage.
Run `seed` again after editing `skill.js` or `manifest.json`. Stop the runtime with `mpx web down`.

## Run actions in a session

Publish the skill and assign it to your robot in the app. Then create a browser session:

```sh
mpx login <username>
mpx publish shop.example.com

# Omit this line to use the local worker at http://localhost:9808.
export AWA_WORKER_URL=<cloud-worker-url>

mpx web session start <username>~<slug> --robot <robot-uuid>
mpx web session action <session-id> getPage '{"targetUrl":"https://example.com"}'
mpx web session end <session-id>
```

Instead of setting `AWA_WORKER_URL`, pass `--worker-url <cloud-worker-url>` before `web` in each
session command. The start command prints the session ID. Actions in one session share the same
browser context.

## Learn more

- [Write actions](ACTIONS.md) — project structure, handlers and action documentation.
- [`$awa` browser API](API.md) — browser methods, runtime limits and sandbox rules.
- [Develop and test sessions](SESSIONS.md) — local runtime, sessions and action calls.
- [Publish Web skills](PUBLISH.md) · [Web troubleshooting](TROUBLESHOOTING.md).
- [Command reference](../COMMANDS.md#web-commands).
