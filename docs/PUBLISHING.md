# Publishing to the skill store

Move, RL and Web skills are published to the MangDang skill store, where robot owners install
them from the app. The gateway must have RL support enabled; see
[RL publishing: server integration](RL_PUBLISHING_BACKEND.md) for its server contract.

## Contents

1. [Account](#account)
2. [Project metadata](#project-metadata)
3. [Generate an RL manifest](#generate-an-rl-manifest)
4. [Publish](#publish)
5. [Prices](#prices)
6. [Visibility](#visibility)

## Account

```bash
mpx signup <username>
mpx login <username>
mpx logout
```

The login token is stored in `~/.mpx-token`.

## Project metadata

Every Move and Web scaffold has a `manifest.json` that `mpx publish` reads. For RL, generate
one from an exported policy with `mpx rl manifest <policy.mpxp>`.

| Fields | Family |
|---|---|
| `slug`, `title`, `version`, `readme`, `skill_type`, `source_language`, `tags`, `icon_url`, `banner_url` | all |
| `artifact`, `robot`, `policy_name`, `policy_kind`, `policy_format_version`, `artifact_sha256`, `artifact_size_bytes` | RL only |
| `domain`, `actions`, `capabilities`, `urls`, `timeout`, `memoryLimitMB` | Web only |

For RL, `skill_type` is `RL`, `source_language` is `mpxp`, and `artifact` is a path relative to
the manifest directory. Publish derives the policy and digest fields from the binary again, so
replacing the `.mpxp` cannot leave stale compatibility metadata in the upload.

- **`tags`:** up to 16 short strings, used as store subcategories.
- **`icon_url`:** an optional externally hosted HTTPS WebP image, exactly **512 × 512**. The Mini
  Pupper eyes are shown when it is empty, invalid, incorrectly sized, or does not load.
- **`banner_url`:** an optional externally hosted HTTPS WebP image, exactly **1600 × 900**, used as
  the featured card's background. The standard card artwork is shown when it is empty, invalid,
  incorrectly sized, or unavailable.

The URL path must end in `.webp` (case-insensitive); query strings and fragments are allowed. The
SDK validates the URL and the PWA checks decoded dimensions. Verifying that the served bytes are
actually WebP requires the backend validation described in `EXTERNAL_ARTWORK_BACKEND_REQUIREMENTS.md`.

MPX displays these images directly from their hosts and does not copy or cache them. The hosting
service must allow public HTTPS access and hotlinking; availability and image content remain the
publisher's responsibility.

```json
{
  "tags": ["dance", "gaits"],
  "icon_url": "https://cdn.example.com/skills/dance.webp",
  "banner_url": "https://cdn.example.com/skills/dance-banner.webp"
}
```

Edit the metadata with the CLI rather than by hand:

```bash
mpx update-manifest .        # or: mpx move|rl|web update-manifest .
```

It prompts for each field, with the current value as the default. For scripts, pass
`--slug/--title/--version/--readme/--domain/--tags/--icon-url/--banner-url`, plus `--dry-run` to preview.
The project's `GUIDE.md` documents its family's fields and ends with a checklist for behaviour
changes. Keep its prose in sync by hand.

## Generate an RL manifest

Export and test the policy first, then run this from the directory that will contain
`manifest.json` (normally the project root):

```bash
mpx rl export runs/exports/my_walker -o build/my_walker.mpxp
mpx rl upload build/my_walker.mpxp --ip <robot IP>
mpx rl manifest build/my_walker.mpxp \
  --slug my-walker --title "My Walker" --version 1.0.0 \
  --readme "A compact omni-directional walker for Mini Pupper 4 SKU2."
mpx publish .
```

The policy must be inside the manifest's directory. Existing manifests are not overwritten
unless `--force` is passed. Run `mpx rl manifest --help` for all metadata options.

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
`tags`, `icon_url`, or `banner_url` keeps the existing metadata: use an empty tag array or an empty
image URL to clear them.

## Visibility

New skills start **hidden**, also after publishing. Make one visible when it is ready, or hide
it again:

```bash
mpx visibility <skill_id> public
mpx visibility <skill_id> hidden
```

Publishing a new version does not change the visibility. Manage listings in the
[developer portal](https://pay.mangdang.org/).
