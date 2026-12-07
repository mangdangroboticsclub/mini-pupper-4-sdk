import argparse
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mpx_tool.commands.move.init import cmd_move_init
from mpx_tool.commands.web.init import cmd_web_init


class ScaffoldMediaTests(unittest.TestCase):
    def test_move_init_creates_media_guide_without_fake_images_or_blank_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "dance"
            args = argparse.Namespace(
                name="dance", lang="c", dir=str(root), slug=None, title=None,
                version=None, yes=True, gateway_url=None,
            )
            with patch("mpx_tool.commands.move.init.check_slug_collision"), redirect_stdout(io.StringIO()):
                cmd_move_init(args)
            manifest = json.loads((root / "manifest.json").read_text())
            self.assertNotIn("icon_url", manifest)
            self.assertNotIn("banner_url", manifest)
            self.assertIn("Any image format", (root / "media" / "README.md").read_text())
            self.assertEqual([path.name for path in (root / "media").iterdir()], ["README.md"])

    def test_web_init_creates_media_guide_without_blank_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop"
            args = argparse.Namespace(
                target="example.com", dir=str(root), slug=None, title=None,
                version=None, yes=True, gateway_url=None,
            )
            with patch("mpx_tool.commands.web.init.check_slug_collision"), redirect_stdout(io.StringIO()):
                cmd_web_init(args)
            manifest = json.loads((root / "manifest.json").read_text())
            self.assertNotIn("icon_url", manifest)
            self.assertNotIn("banner_url", manifest)
            self.assertTrue((root / "media" / "README.md").is_file())
            self.assertIn("media/icon", (root / "GUIDE.md").read_text())


if __name__ == "__main__":
    unittest.main()
