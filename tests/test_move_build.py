import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from mpx_tool.commands.move.build import cmd_move_build
from mpx_tool.resources import SKILL_TESTER_URL


class MoveBuildResourceTests(unittest.TestCase):
    def test_successful_build_shows_skill_tester(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "src" / "dance.wat"
            source.parent.mkdir()
            source.write_text("(module)")
            args = SimpleNamespace(
                show_toolchains=False,
                source=str(source),
                output=None,
                local=True,
                validate=False,
                inspect=False,
            )

            def fake_compile(source, output, cwd):
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(b"\0asm\x01\0\0\0")

            stdout = io.StringIO()
            with patch("mpx_tool.commands.move.build._compile_local", fake_compile):
                with redirect_stdout(stdout):
                    cmd_move_build(args)

            self.assertIn("✅ Compiled", stdout.getvalue())
            self.assertIn(SKILL_TESTER_URL, stdout.getvalue())

class MoveAbiResourceTests(unittest.TestCase):
    def test_example_header_matches_bundled_header(self):
        from importlib.resources import files

        bundled = files("mpx_tool.commands.resource.move").joinpath("mpx_host.h").read_bytes()
        example = Path(__file__).parents[1] / "examples" / "hello_dance" / "include" / "mpx_host.h"
        self.assertEqual(example.read_bytes(), bundled)

    def test_abi_v10_rl_imports_are_available_in_every_language(self):
        from importlib.resources import files

        resources = files("mpx_tool.commands.resource.move")
        c_header = resources.joinpath("mpx_host.h").read_text()
        ts_header = resources.joinpath("mpx_env.ts").read_text()
        wat_reference = resources.joinpath("host_functions_wat.md").read_text()

        self.assertIn("#define MPX_ABI_VERSION 10", c_header)
        self.assertIn("MPX_ABI_VERSION: i32 = 10", ts_header)
        self.assertIn("Host ABI **v10**", wat_reference)
        for name in ("mpx_rl_select", "mpx_rl_start", "mpx_rl_cmd", "mpx_rl_stop", "mpx_rl_status"):
            self.assertIn(f"extern int {name}(", c_header)
            self.assertIn(f"function {name}(", ts_header)
            self.assertIn(f'"{name}"', wat_reference)


if __name__ == "__main__":
    unittest.main()
