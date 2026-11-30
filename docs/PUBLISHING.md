# Publishing to the skill store

Move and Web skills are published to the MangDang skill store, where robot owners install them
from the app. RL skills are not published yet: share the `.mpxp` file, or the policy folder.

## Contents

1. [Account](#account)
2. [Project metadata](#project-metadata)
3. [Publish](#publish)
4. [Prices](#prices)
5. [Visibility](#visibility)

## Account

```bash
mpx signup <username>
mpx login <username>
mpx logout
```

The login token is stored in `~/.mpx-token`.

## Project metadata

Every project made with `mpx move init` or `mpx web init` has a `manifest.json` that
`mpx publish` reads:

| Fields | Family |
|---|---|
| `slug`, `title`, `version`, `readme`, `skill_type`, `source_language`, `tags`, `icon_url` | both |
| `domain`, `actions`, `capabilities`, `urls`, `timeout`, `memoryLimitMB` | Web only |

- **`tags`:** up to 16 short strings, used as store subcategories.
- **`icon_url`:** an optional HTTPS image. The Mini Pupper eyes are shown when it is empty or
  the image does not load.

```json
{
  "tags": ["dance", "gaits"],
  "icon_url": "https://cdn.example.com/skills/dance.png"
}
```

Edit the metadata with the CLI rather than by hand:

```bash
mpx update-manifest .        # or: mpx move update-manifest . / mpx web update-manifest .
```

It prompts for each field, with the current value as the default. For scripts, pass
`--slug/--title/--version/--readme/--domain/--tags/--icon-url`, plus `--dry-run` to preview.
The project's `GUIDE.md` documents its family's fields and ends with a checklist for behaviour
changes. Keep its prose in sync by hand.

## Publish

```bash
mpx publish .                       # a new version of the skill in this folder
mpx search dance                    # browse the store
mpx info <skill_id>
mpx versions <skill_id>
```

## Prices

Prices use normal major-unit amounts. The CLI checks that the payment provider supports the
currency, and checks its decimal places, before it uploads anything.

```bash
mpx publish . --price 4.99 --currency USD
mpx publish . --price 100 --currency JPY    # JPY takes no decimals
```

Leaving out `--price` keeps an existing listing's price, and a new listing is free. Leaving out
`tags` or `icon_url` keeps the existing metadata: use an empty tag array or an empty icon URL to
clear them.

## Visibility

New skills start **hidden**, also after publishing. Make one visible when it is ready, or hide
it again:

```bash
mpx visibility <skill_id> public
mpx visibility <skill_id> hidden
```

Publishing a new version does not change the visibility. Manage listings in the
[developer portal](https://skills.mangdang.org/).
