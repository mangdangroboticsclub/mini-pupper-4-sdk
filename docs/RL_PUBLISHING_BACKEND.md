# RL publishing: server integration

Companion to the RL support in `mpx rl manifest` and `mpx publish`. This document describes the
gateway, storage, catalog API and app changes needed to distribute `.mpxp` policies. RL uses the
existing publish endpoint and listing/version model; it does not need a parallel upload API.

## 1. Client contract

An RL project has a `manifest.json` like this:

```json
{
  "slug": "my-walker",
  "title": "My Walker",
  "skill_type": "RL",
  "source_language": "mpxp",
  "version": "1.0.0",
  "readme": "An omni-directional walker for Mini Pupper 4 SKU2.",
  "tags": ["gaits"],
  "icon_url": "",
  "banner_url": "",
  "artifact": "build/my_walker.mpxp",
  "robot": "sku2",
  "policy_name": "my_walker",
  "policy_kind": "walk",
  "policy_format_version": 2,
  "artifact_sha256": "<64 lowercase hex characters>",
  "artifact_size_bytes": 393216
}
```

`mpx publish <dir>` sends the existing JSON request to `POST /v1/publish`:

```json
{
  "skill_id": "developer~my-walker",
  "title": "My Walker",
  "skill_type": "RL",
  "source_language": "mpxp",
  "version": "1.0.0",
  "artifact": "<base64-encoded MPXP bytes>",
  "manifest": { "skill_type": "RL", "robot": "sku2", "...": "..." }
}
```

Pricing, currency, authorization, hidden-by-default visibility, slug ownership and semver
conflict behavior are unchanged. The CLI refreshes all `policy_*`, `robot`, `artifact_sha256`
and `artifact_size_bytes` fields from the file before every request. The server must nevertheless
treat them as untrusted and derive them itself.

`source_language` is a legacy shared field. For RL its value is the artifact format, `mpxp`; it
does not identify the language used to train the policy.

## 2. Gateway changes

### Type routing

Add `RL` anywhere publish currently accepts only `WASM`, `AWA` or `CAPABILITY`:

- request validation and the `skill_type` allowlist;
- immutable slug/type ownership checks;
- database enums or constraints;
- artifact decoding and storage dispatch;
- publish responses, listing filters and developer-portal type labels.

Route `RL` to `.mpxp` validation. Do not run the WASM validator, JavaScript parser or AWA sandbox
setup. No server-side Python, numpy or policy execution is needed.

Keep the existing transaction semantics: object upload and the new immutable version row should
succeed together, or a failed request should leave no visible version. A retry of the same skill
ID and version remains a `409`, with `current_version` in the response so the CLI can offer a bump.

### Request limits

The firmware currently accepts policies up to **2 MiB**. Base64 adds about 33%, and the JSON
manifest and fields add overhead. Configure the reverse proxy and application JSON body limit to
at least **4 MiB** (8 MiB gives operational headroom). Reject a decoded RL artifact over
`2 * 1024 * 1024` bytes with `413` or the API's normal validation error. Enforce the decoded size,
not just the encoded request size.

### Validation

Return `400` or `422` with a useful `error` string for invalid input. Perform all normal auth,
ownership, metadata and semver checks as well as these RL checks:

1. `skill_type` and `manifest.skill_type` are both `RL`; `source_language` is `mpxp`.
2. Base64 decoding is strict and produces at least the 640-byte MPXP header and at most 2 MiB.
3. The first four bytes are `MPXP`.
4. The little-endian `uint32` at offset 4 (format version) is `1` or `2`. Format 2 is what `mpx rl export`
   makes by default (the firmware's skill contract): format 1 plus a 340-byte skill block at the very end of
   the file, which starts with the ASCII magic `SKL1`. Reject a format 2 file whose last 340 bytes do not
   start with `SKL1`, and any other version.
5. The little-endian `uint32` at offset 8 equals the exact decoded byte length.
6. The little-endian `uint32` at offset 12 equals `CRC32(decoded_bytes[16:])`, using the standard
   IEEE CRC-32 value represented by Python's `zlib.crc32`.
7. The policy name is non-empty UTF-8 in the null-padded 48-byte field at offset 16. The robot is
   ASCII `sku1` or `sku2` in the null-padded 16-byte field at offset 64.
8. Parse flags at offset 124 for catalog metadata: flag `2` means `getup`; otherwise flag `8`
   means `climb`; otherwise, in a format 2 file whose skill block's `mode` (little-endian `uint32` at
   offset 140 of the block) is `1`, the kind is `oneshot` (a motion played once: a hop, a jump);
   otherwise the kind is `walk`. Allowed kinds: `walk`, `getup`, `climb`, `oneshot`. The block also holds
   the skill's title (32 bytes, offset 12) and summary (96 bytes, offset 44), null-padded UTF-8, which the
   catalog may show; `mpx rl manifest` uses them as the default listing title and readme.
9. Derive SHA-256 and byte length from the decoded bytes. If the client supplied digest, size,
   robot, policy name, kind or format version values, require them to match the derived values.
10. `manifest.artifact` is a relative POSIX-style path with no absolute prefix, `..` component or
    NUL. It is a client-side portability hint, not a storage path; never concatenate it directly
    into a filesystem path.

