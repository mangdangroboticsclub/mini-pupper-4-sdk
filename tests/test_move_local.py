"""`mpx move build --local` without Docker: zig for C, wasmtime for WAT (pip install "mpx-sdk[local]")."""

import importlib.util
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

from mpx_tool.commands.move.build import cmd_move_build, describe_module

RESOURCE = Path(__file__).resolve().parents[1] / "src" / "mpx_tool" / "commands" / "resource" / "move"
HAVE_ZIG = importlib.util.find_spec("ziglang") is not None
HAVE_WASMTIME = importlib.util.find_spec("wasmtime") is not None


def _build(source: Path) -> str:
    args = SimpleNamespace(show_toolchains=False, source=str(source), output=None, local=True,
                           validate=True, inspect=False)
    out = io.StringIO()
    cwd = os.getcwd()
    os.chdir(source.parent.parent)
    try:
        with redirect_stdout(out):
            cmd_move_build(args)
    finally:
        os.chdir(cwd)
    return out.getvalue()


@unittest.skipUnless(HAVE_ZIG and HAVE_WASMTIME, 'needs pip install "mpx-sdk[local]"')
class ZigBuildTests(unittest.TestCase):
    def test_template_c_skill_links_like_the_docker_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "include").mkdir()
            (root / "include" / "mpx_host.h").write_text((RESOURCE / "mpx_host.h").read_text(encoding="utf-8"))
            template = (RESOURCE / "skill.c.template").read_text(encoding="utf-8")
            (root / "src" / "demo.c").write_text(template.format(name="demo"))
            out = _build(root / "src" / "demo.c")
            self.assertIn("✅ Compiled", out)
            self.assertIn("is valid", out)
            lines = describe_module(root / "build" / "demo.wasm")
        joined = "\n".join(lines)
        # host functions stay "env" imports with the firmware's int return type
        self.assertIn("import env.print : (i32, i32) -> i32", joined)
        self.assertIn("export on_start : () -> nil", joined)
        # a 64 KB stack: 2 pages of memory, not zig's default 16 MB
        self.assertIn("export memory : memory, 2 page(s)", joined)
        self.assertNotIn("wasi_snapshot_preview1", joined)


@unittest.skipUnless(HAVE_WASMTIME, 'needs pip install "mpx-sdk[local]"')
class WatBuildTests(unittest.TestCase):
    def test_wat_builds_with_wasmtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "dance.wat").write_text(
                '(module (import "env" "robot_gait" (func $g (param i32) (result i32)))'
                ' (memory (export "memory") 1) (func (export "on_start")))'
            )
            out = _build(root / "src" / "dance.wat")
            self.assertIn("✅ Compiled dance.wat", out)
            self.assertIn("is valid", out)


if __name__ == "__main__":
    unittest.main()
