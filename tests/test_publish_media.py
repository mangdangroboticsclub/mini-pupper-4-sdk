import argparse
import base64
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from mpx_tool.commands.publish import cmd_publish


def write_image(path: Path, size=(256, 256), image_format="PNG") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (30, 90, 140)).save(path, format=image_format)


class PublishMediaTests(unittest.TestCase):
    def _project(self, root: Path) -> None:
        (root / "skill.js").write_text("export default {};\n")
        (root / "manifest.json").write_text(json.dumps({
            "slug": "shop-helper",
            "title": "Shop Helper",
            "version": "1.0.0",
            "skill_type": "AWA",
            "icon_url": "https://cdn.example.com/old-icon.webp",
            "banner_url": "https://cdn.example.com/old-banner.webp",
        }))

    def _args(self, root: Path, *, clear_icon=False, clear_banner=False) -> argparse.Namespace:
        return argparse.Namespace(
            dir=str(root), force=False, price=None, currency=None, gateway_url=None,
            clear_icon=clear_icon, clear_banner=clear_banner,
        )

    def _patches(self, client):
        return (
            patch("mpx_tool.commands.publish.read_token", return_value="token"),
            patch("mpx_tool.commands.publish.get_username_from_token", return_value="alice"),
            patch("mpx_tool.commands.publish.read_state", return_value={}),
            patch("mpx_tool.commands.publish.write_state"),
            patch("mpx_tool.commands.publish.GatewayClient", return_value=client),
        )

    def test_converts_local_media_and_reuses_payload_on_version_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._project(root)
            write_image(root / "media" / "icon.input", size=(256, 256))
            write_image(root / "media" / "banner.jpg", size=(1280, 720), image_format="JPEG")
            client = Mock()
            client.publish.side_effect = [
                (409, {"current_version": "1.0.0"}),
                (201, {
                    "path": "skills/alice~shop-helper",
                    "icon_url": "https://media.mangdang.org/skills/alice~shop-helper/icon-hash.webp",
                    "banner_url": "https://media.mangdang.org/skills/alice~shop-helper/banner-hash.webp",
                }),
            ]
            stdout = io.StringIO()
            auth, username, state, write_state, gateway = self._patches(client)
            with (auth, username, state, write_state, gateway,
                  patch("builtins.input", return_value=""),
                  patch("mpx_tool.commands.publish._prompt_semver_bump", return_value="1.0.1"),
                  redirect_stdout(stdout)):
                cmd_publish(self._args(root))

            self.assertEqual(client.publish.call_count, 2)
            first = client.publish.call_args_list[0].kwargs
            second = client.publish.call_args_list[1].kwargs
            self.assertEqual(first["media"], second["media"])
            self.assertEqual(first["clear_media"], None)
            self.assertNotIn("icon_url", first["manifest"])
            self.assertNotIn("banner_url", first["manifest"])
            self.assertEqual(second["manifest"]["version"], "1.0.1")
            for kind in ("icon", "banner"):
                payload = first["media"][kind]
                self.assertEqual(payload["content_type"], "image/webp")
                self.assertEqual(payload["filename"], f"{kind}.webp")
                with Image.open(io.BytesIO(base64.b64decode(payload["data"]))) as image:
                    self.assertEqual(image.format, "WEBP")
            self.assertIn("media.mangdang.org", stdout.getvalue())

            source = json.loads((root / "manifest.json").read_text())
            self.assertEqual(source["version"], "1.0.1")
            self.assertEqual(source["icon_url"], "https://cdn.example.com/old-icon.webp")
            self.assertEqual(source["banner_url"], "https://cdn.example.com/old-banner.webp")

    def test_media_warning_can_cancel_publish_for_image_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._project(root)
            write_image(root / "media" / "icon.png", size=(256, 256))
            client = Mock()
            stdout = io.StringIO()
            auth, username, state, write_state, gateway = self._patches(client)
            with (auth, username, state, write_state, gateway,
                  patch("builtins.input", return_value="n") as confirmation,
                  redirect_stdout(stdout)):
                cmd_publish(self._args(root))
            confirmation.assert_called_once_with("Proceed? (Y/n) ")
            self.assertIn("Publish cancelled", stdout.getvalue())
            self.assertNotIn("Published", stdout.getvalue())
            client.publish.assert_not_called()

    def test_media_warning_input_eof_aborts_instead_of_bypassing_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._project(root)
            write_image(root / "media" / "icon.png", size=(256, 256))
            client = Mock()
            stdout = io.StringIO()
            stderr = io.StringIO()
            auth, username, state, write_state, gateway = self._patches(client)
            with (auth, username, state, write_state, gateway,
                  patch("builtins.input", side_effect=EOFError),
                  self.assertRaises(SystemExit),
                  redirect_stdout(stdout), redirect_stderr(stderr)):
                cmd_publish(self._args(root))
            self.assertIn("Media confirmation is required", stderr.getvalue())
            self.assertNotIn("Published", stdout.getvalue())
            client.publish.assert_not_called()

    def test_clear_media_does_not_require_a_local_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._project(root)
            client = Mock()
            client.publish.return_value = (201, {})
            auth, username, state, write_state, gateway = self._patches(client)
            with (auth, username, state, write_state, gateway, redirect_stdout(io.StringIO())):
                cmd_publish(self._args(root, clear_banner=True))
            request = client.publish.call_args.kwargs
            self.assertIsNone(request["media"])
            self.assertEqual(request["clear_media"], {"icon": False, "banner": True})
            self.assertEqual(request["manifest"]["banner_url"], "")
            self.assertEqual(request["manifest"]["icon_url"], "https://cdn.example.com/old-icon.webp")

    def test_local_file_conflicts_with_clear_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._project(root)
            write_image(root / "media" / "icon.png")
            client = Mock()
            auth, username, state, write_state, gateway = self._patches(client)
            with (auth, username, state, write_state, gateway,
                  self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
                cmd_publish(self._args(root, clear_icon=True))
            client.publish.assert_not_called()

    def test_unconvertible_media_prevents_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._project(root)
            (root / "media").mkdir()
            (root / "media" / "banner.svg").write_text("<svg/>")
            client = Mock()
            auth, username, state, write_state, gateway = self._patches(client)
            with (auth, username, state, write_state, gateway,
                  self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
                cmd_publish(self._args(root))
            client.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