Container integrity is not proof that the network is safe or compatible with every firmware.
For stronger validation, share the firmware's MPXP parser as a small native service/library and
check layer dimensions, layer count, observation history, timing, fixture sizes and trailing-block
bounds. Reject malformed offsets or arithmetic overflow before allocating based on header values.
The firmware installs every kind through `POST /v1/policy/upload`: a walk, a climb or a one-shot becomes
the robot's `custom` skill (it replaces the previous one); a get-up (`getup`) becomes the robot's get-up
(it replaces the built-in one until the owner switches back). The app should say which before installing.

### Errors and compatibility

An old gateway should reject `RL` cleanly rather than storing it as AWA. During rollout, deploy the
gateway before enabling RL listings in the app. Keep support for existing WASM/AWA requests
unchanged. The SDK needs no numpy for manifest generation or publishing, so no server dependency
on training libraries should be introduced.

## 3. Artifact storage and database

Store the decoded bytes, not the base64 string, in the existing private artifact bucket. A suitable
key is:

```text
<username>/<slug>/<version>/policy.mpxp
```

Use the existing immutable-version/object-retention policy. Recommended object metadata and
download response headers:

```text
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="<safe-policy-name>.mpxp"
X-Content-Type-Options: nosniff
```

Sanitize the download filename independently of the MPXP policy name. Keep bucket objects private
and use the same authenticated download or short-lived signed-URL mechanism as other artifacts.
Never place policies in the public media CDN bucket used for icons/screenshots.

Persist these derived values on each version (or equivalent normalized policy metadata):

| Value | Purpose |
|---|---|
| `robot` (`sku1` / `sku2`) | filter compatible listings and block accidental installation |
| `policy_name` | display and firmware selection metadata |
| `policy_kind` | current/future runtime capability filtering |
| `policy_format_version` | reject unsupported containers before download |
| `artifact_sha256` | integrity check after download and before robot upload |
| `artifact_size_bytes` | download progress and firmware size precheck |
| artifact object key | versioned private storage lookup |

The SHA-256 must also be covered by the normal version/listing authorization model: clients cannot
use a digest to detect substitution if an attacker can alter both artifact and digest.

## 4. Catalog and download APIs

Extend `GET /v1/skills`, `GET /v1/skills/:id`, version and manifest responses with the RL metadata
above. Continue returning normal title, readme, tags, icon, pricing and visibility fields. Do not
include base64 artifact data in catalog responses.

Support `skill_type=RL` and, preferably, `robot=sku1|sku2` filters so the app can query only
relevant listings. Preserve the same skill ID form, `username~slug`, and semver ordering.

Provide an artifact download through the existing artifact mechanism or an equivalent route such
as `GET /v1/skills/:id/versions/:version/artifact`. Authorization and visibility rules must match
other skill downloads. The response or its enclosing metadata must include `sha256`, `size_bytes`,
`robot`, `policy_kind` and `policy_format_version`. A signed URL is sufficient for bytes; catalog
metadata can carry the remaining values.

## 5. App and firmware install flow

1. Show RL as its own skill family, with robot model and policy kind in the details.
2. Default to policies matching the connected robot (`this_robot` from `GET /v1/policy`). Do not
   silently install an SKU1 policy on SKU2 or vice versa. Any advanced override must require an
   explicit warning; server compatibility metadata must not be bypassed accidentally.
3. Download the selected immutable version and verify byte length and SHA-256 before upload.
4. Upload the original bytes to the firmware's existing `POST /v1/policy/upload`. The firmware
   self-tests the network and remains the final authority on whether it can run.
5. Surface firmware refusals unchanged where possible (wrong kind, unsupported timing/network,
   failed self-test or insufficient memory). A marketplace validation pass does not guarantee a
   robot self-test pass.
6. After upload, the policy is the firmware's `custom` slot (a `getup`: the robot's get-up). Starting it
   uses the existing policy action/run APIs and all existing safety controls. A new install replaces that
   slot. The firmware refuses an upload that does not fit its storage with `507` and the free space.

The app must retain the normal first-run safety guidance: lift the robot on a stand, keep it still
for gyro bias measurement, use clear space, and keep stop available. Publishing is distribution,
not a safety certification.

## 6. Server acceptance tests

At minimum, add gateway/integration tests for:

- authenticated publish of a valid SKU1 and SKU2 walk, including hidden default visibility;
- unauthenticated, non-owner and slug/type-conflict requests;
- duplicate `(skill_id, version)` returning `409` with `current_version`;
- invalid base64, short header, non-MPXP bytes, unsupported format version, wrong declared length,
  bad CRC32, oversized decoded data, unknown robot and empty policy name;
- client metadata that disagrees with derived robot, kind, digest or byte length;
- path-like `artifact` values (`../`, absolute paths and NUL) without filesystem access;
- catalog/version responses exposing derived metadata without artifact base64;
- private storage, authorized download, correct content type and unchanged bytes;
- SHA-256 mismatch detected by the download/install client;
- WASM, AWA and CAPABILITY publish/download regression tests;
- proxy and application requests near 2 MiB decoded size succeeding within the configured limit.

## 7. Rollout checklist

1. Migrate type constraints/enums and add version metadata columns.
2. Raise proxy and application body limits before enabling RL publishes.
3. Deploy RL validation and private `.mpxp` storage.
4. Expose catalog metadata and artifact downloads.
5. Test the complete flow with a hidden listing and both robot models.
6. Release the RL-aware app, then make reviewed listings public.
7. Monitor validation failures, request-size rejections, download integrity failures and firmware
   self-test refusals separately; they indicate different rollout problems.
