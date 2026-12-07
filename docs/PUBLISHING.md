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

### Storefront artwork

Put optional artwork beside the manifest using these conventional paths:

```text
my-skill/
├── manifest.json
└── media/
    ├── icon.png          # any supported format and extension
    └── banner.jpg
```

`mpx publish` accepts any image Pillow can decode and converts it to static WebP before sending it
to the gateway. The source may be at most **2 MiB** for an icon or **5 MiB** for a banner. Animated
images use their first frame. Images keep their dimensions: the SDK never silently resizes or crops
them, but warns when an icon is below **512 × 512**, a banner is below **1600 × 900**, an icon is not
square, or a banner is not 16:9. After warnings, publish asks `Proceed? (Y/n)`. Press Enter or `y`
to continue, or `n` to cancel and replace the images. Noninteractive input EOF aborts safely.

Local artwork replaces the corresponding external URL. If a file is absent, existing artwork is
preserved. Remove artwork explicitly with:

```bash
mpx publish . --clear-icon
mpx publish . --clear-banner
```

The gateway returns content-addressed `https://media.mangdang.org/...` URLs after a successful
publish. The gateway hashes validated WebP bytes; unchanged images reuse the existing object rather
than creating a duplicate. Temporary WebP data and generated URLs are not written to `manifest.json`.

> Managed local uploads require gateway support from `002-media-cdn-implementation.md`. Until that
> is deployed, existing external HTTPS artwork remains available.

For compatibility, `icon_url` and `banner_url` may instead contain externally hosted HTTPS WebP
images. External icons must be exactly **512 × 512** and external banners exactly **1600 × 900**.
The URL path must end in `.webp` (case-insensitive); query strings and fragments are allowed. Blank
values restore the default artwork. External images are not copied or cached by MPX, so their host
must allow public HTTPS access and hotlinking.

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
`tags`, local media, `icon_url`, or `banner_url` keeps the existing metadata. Use an empty tag array,
`--clear-icon` / `--clear-banner`, or an empty external image URL to clear the corresponding value.

## Visibility

New skills start **hidden**, also after publishing. Make one visible when it is ready, or hide
it again:

```bash
mpx visibility <skill_id> public
mpx visibility <skill_id> hidden
```

Publishing a new version does not change the visibility. Manage listings in the
[developer portal](https://pay.mangdang.org/).
