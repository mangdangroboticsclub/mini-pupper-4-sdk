# Skill metadata and manifests

Every skill project has a `manifest.json` at its project root. It contains the store listing
metadata read by `mpx publish`, together with configuration owned by the skill's family.

Create and update projects through their family workflows rather than copying manifests between
skill types:

| Family | Create the project or manifest | Family publishing steps |
|---|---|---|
| Move | [Create a project](move/BUILD.md#create-a-project) | [Publish Move skills](move/PUBLISH.md) |
| RL | [Export a policy](rl/EXPORT.md#export-a-policy) | [Publish RL policies](rl/PUBLISH.md) |
| Web | [Web skill structure](web/ACTIONS.md#skill-structure) | [Publish Web skills](web/PUBLISH.md) |

## Common metadata

These fields describe the store listing across families:

| Field | Purpose |
|---|---|
| `slug` | Short identifier. With your username, it forms the store ID `<username>~<slug>`. |
| `title` | Display name shown in the store and app. |
| `version` | Release version in semantic-version format `X.Y.Z`. |
| `readme` | One-paragraph summary of what the skill does. |
| `tags` | Up to 16 store subcategories, each at most 40 characters. |
| `icon_url` | Optional externally hosted icon; local artwork is usually simpler. |
| `banner_url` | Optional externally hosted promotional banner. |

`skill_type` identifies the family and is set by its project tools. Other family-specific keys
describe artifacts, robot compatibility or runtime behavior; edit those through the family
workflow. The shared metadata editor preserves fields it does not manage.

Move projects additionally use `robots` (subset of `["4", "4P", "4Q"]`) and `timeout_ms`
(milliseconds, `0` = unlimited, default `60000`), which you can edit by hand. Their `abi` (SDK
host ABI version) and `features` (auto-detected host capabilities) are maintained automatically
by `mpx move build` and `mpx publish` — see [Build and test](move/BUILD.md#manifest-fields).

## Edit metadata

Run the shared command from any skill project:

```sh
mpx update-manifest .
```

It prompts for common fields and uses each current value as the default. Press Enter to keep a
value. The family aliases `mpx move update-manifest`, `mpx rl update-manifest` and
`mpx web update-manifest` provide the same editor.

For scripts or targeted edits, pass flags instead of answering prompts:

```sh
mpx update-manifest . --title "My Dance" --version 1.1.0
mpx update-manifest . --readme "A short dance for Mini Pupper 4."
mpx update-manifest . --tags "dance,entertainment"
mpx update-manifest . --version 1.2.0 --dry-run
```

`--dry-run` prints the resulting manifest without writing it. In a noninteractive shell, running
the command without flags prints current values instead of prompting.

You can also edit JSON directly, but the CLI validates semantic versions, tags and external
artwork URLs for you. An empty tag list or `--tags ""` clears existing tags.

## Identity and versions

The store identity is `<username>~<slug>`. Treat the slug as immutable after publishing; changing
it selects a different listing. A slug already published as one skill type cannot silently be
reused for another type.

Use a new semantic version for each release:

```json
{
  "slug": "my-skill",
  "title": "My Skill",
  "version": "1.1.0",
  "readme": "An improved version of my skill.",
  "tags": ["example"]
}
```

If the version already exists, publish offers a version bump and writes the accepted version back
to `manifest.json`. Publishing a new version does not change listing visibility.

## Storefront artwork

For managed artwork uploads, place optional images beside the manifest using these paths:

```text
my-skill/
├── manifest.json
└── media/
    ├── icon.png
    └── banner.jpg
```

| Artwork | Source limit | Recommended dimensions |
|---|---|---|
| Icon | 2 MiB | 512 × 512, square |
| Banner | 5 MiB | 1600 × 900, 16:9 |

The SDK accepts formats supported by Pillow and converts artwork to static WebP. Animated images
use their first frame. Images are not resized or cropped; the SDK warns about unsuitable
dimensions and asks before continuing.

Local artwork replaces the corresponding external URL. If a local file is absent, existing
artwork is preserved. Remove artwork explicitly:

```sh
mpx publish . --clear-icon
mpx publish . --clear-banner
```

Managed local uploads require store support. As an alternative, `icon_url` and `banner_url` may
reference publicly accessible HTTPS WebP images. External icons must be exactly **512 × 512**,
external banners exactly **1600 × 900**, and each URL path must end in `.webp`. External images
are not copied or cached by MPX. Set either URL blank to restore default artwork.

Generated media URLs and temporary WebP data are not written to `manifest.json`.

## Publish and manage the listing

Sign in, then publish the directory containing the manifest:

```sh
mpx signup <username>
mpx login <username>
mpx publish .
```

The login token is stored in `~/.mpx-token`. Artifact selection and validation are handled by the
family-specific publishing workflow linked above.

Publishing uploads a release to the skill store; it does not deploy directly to a robot. Install
published Move and RL releases through the MPX app. For Web skills, assign the published skill to
a robot in the app before starting a cloud session. During development, deploy directly with
`mpx move upload` or `mpx rl upload`.

### Pricing

Prices use major currency units. New listings are free unless a price is supplied:

```sh
mpx publish . --price 4.99 --currency USD
mpx publish . --price 100 --currency JPY
```

The CLI checks currency support and decimal places before upload. `--currency` requires
`--price`. Omitting `--price` preserves an existing listing's price.

### Visibility and store information

New listings start **hidden**. Publishing a new version preserves the current visibility. Make a
listing public or hide it again with:

```sh
mpx visibility <username>~<slug> public
mpx visibility <username>~<slug> hidden
```

Inspect store listings and release history with:

```sh
mpx search <query>
mpx info <username>~<slug>
mpx versions <username>~<slug>
```

You can also manage listings in the [developer portal](https://pay.mangdang.org/).
