# Web skills

Web skills, also called Agentic Web Actions (AWA), automate websites with JavaScript. A skill
contains action handlers and a persistent browser page that keeps its state between actions.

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

Publish the skill and assign it to your robot in the app first. Then create a browser session:

```sh
mpx login <username>
mpx publish shop.example.com
mpx web session start <username>~<slug> --robot <robot-uuid>
mpx web session action <session-id> getPage '{"targetUrl":"https://example.com"}'
mpx web session end <session-id>
```

The start command prints the session ID. Actions in one session share the same browser context.

## Learn more

- [Write actions](ACTIONS.md) — project structure, handlers and action documentation.
- [`$awa` browser API](API.md) — browser methods, runtime limits and sandbox rules.
- [Develop and test sessions](SESSIONS.md) — local runtime, sessions and action calls.
- [Publish Web skills](PUBLISH.md) · [Web troubleshooting](TROUBLESHOOTING.md).
- [Command reference](../COMMANDS.md#web-commands).
