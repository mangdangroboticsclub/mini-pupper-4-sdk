# Write Web skill actions

[Web quickstart](README.md) · [`$awa` browser API](API.md) · [Sessions](SESSIONS.md)

## Skill structure

A Web skill includes an executable and a store manifest:

- `skill.js` — the executable uploaded during publish; it exports runtime action metadata and handlers;
- `manifest.json` — the source of truth for store metadata and Web skill configuration.

`skill.js` must export `manifest` and `handlers`:

```javascript
module.exports = {
  manifest: {
    domain: "example.com",
    version: "1.0.0",
    readme: "Read pages on example.com.",
    capabilities: ["getPage"],
    actions: {
      getPage: {
        description: "Open a page and return its title.",
        params: {
          targetUrl: {
            type: "string",
            required: true,
            description: "Full URL to open."
          }
        },
        returns: {
          url: "The requested URL",
          pageTitle: "The page title"
        }
      }
    }
  },

  handlers: {
    async getPage({ targetUrl, page }) {
      await $awa.navigate(targetUrl);
      await $awa.waitForSelector("body", 10000);
      return {
        url: targetUrl,
        pageTitle: await $awa.extractText("title")
      };
    }
  }
};
```

The generated project contains placeholder `getPage`, `searchContent`, `extractData` and `fillForm`
actions. Rename or replace them with actions your site needs. Keep action names, capabilities,
parameters and return definitions consistent between both manifests and the handlers. The SDK does
not synchronize them for you.

## Web manifest fields

In addition to the [common metadata](../PUBLISHING.md#common-metadata), Web projects use:

| Field | Purpose |
|---|---|
| `domain` | Site this skill drives. Edit with `mpx web update-manifest . --domain <domain>`. |
| `actions` | Per-action parameters, return values and examples used by the agent. |
| `capabilities` | Action names advertised to the agent. |
| `urls` | Known URL templates for documentation and reference. |
| `timeout`, `memoryLimitMB` | Runtime limits enforced by the sandbox. |

Update both manifests when actions or reachable pages change.

## Handlers

Each handler receives one object containing its action parameters and an injected Playwright
`page`. Do not pass `page` yourself.

```javascript
async searchContent({ query, page }) {
  const url = `https://example.com/search?q=${encodeURIComponent(query)}`;
  await $awa.navigate(url);
  await $awa.waitForSelector(".results", 10000);
  return { query, html: await $awa.extractHtml(".results") };
}
```

Return any JSON-serializable data useful to the caller. Throw an error when the action cannot
complete:

```javascript
if (!query) {
  throw new Error("query is required");
}
```

Document each parameter and return field in `manifest.actions`. These descriptions tell the agent
how to call the action and interpret its result.

Next: see the [`$awa` browser API](API.md) or [test actions in a session](SESSIONS.md).
