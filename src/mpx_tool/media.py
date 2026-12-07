"""Local storefront-media discovery and WebP conversion.

Media lives beside ``manifest.json`` as ``media/icon.*`` and
``media/banner.*``. Any static or animated image Pillow can decode is accepted;
animated inputs are reduced to their first frame. Images are never resized or
cropped: recommendations produce warnings, not validation failures.
"""

from __future__ import annotations

import base64
import warnings
from dataclasses import dataclass
from io import BytesIO
from math import gcd
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

MEDIA_KINDS = ("icon", "banner")
RECOMMENDED_DIMENSIONS = {"icon": (512, 512), "banner": (1600, 900)}
MAX_MEDIA_BYTES = {"icon": 2 * 1024 * 1024, "banner": 5 * 1024 * 1024}

MEDIA_GUIDE = """# Storefront media

Place one optional icon and one optional banner here before `mpx publish`.

- `icon.<extension>`: square image, recommended at least 512 x 512, maximum 2 MiB.
- `banner.<extension>`: 16:9 image, recommended at least 1600 x 900, maximum 5 MiB.

Any image format supported by Pillow is accepted and converted to WebP during
publish. Animated images use their first frame. Images are not resized or
cropped; low resolutions and non-recommended aspect ratios produce warnings.
After warnings, `Proceed? (Y/n)` lets you cancel and replace the images.
Other files in this directory, including this guide, are not uploaded.
"""


@dataclass(frozen=True)
class PreparedMedia:
    """One validated, converted image ready for the publish API."""

    kind: str
    source: Path
    data: bytes
    width: int
    height: int

    def payload(self) -> dict[str, str]:
        return {
            "filename": f"{self.kind}.webp",
            "content_type": "image/webp",
            "data": base64.b64encode(self.data).decode("ascii"),
        }


def discover_media(skill_dir: Path) -> dict[str, Path]:
    """Return conventional media files, rejecting ambiguous or unsafe paths."""
    root = skill_dir.resolve()
    directory = root / "media"
    if not directory.exists():
        return {}
    if not directory.is_dir():
        raise ValueError(f"Media path is not a directory: {directory}")

    discovered: dict[str, Path] = {}
    for kind in MEDIA_KINDS:
        candidates = sorted(
            path for path in directory.iterdir()
            if path.stem.casefold() == kind
        )
        if len(candidates) > 1:
            names = ", ".join(path.name for path in candidates)
            raise ValueError(f"Several {kind} images found in {directory}: {names}. Keep only one.")
        if not candidates:
            continue
        candidate = candidates[0]
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            raise ValueError(f"{kind.capitalize()} image must stay inside the skill directory.") from None
        if not resolved.is_file():
            raise ValueError(f"{kind.capitalize()} image is not a regular file: {candidate}")
        if resolved.stat().st_size > MAX_MEDIA_BYTES[kind]:
            raise ValueError(
                f"{kind.capitalize()} image exceeds the {MAX_MEDIA_BYTES[kind]} byte source limit."
            )
        discovered[kind] = resolved
    return discovered


def _aspect_ratio(width: int, height: int) -> str:
    divisor = gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def media_warnings(kind: str, width: int, height: int) -> list[str]:
    """Return non-fatal recommendations for an image's dimensions."""
    label = kind.capitalize()
    recommended_width, recommended_height = RECOMMENDED_DIMENSIONS[kind]
    result: list[str] = []
    if width < recommended_width or height < recommended_height:
        result.append(
            f"{label} resolution is {width} x {height}; "
            f"recommended at least {recommended_width} x {recommended_height}."
        )
    expected_width, expected_height = RECOMMENDED_DIMENSIONS[kind]
    if width * expected_height != height * expected_width:
        result.append(
            f"{label} aspect ratio is {_aspect_ratio(width, height)}; "
            f"recommended {_aspect_ratio(expected_width, expected_height)}."
        )
    return result


def prepare_media(media: dict[str, Path]) -> tuple[dict[str, PreparedMedia], list[str]]:
    """Decode and convert images to static WebP without changing their shape."""
    prepared: dict[str, PreparedMedia] = {}
    messages: list[str] = []
    for kind, source in media.items():
        if kind not in MEDIA_KINDS:
            raise ValueError(f"Unknown media kind: {kind}")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(source) as image:
                    image.seek(0)  # Animated formats intentionally use frame zero.
                    frame = ImageOps.exif_transpose(image)
                    frame.load()
                    width, height = frame.size
                    messages.extend(media_warnings(kind, width, height))
                    if frame.mode == "La":  # Pillow cannot convert premultiplied La directly.
                        frame = frame.convert("LA")
                    has_alpha = (
                        any(band.lower() == "a" for band in frame.getbands())
                        or "transparency" in frame.info
                    )
                    converted = frame.convert("RGBA" if has_alpha else "RGB")
                    output = BytesIO()
                    converted.save(output, format="WEBP", quality=90, method=6)
        except (
            OSError,
            ValueError,
            UnidentifiedImageError,
            Image.DecompressionBombWarning,
            Image.DecompressionBombError,
        ) as exc:
            raise ValueError(f"{kind.capitalize()} image cannot be converted to WebP: {source}: {exc}") from None

        data = output.getvalue()
        if len(data) > MAX_MEDIA_BYTES[kind]:
            raise ValueError(
                f"{kind.capitalize()} WebP exceeds the {MAX_MEDIA_BYTES[kind]} byte upload limit; "
                "use a smaller source image."
            )
        prepared[kind] = PreparedMedia(kind, source, data, width, height)
    return prepared, messages
