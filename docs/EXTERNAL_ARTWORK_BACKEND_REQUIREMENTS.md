# Backend requirements for strict external artwork

**Status:** specification only; backend changes intentionally not implemented.

## Required media contract

| Artwork | Source dimensions | Format | URL |
|---|---:|---|---|
| `icon_url` | Exactly 512 × 512 pixels | WebP | Absolute HTTPS URL whose path ends in `.webp` |
| `banner_url` | Exactly 1600 × 900 pixels | WebP | Absolute HTTPS URL whose path ends in `.webp` |

Existing limits and behavior remain: URLs may not contain credentials, maximum URL length is 2048
characters, omitted manifest fields preserve stored values, and explicit blank/null clears them.
Query strings and fragments are allowed when the URL path ends in `.webp`.

## Already implemented outside the backend

- `mpx-sdk/src/mpx_tool/storefront.py` rejects non-WebP URL paths. It does not fetch remote content.
- `md-mpx-dog/pwa-claw/src/lib/marketplaceMedia.js` accepts only safe HTTPS WebP URLs and checks
  decoded `naturalWidth`/`naturalHeight`.
- `SkillsMarketplace.svelte` supplies intrinsic dimensions and restores fallback artwork when loading,
  URL validation, or dimension validation fails.

These checks do **not** prove that the response bytes are WebP. A host can serve PNG/JPEG bytes from a
`.webp` URL, and browser image elements do not expose the decoded MIME type to this code.

## Backend changes still required

### 1. Match URL validation in `core_gateway/catalog.py`

In `normalise_image_url`, after the existing HTTPS, hostname, port, and credential checks:

- Parse the URL with `urlsplit`.
- Require `parsed.path.lower().endswith(".webp")`.
- Return a field-specific 422 validation error for other extensions and extensionless URLs.
- Apply the same rule to both `icon_url` and `banner_url`.

This gives publish requests the same URL contract as the SDK and PWA. It is only a naming check, not
content validation.

### 2. Verify actual WebP bytes and dimensions during publish

Add a gateway media-validation helper and invoke it from `publish_skill` after manifest normalization
but **before** artifact upload or database mutation. Pillow is a suitable decoder; add it to the
appropriate gateway requirements file if this approach is selected.

For each nonempty artwork URL:

1. Fetch the resource with strict connect/read timeouts, a small bounded response-size limit, and
   bounded concurrency.
2. Require a final HTTP 200 response. Rejecting redirects is the simplest safe policy.
3. Decode from bytes with Pillow. Do not trust the URL suffix or `Content-Type` header.
4. Require `image.format == "WEBP"`.
5. Require exactly `(512, 512)` for an icon or `(1600, 900)` for a banner.
6. Reject animated WebP unless animation support is explicitly desired.
7. Fully verify/decode the image and return a field-specific HTTP 422 error on failure.

**SSRF protection is mandatory** because publishers supply the URL. Use a hardened outbound fetcher
that allows only HTTPS on port 443 and rejects loopback, private, link-local, multicast, metadata-service,
and other non-public destinations. Validate every resolved address and the actual connected address;
a DNS check followed by an ordinary request is vulnerable to DNS rebinding. Apply redirect rules and
byte/time limits at the transport layer. Do not forward caller credentials or internal proxy headers.

If the gateway cannot safely make constrained outbound requests, actual byte verification must move to
an isolated validation service or a controlled upload/media proxy. Do not implement an unrestricted
`requests.get(url)` call in the gateway.

### 3. Handle existing and subsequently changed remote images

Publish-time checks do not affect rows already in `marketplace_skills`. Run a one-time audit using the
same validator and clear or quarantine non-WebP or incorrectly sized URLs. The PWA already falls back
for bad dimensions and non-WebP URL paths, but backend cleanup keeps API data consistent.

External hosts can also replace content after publication. Continuous enforcement requires periodic
revalidation or serving a validated copy through controlled hosting. Without one of those, the
backend guarantee is limited to publish time; the PWA's per-load dimension check remains the fallback.

### 4. Add backend tests

Extend `core_gateway/test_catalog.py` with PNG/JPEG/extensionless rejection and `.webp` acceptance,
including uppercase extensions and query strings.

Add publish tests with mocked HTTP transport and generated in-memory images covering:

- valid icon and banner;
- wrong dimensions in either axis;
- non-WebP bytes served from a `.webp` URL;
- malformed/truncated and animated WebP;
- timeout, oversized response, non-200 response, and redirect;
- private/loopback/link-local targets and DNS-rebinding defenses;
- preservation of metadata omission and blank/null clearing semantics.

Tests must not access publisher URLs on the live network.

## Rollout

No additional database column is required for publish-time validation. Deploy URL/content validation
before announcing the stricter contract, run the existing-image audit, then release the SDK and PWA.
If adding validation state or a managed media copy instead, design that schema and lifecycle separately.
