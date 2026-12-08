# `$awa` browser API

[Web quickstart](README.md) · [Write actions](ACTIONS.md) · [Sessions](SESSIONS.md)

Use `$awa` instead of direct network or browser access:

| Method | Purpose |
|---|---|
| `$awa.navigate(url)` | Navigate the current page. |
| `$awa.waitForNavigation()` | Wait for navigation to finish. |
| `$awa.click(selector)` | Click an element. |
| `$awa.type(selector, text)` | Enter text into an element. |
| `$awa.select(selector, value)` | Select an option. |
| `$awa.extractText(selector)` | Return element text. |
| `$awa.extractAttribute(selector, attr)` | Return an element attribute. |
| `$awa.extractHtml(selector)` | Return element HTML. |
| `$awa.waitForSelector(selector, timeoutMs)` | Wait for an element. |
| `$awa.sleep(ms)` | Wait for a duration. |
| `$awa.screenshot()` | Return a base64-encoded screenshot. |

The same browser page persists across actions in a session. One action can navigate or submit a
form, and the next can read the resulting page.

## Limits and sandbox

- **128 MB** memory per session.
- **30 seconds** per action.
- **15 minutes** idle session timeout.
- **10 MB** maximum skill script size.

Skills run in a sandbox without direct filesystem access. Browser interaction goes through the
controlled Playwright page and `$awa` API. `module.exports` is required; dynamic code evaluation,
process access and other escape mechanisms are blocked.

See [Writing actions](ACTIONS.md) for handler examples or [Troubleshooting](TROUBLESHOOTING.md)
for selector, timeout and sandbox errors.
