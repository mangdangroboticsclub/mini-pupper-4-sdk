# Develop and test Web sessions

[Web quickstart](README.md) · [Write actions](ACTIONS.md) · [`$awa` browser API](API.md)

## Local development

Docker is required for the local Web runtime.

```sh
mpx web up
mpx web seed shop.example.com
mpx web list
```

Run `mpx web seed shop.example.com` again after every change to `skill.js` or its local manifest.
Use `mpx web delete shop.example.com` to remove local seeded data and `mpx web down` to stop the
runtime.

The generated `GUIDE.md` contains additional AWA examples. The SDK handles local runtime storage;
no manual cloud storage setup is needed.

## Sessions and actions

A skill must exist in the store and be assigned to the selected robot before a session can start.
Publish and assign it in the app, then run:

```sh
mpx web session start <username>~<slug> --robot <robot-uuid>
mpx web session list
mpx web session get <session-id>
mpx web session action <session-id> getPage '{"targetUrl":"https://example.com"}'
mpx web session end <session-id>
```

The start command prints JSON containing the session ID. The optional final argument to `action`
must be a JSON object string. Successful actions print their returned data.

Inspect a published skill's README and action documentation with:

```sh
mpx web readme <username>~<slug>
mpx web readme <username>~<slug> --json
```

See [Publishing](PUBLISH.md) for store upload steps or [Troubleshooting](TROUBLESHOOTING.md) for
session and action errors.
