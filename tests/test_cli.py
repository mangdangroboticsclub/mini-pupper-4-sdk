import argparse
import unittest

from mpx_tool import cli
from mpx_tool.cli import build_parser
from mpx_tool.resources import DEVELOPER_PORTAL_URL, SKILL_TESTER_URL


class CliResourceTests(unittest.TestCase):
    def test_top_level_help_mentions_developer_resources(self):
        help_text = build_parser().format_help()
        self.assertIn(DEVELOPER_PORTAL_URL, help_text)
        self.assertIn(SKILL_TESTER_URL, help_text)

    def test_publish_help_mentions_developer_resources(self):
        parser = build_parser()
        subparsers = next(
            action for action in parser._actions
            if isinstance(action, argparse._SubParsersAction)
        )
        help_text = subparsers.choices["publish"].format_help()
        self.assertIn(DEVELOPER_PORTAL_URL, help_text)
        self.assertIn(SKILL_TESTER_URL, help_text)

    def test_rl_manifest_and_metadata_commands_are_registered(self):
        parser = build_parser()
        args = parser.parse_args(["rl", "manifest", "build/walker.mpxp", "--slug", "walker"])
        self.assertEqual(args.rl_command, "manifest")
        self.assertEqual(args.slug, "walker")
        args = parser.parse_args(["rl", "update-manifest", ".", "--version", "1.1.0"])
        self.assertEqual(args.rl_command, "update-manifest")
        self.assertEqual(args.version, "1.1.0")
        args = parser.parse_args(["update-manifest", ".", "--banner-url", "https://images.example.com/banner.webp"])
        self.assertEqual(args.banner_url, "https://images.example.com/banner.webp")

    def test_move_inspect_is_registered(self):
        parser = build_parser()
        args = parser.parse_args(["move", "inspect", "build/skill.wasm", "--json"])
        self.assertEqual(args.command, "move")
        self.assertEqual(args.move_command, "inspect")
        self.assertEqual(args.wasm, "build/skill.wasm")
        self.assertTrue(args.json)
        from mpx_tool.commands.move.inspect import cmd_move_inspect
        self.assertIs(cli._MOVE["inspect"], cmd_move_inspect)

    def test_legacy_entry_points_are_removed(self):
        self.assertFalse(hasattr(cli, "main_legacy_cli"))
        self.assertFalse(hasattr(cli, "main_legacy_awa"))


if __name__ == "__main__":
    unittest.main()
