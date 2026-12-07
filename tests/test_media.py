import base64
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from mpx_tool.media import MAX_MEDIA_BYTES, discover_media, media_warnings, prepare_media


def image_bytes(image_format="PNG", size=(128, 96), *, animated=False) -> bytes:
    output = BytesIO()
    first = Image.new("RGBA", size, (20, 80, 120, 180))
    if animated:
        second = Image.new("RGBA", size, (120, 80, 20, 255))
        first.save(output, format=image_format, save_all=True, append_images=[second], duration=80, loop=0)
    else:
        if image_format == "JPEG":
            first = first.convert("RGB")
        first.save(output, format=image_format)
    return output.getvalue()


class MediaDiscoveryTests(unittest.TestCase):
    def test_discovers_by_name_not_extension_and_ignores_other_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            media = root / "media"
            media.mkdir()
            (media / "icon.data").write_bytes(image_bytes("PNG"))
            (media / "banner.photo").write_bytes(image_bytes("JPEG"))
            (media / "README.md").write_text("not media")
            (media / "iconography.png").write_bytes(image_bytes("PNG"))
            found = discover_media(root)
            self.assertEqual(found["icon"], media / "icon.data")
            self.assertEqual(found["banner"], media / "banner.photo")

    def test_missing_media_is_omitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(discover_media(Path(tmp)), {})

    def test_duplicate_candidates_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "media"
            media.mkdir()
            (media / "icon.png").write_bytes(image_bytes("PNG"))
            (media / "ICON.jpg").write_bytes(image_bytes("JPEG"))
            with self.assertRaisesRegex(ValueError, "Several icon images"):
                discover_media(Path(tmp))

    def test_escaping_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            media = root / "media"
            media.mkdir(parents=True)
            outside = Path(tmp) / "outside.png"
            outside.write_bytes(image_bytes("PNG"))
            (media / "icon.png").symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "inside the skill directory"):
                discover_media(root)

    def test_source_size_limit_is_enforced_before_decoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp) / "media"
            media.mkdir()
            (media / "icon.png").write_bytes(b"not an image")
            with patch.dict(MAX_MEDIA_BYTES, {"icon": 4, "banner": 100}):
                with self.assertRaisesRegex(ValueError, "source limit"):
                    discover_media(Path(tmp))


class MediaConversionTests(unittest.TestCase):
    def test_supported_pillow_formats_become_static_webp_without_resizing(self):
        for image_format in ("PNG", "JPEG", "BMP", "TIFF", "WEBP"):
            with self.subTest(image_format=image_format), tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / f"icon.{image_format.lower()}"
                source.write_bytes(image_bytes(image_format, size=(256, 256)))
                prepared, warnings = prepare_media({"icon": source})
                item = prepared["icon"]
                self.assertEqual((item.width, item.height), (256, 256))
                with Image.open(BytesIO(item.data)) as converted:
                    self.assertEqual(converted.format, "WEBP")
                    self.assertEqual(converted.size, (256, 256))
                    self.assertFalse(getattr(converted, "is_animated", False))
                self.assertTrue(any("resolution" in warning for warning in warnings))
                self.assertEqual(base64.b64decode(item.payload()["data"]), item.data)
                self.assertEqual(item.payload()["content_type"], "image/webp")
                self.assertEqual(item.payload()["filename"], "icon.webp")

    def test_low_resolution_and_aspect_ratio_warn_but_do_not_reject(self):
        warnings = media_warnings("banner", 800, 800)
        self.assertTrue(any("recommended at least 1600 x 900" in warning for warning in warnings))
        self.assertTrue(any("aspect ratio is 1:1; recommended 16:9" in warning for warning in warnings))
        self.assertEqual(media_warnings("icon", 512, 512), [])
        self.assertEqual(media_warnings("banner", 1600, 900), [])

    def test_animated_input_uses_first_frame_without_extra_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "icon.gif"
            source.write_bytes(image_bytes("GIF", size=(512, 512), animated=True))
            prepared, warnings = prepare_media({"icon": source})
            with Image.open(BytesIO(prepared["icon"].data)) as converted:
                self.assertFalse(getattr(converted, "is_animated", False))
                red, green, blue, alpha = converted.convert("RGBA").getpixel((0, 0))
                self.assertLess(red, 60)
                self.assertGreater(blue, 80)
            self.assertEqual(warnings, [])

    def test_rgb_color_key_transparency_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "icon.png"
            Image.new("RGB", (512, 512), (255, 0, 0)).save(source, transparency=(255, 0, 0))
            prepared, warnings = prepare_media({"icon": source})
            with Image.open(BytesIO(prepared["icon"].data)) as converted:
                self.assertEqual(converted.convert("RGBA").getpixel((0, 0))[3], 0)
            self.assertEqual(warnings, [])

    def test_exif_orientation_is_applied_before_dimension_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "icon.jpg"
            exif = Image.Exif()
            exif[274] = 6  # Rotate 200 x 100 into 100 x 200.
            Image.new("RGB", (200, 100), (20, 80, 120)).save(source, exif=exif)
            prepared, warnings = prepare_media({"icon": source})
            self.assertEqual((prepared["icon"].width, prepared["icon"].height), (100, 200))
            self.assertTrue(any("100 x 200" in warning for warning in warnings))

    def test_decompression_bomb_warning_and_error_are_clear_failures(self):
        for size, pixels in (((4, 4), 10), ((5, 5), 10)):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / "icon.png"
                Image.new("RGB", size).save(source)
                with patch.object(Image, "MAX_IMAGE_PIXELS", pixels):
                    with self.assertRaisesRegex(ValueError, "cannot be converted to WebP"):
                        prepare_media({"icon": source})

    def test_unreadable_input_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "icon.svg"
            source.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
            with self.assertRaisesRegex(ValueError, "cannot be converted to WebP"):
                prepare_media({"icon": source})


if __name__ == "__main__":
    unittest.main()
