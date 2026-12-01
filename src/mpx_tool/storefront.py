"""Validation for storefront metadata stored in ``manifest.json``."""

from __future__ import annotations

from urllib.parse import urlsplit

MAX_TAGS = 16
MAX_TAG_LENGTH = 40
MAX_IMAGE_URL_LENGTH = 2048
# Backward-compatible name for callers of the original icon-only validator.
MAX_ICON_URL_LENGTH = MAX_IMAGE_URL_LENGTH


def normalise_tags(value: object) -> list[str]:
    """Trim and case-insensitively deduplicate a manifest tag array."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("Manifest 'tags' must be an array of strings.")
    if len(value) > MAX_TAGS:
        raise ValueError(f"Manifest 'tags' supports at most {MAX_TAGS} entries.")

    tags: list[str] = []
    seen: set[str] = set()
    for raw in value:
        if not isinstance(raw, str):
            raise ValueError("Manifest 'tags' must contain only strings.")
        tag = raw.strip()
        if not tag:
            continue
        if len(tag) > MAX_TAG_LENGTH:
            raise ValueError(f"Manifest tag {tag!r} exceeds {MAX_TAG_LENGTH} characters.")
        folded = tag.casefold()
        if folded not in seen:
            seen.add(folded)
            tags.append(tag)
    return tags


def normalise_image_url(value: object, field: str) -> str | None:
    """Return a validated externally hosted HTTPS image URL."""
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError(f"Manifest '{field}' must be an HTTPS URL string.")
    url = value.strip()
    if not url:
        return None
    if len(url) > MAX_IMAGE_URL_LENGTH:
        raise ValueError(f"Manifest '{field}' exceeds {MAX_IMAGE_URL_LENGTH} characters.")
    parsed = urlsplit(url)
    try:
        hostname = parsed.hostname
        parsed.port  # Force validation of malformed and out-of-range ports.
    except ValueError:
        hostname = None
    if (
        parsed.scheme.lower() != "https"
        or not parsed.netloc
        or not hostname
        or any(character.isspace() for character in hostname)
        or "\\" in hostname
    ):
        raise ValueError(f"Manifest '{field}' must be an absolute HTTPS URL.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"Manifest '{field}' must not contain credentials.")
    if not parsed.path.lower().endswith(".webp"):
        raise ValueError(f"Manifest '{field}' must reference a .webp image.")
    return url


def normalise_icon_url(value: object) -> str | None:
    return normalise_image_url(value, "icon_url")


def normalise_banner_url(value: object) -> str | None:
    return normalise_image_url(value, "banner_url")


def normalise_manifest_metadata(manifest: dict) -> dict:
    """Copy a manifest, normalizing only metadata fields actually supplied.

    Omission is significant during republish: the gateway preserves existing
    listing metadata for omitted fields, while explicit empty values clear it.
    """
    result = manifest.copy()
    if "tags" in result:
        result["tags"] = normalise_tags(result["tags"])
    for field, normalise in (("icon_url", normalise_icon_url), ("banner_url", normalise_banner_url)):
        if field in result:
            result[field] = normalise(result[field]) or ""
    return result
