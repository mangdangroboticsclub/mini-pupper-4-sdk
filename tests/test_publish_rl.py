"""RL manifest generation and marketplace publishing."""

import argparse
import base64
import hashlib
import io
import json
import struct
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from mpx_tool.commands.publish import cmd_publish
from mpx_tool.commands.rl import cmd_rl_manifest
from mpx_tool.rl import PolicyValidationError, inspect_policy


def make_policy(path: Path, *, name="walker_sku2", robot="sku2", flags=1) -> bytes:
    """Build a small, checksum-valid MPXP v1 container for CLI tests."""
    blob = bytearray(640)
    struct.pack_into("<4sIII", blob, 0, b"MPXP", 1, len(blob), 0)
    struct.pack_into("<48s16s", blob, 16, name.encode(), robot.encode())
    struct.pack_into("<I", blob, 80, 1)
    struct.pack_into("<9I", blob, 84, 45, 12, 0, 0, 0, 0, 0, 0, 0)
    struct.pack_into("<IIII", blob, 120, 1, flags, 0, 0)
    struct.pack_into("<I", blob, 12, zlib.crc32(bytes(blob[16:])) & 0xFFFFFFFF)
    path.write_bytes(blob)
    return bytes(blob)


class PolicyInspectionTests(unittest.TestCase):
    def test_inspects_policy_metadata_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "walker.mpxp"
            data = make_policy(path)
            meta = inspect_policy(path)
        self.assertEqual(meta["name"], "walker_sku2")
        self.assertEqual(meta["robot"], "sku2")
        self.assertEqual(meta["kind"], "walk")
        self.assertEqual(meta["format_version"], 1)
        self.assertEqual(meta["size_bytes"], len(data))
        self.assertEqual(meta["sha256"], hashlib.sha256(data).hexdigest())

    def test_rejects_bad_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.mpxp"
            make_policy(path)
            blob = bytearray(path.read_bytes())
            blob[-1] = 1
            path.write_bytes(blob)
            with self.assertRaisesRegex(PolicyValidationError, "checksum"):
                inspect_policy(path)


class RLManifestCommandTests(unittest.TestCase):
    def test_generates_manifest_next_to_project_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = root / "build" / "walker.mpxp"
            policy.parent.mkdir()
            make_policy(policy)
            args = SimpleNamespace(
                mpxp=str(policy), out=str(root / "manifest.json"), slug=None,
                title=None, version="1.0.0", readme=None, force=False,
            )
            with redirect_stdout(io.StringIO()):
                cmd_rl_manifest(args)
            manifest = json.loads((root / "manifest.json").read_text())
        self.assertEqual(manifest["skill_type"], "RL")
        self.assertEqual(manifest["source_language"], "mpxp")
        self.assertEqual(manifest["slug"], "walker_sku2")
        self.assertEqual(manifest["artifact"], "build/walker.mpxp")
        self.assertEqual(manifest["robot"], "sku2")
        self.assertEqual(manifest["policy_kind"], "walk")

    def test_does_not_overwrite_manifest_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = root / "walker.mpxp"
            make_policy(policy)
            (root / "manifest.json").write_text("{}")
            args = SimpleNamespace(
                mpxp=str(policy), out=str(root / "manifest.json"), slug=None,
                title=None, version="1.0.0", readme=None, force=False,
            )
            with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
                cmd_rl_manifest(args)
            self.assertEqual(json.loads((root / "manifest.json").read_text()), {})


class RLPublishTests(unittest.TestCase):
    def _args(self, root: Path) -> argparse.Namespace:
        return argparse.Namespace(
            dir=str(root), force=False, price=None, currency=None, gateway_url=None,
        )

    def test_publishes_mpxp_with_refreshed_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = root / "build" / "walker.mpxp"
            policy.parent.mkdir()
            data = make_policy(policy)
            (root / "manifest.json").write_text(json.dumps({
                "slug": "walker", "title": "Walker", "version": "1.0.0",
                "skill_type": "RL", "source_language": "mpxp",
                "artifact": "build/walker.mpxp", "robot": "sku1",
            }))
            client = unittest.mock.Mock()
            client.publish.return_value = (201, {"path": "skills/user~walker"})
            with (
                patch("mpx_tool.commands.publish.read_token", return_value="token"),
                patch("mpx_tool.commands.publish.get_username_from_token", return_value="user"),
                patch("mpx_tool.commands.publish.read_state", return_value={}),
                patch("mpx_tool.commands.publish.write_state"),
                patch("mpx_tool.commands.publish.GatewayClient", return_value=client),
                redirect_stdout(io.StringIO()),
            ):
                cmd_publish(self._args(root))
            request = client.publish.call_args.kwargs
        self.assertEqual(request["skill_type"], "RL")
        self.assertEqual(request["source_language"], "mpxp")
        self.assertEqual(base64.b64decode(request["artifact_b64"]), data)
        self.assertEqual(request["manifest"]["robot"], "sku2")
        self.assertEqual(request["manifest"]["policy_name"], "walker_sku2")
        self.assertEqual(request["manifest"]["artifact_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(request["manifest"]["artifact_size_bytes"], len(data))

    def test_rejects_policy_changed_between_inspection_and_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = root / "walker.mpxp"
            make_policy(policy)
            (root / "manifest.json").write_text(json.dumps({
                "slug": "walker", "version": "1.0.0", "skill_type": "RL",
                "artifact": "walker.mpxp",
            }))
            client = unittest.mock.Mock()

            def inspect_then_replace(path):
                metadata = inspect_policy(path)
                make_policy(Path(path), name="replacement")
                return metadata

            with (
                patch("mpx_tool.commands.publish.read_token", return_value="token"),
                patch("mpx_tool.commands.publish.get_username_from_token", return_value="user"),
                patch("mpx_tool.commands.publish.inspect_policy", side_effect=inspect_then_replace),
                patch("mpx_tool.commands.publish.GatewayClient", return_value=client),
                self.assertRaises(SystemExit),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                cmd_publish(self._args(root))
            client.publish.assert_not_called()

    def test_rejects_artifact_outside_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            make_policy(Path(tmp) / "outside.mpxp")
            (root / "manifest.json").write_text(json.dumps({
                "slug": "walker", "version": "1.0.0", "skill_type": "RL",
                "artifact": "../outside.mpxp",
            }))
            with (
                patch("mpx_tool.commands.publish.read_token", return_value="token"),
                patch("mpx_tool.commands.publish.get_username_from_token", return_value="user"),
                self.assertRaises(SystemExit),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                cmd_publish(self._args(root))

    def test_rejects_missing_declared_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manifest.json").write_text(json.dumps({
                "slug": "walker", "version": "1.0.0", "skill_type": "RL",
                "artifact": "build/missing.mpxp",
            }))
            with (
                patch("mpx_tool.commands.publish.read_token", return_value="token"),
                patch("mpx_tool.commands.publish.get_username_from_token", return_value="user"),
                self.assertRaises(SystemExit),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                cmd_publish(self._args(root))


if __name__ == "__main__":
    unittest.main()
