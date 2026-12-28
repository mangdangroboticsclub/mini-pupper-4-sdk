import base64
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from mpx_tool.commands.move.build import cmd_move_build
from mpx_tool.commands.move.init import cmd_move_init
from mpx_tool.commands.move.inspect import cmd_move_inspect
from mpx_tool.commands.publish import cmd_publish
from mpx_tool.move_manifest import (
    DEFAULT_TIMEOUT_MS,
    FEATURE_ORDER,
    HOST_FUNCTION_FEATURES,
    KNOWN_HOST_FUNCTIONS,
    MAX_TIMEOUT_MS,
    MPX_SECTION_NAME,
    WasmFormatError,
    analyze_wasm,
    get_custom_section,
    read_mpx_metadata,
    read_wasm_imports,
    sdk_abi_version,
    set_custom_section,
    sync_move_manifest,
    validate_robots,
    validate_timeout_ms,
)


def uleb(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def wname(text: str) -> bytes:
    raw = text.encode("utf-8")
    return uleb(len(raw)) + raw


def make_wasm_imports(entries: list[tuple[str, str, int]]) -> bytes:
    body = uleb(len(entries))
    for module, name, kind in entries:
        body += wname(module) + wname(name) + bytes([kind])
        if kind == 0:
            body += uleb(0)
        elif kind == 2:
            body += uleb(0) + uleb(1)
        elif kind == 3:
            body += b"\x7f\x00"
        else:
            raise AssertionError(f"unsupported test import kind {kind}")
    type_body = uleb(1) + b"\x60\x00\x00"  # one func type () -> ()
    type_sec = b"\x01" + uleb(len(type_body)) + type_body
    return b"\0asm\x01\0\0\0" + type_sec + b"\x02" + uleb(len(body)) + body


class MoveManifestFieldsTests(unittest.TestCase):
    def test_bundled_header_functions_are_all_accounted_for(self):
        from importlib.resources import files

        header = (files("mpx_tool.commands.resource.move") / "mpx_host.h").read_text(encoding="utf-8")
        declared = set(re.findall(r"^extern (?:int|float) (\w+)\(", header, re.MULTILINE))
        self.assertGreater(len(declared), 100)
        self.assertEqual(declared, set(KNOWN_HOST_FUNCTIONS))
        for funcs in HOST_FUNCTION_FEATURES.values():
            self.assertTrue(funcs <= set(FEATURE_ORDER))
        self.assertEqual(sdk_abi_version(), 10)

    def test_robots_validation_and_normalization(self):
        self.assertEqual(validate_robots(["4Q", "4", "4q"]), ["4", "4Q"])
        self.assertEqual(validate_robots(["4P"]), ["4P"])
        for bad in ([], "4", ["3"], ["4X"], [4], [None]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_robots(bad)

    def test_timeout_validation(self):
        self.assertEqual(validate_timeout_ms(0), 0)
        self.assertEqual(validate_timeout_ms(60000), 60000)
        self.assertEqual(validate_timeout_ms(MAX_TIMEOUT_MS), MAX_TIMEOUT_MS)
        for bad in (-1, MAX_TIMEOUT_MS + 1, True, False, 1.5, "60000", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_timeout_ms(bad)


class WasmParserAndFeaturesTests(unittest.TestCase):
    def test_import_kinds_parsed(self):
        wasm = make_wasm_imports([
            ("env", "print", 0),
            ("env", "memory", 2),
            ("env", "state", 3),
            ("wasi_snapshot_preview1", "fd_write", 0),
        ])
        parsed = read_wasm_imports(wasm)
        self.assertEqual([(i.module, i.name, i.kind) for i in parsed], [
            ("env", "print", 0), ("env", "memory", 2),
            ("env", "state", 3), ("wasi_snapshot_preview1", "fd_write", 0),
        ])

    def test_features_cover_all_capabilities_and_multi_feature_imports(self):
        names = [
            "robot_gait", "servo_lock", "robot_imu_read", "display_clear",
            "mpx_audio_stream_url", "mpx_mic_read", "fs_write", "mpx_rl_start", "print",
        ]
        wasm = make_wasm_imports(
            [("env", n, 0) for n in names]
            + [("env", "memory", 2), ("wasi_snapshot_preview1", "fd_write", 0)]
        )
        result = analyze_wasm(wasm)
        self.assertEqual(result.features, list(FEATURE_ORDER))
        self.assertIn("mpx_audio_stream_url", result.feature_functions["audio"])
        self.assertIn("mpx_audio_stream_url", result.feature_functions["network"])
        self.assertEqual(result.unknown_host_imports, [])
        self.assertEqual(result.external_imports, ["wasi_snapshot_preview1.fd_write"])
        self.assertEqual(len(result.other_env_imports), 1)
        self.assertIn("memory", result.other_env_imports[0])
        self.assertEqual(result.min_abi, 10)

    def test_unknown_imports_and_core_only_features(self):
        core = analyze_wasm(make_wasm_imports([("env", "print", 0), ("env", "robot_delay_ms", 0), ("env", "future_fn", 0)]))
        self.assertEqual(core.features, [])
        self.assertEqual(core.unknown_host_imports, ["future_fn"])
        self.assertEqual(core.min_abi, 1)

        display_only = analyze_wasm(make_wasm_imports([("env", "display_show_text", 0)]))
        self.assertEqual(display_only.features, ["display"])
        self.assertEqual(display_only.min_abi, 6)

    def test_malformed_modules_rejected(self):
        for bad in (b"", b"\0asm", b"\0asm\x02\0\0\0", b"\0asm\x01\0\0\0\x02\x05\x01"):
            with self.subTest(bad=bad), self.assertRaises(WasmFormatError):
                read_wasm_imports(bad)

    def test_custom_section_roundtrip_and_idempotency(self):
        base = make_wasm_imports([("env", "robot_gait", 0)])
        with_other = set_custom_section(base, "name", b"\x00\x00")
        payload = json.dumps({"abi": 10, "timeout_ms": 0}).encode("utf-8")
        once = set_custom_section(with_other, MPX_SECTION_NAME, payload)
        twice = set_custom_section(once, MPX_SECTION_NAME, payload)

        self.assertEqual(once, twice)
        self.assertEqual(get_custom_section(once, MPX_SECTION_NAME), payload)
        self.assertEqual(get_custom_section(once, "name"), b"\x00\x00")
        self.assertEqual(read_wasm_imports(once), read_wasm_imports(base))
        self.assertEqual(read_mpx_metadata(once)["timeout_ms"], 0)

        try:
            import wasmtime
        except ImportError:
            wasmtime = None
        if wasmtime is not None:
            wasmtime.Module.validate(wasmtime.Engine(), once)

    def test_wat2wasm_cross_check_if_wasmtime_available(self):
        try:
            import wasmtime
        except ImportError:
            self.skipTest("wasmtime not installed")
        binary = wasmtime.wat2wasm("""
            (module
              (import "env" "robot_gait" (func $g (param i32) (result i32)))
              (import "env" "display_show" (func $d (param i32) (result i32)))
              (import "env" "memory" (memory 1))
              (func (export "on_start"))
            )
        """)
        analysis = analyze_wasm(binary)
        self.assertEqual(analysis.features, ["motion", "display"])


class SyncAndWorkflowTests(unittest.TestCase):
    def _base_manifest(self, **extra) -> dict:
        data = {
            "slug": "wave",
            "title": "Wave",
            "skill_type": "WASM",
            "source_language": "c",
            "version": "1.0.0",
            "readme": "Wave hello.",
            "tags": ["wave"],
        }
        data.update(extra)
        return data

    def test_sync_fills_defaults_and_preserves_unlimited_timeout(self):
        wasm = make_wasm_imports([("env", "display_clear", 0), ("env", "robot_gait", 0)])
        updated, analysis, new_wasm = sync_move_manifest(self._base_manifest(timeout_ms=0), wasm)
        self.assertEqual(updated["robots"], ["4", "4P", "4Q"])
        self.assertEqual(updated["timeout_ms"], 0)
        self.assertEqual(updated["abi"], sdk_abi_version())
        self.assertEqual(updated["features"], ["motion", "display"])
        embedded = read_mpx_metadata(new_wasm)
        self.assertEqual(embedded["timeout_ms"], 0)
        self.assertEqual(embedded["features"], ["motion", "display"])
        self.assertEqual(analysis.features, ["motion", "display"])

    def test_scaffold_writes_new_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "proj"
            args = SimpleNamespace(
                name="wave", lang="c", dir=str(target), slug="wave", title="Wave",
                version="1.0.0", yes=True, gateway_url=None,
            )
            with patch("mpx_tool.commands.move.init.check_slug_collision"), redirect_stdout(io.StringIO()):
                cmd_move_init(args)
            manifest = json.loads((target / "manifest.json").read_text())
            self.assertEqual(manifest["robots"], ["4", "4P", "4Q"])
            self.assertEqual(manifest["abi"], sdk_abi_version())
            self.assertEqual(manifest["timeout_ms"], DEFAULT_TIMEOUT_MS)
            self.assertEqual(manifest["features"], [])
            guide = (target / "GUIDE.md").read_text()
            for field in ("`robots`", "`abi`", "`timeout_ms`", "`features`"):
                self.assertIn(field, guide)

    def test_build_updates_manifest_and_embeds_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            source = root / "src" / "wave.c"
            source.write_text("void on_start(void) {}\n")
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(self._base_manifest(robots=["4q", "4P"], timeout_ms=0)))
            (root / "build").mkdir()

            compiled = make_wasm_imports([("env", "display_show_text", 0), ("env", "mpx_http_get", 0)])

            def fake_compile(src, out, cwd):
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(compiled)

            args = SimpleNamespace(
                show_toolchains=False, source=str(source), output=None,
                local=True, validate=False, inspect=False,
            )
            with patch("mpx_tool.commands.move.build._compile_local", fake_compile), redirect_stdout(io.StringIO()):
                cmd_move_build(args)

            saved = json.loads(manifest_path.read_text())
            self.assertEqual(saved["robots"], ["4P", "4Q"])
            self.assertEqual(saved["timeout_ms"], 0)
            self.assertEqual(saved["abi"], sdk_abi_version())
            self.assertEqual(saved["features"], ["display", "network"])
            embedded = read_mpx_metadata((root / "build" / "wave.wasm").read_bytes())
            self.assertEqual(embedded["timeout_ms"], 0)

    def test_build_rejects_invalid_manifest_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            source = root / "src" / "wave.c"
            source.write_text("void on_start(void) {}\n")
            (root / "manifest.json").write_text(json.dumps(self._base_manifest(robots=["4P", "5"])))
            (root / "build").mkdir()

            def fake_compile(src, out, cwd):
                out.write_bytes(b"\0asm\x01\0\0\0")

            args = SimpleNamespace(
                show_toolchains=False, source=str(source), output=None,
                local=True, validate=False, inspect=False,
            )
            with patch("mpx_tool.commands.move.build._compile_local", fake_compile), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    cmd_move_build(args)

    def test_publish_sends_and_embeds_synced_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build").mkdir()
            (root / "src").mkdir()
            (root / "src" / "wave.c").write_text("void on_start(void) {}\n")
            wasm = make_wasm_imports([("env", "display_clear", 0), ("env", "mpx_http_post", 0)])
            (root / "build" / "wave.wasm").write_bytes(wasm)
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(self._base_manifest(timeout_ms=0)))

            client = Mock()
            client.publish.return_value = (201, {"visibility": "public"})
            patches = (
                patch("mpx_tool.commands.publish.read_token", return_value="tok"),
                patch("mpx_tool.commands.publish.get_username_from_token", return_value="alice"),
                patch("mpx_tool.commands.publish.read_state", return_value={}),
                patch("mpx_tool.commands.publish.write_state"),
                patch("mpx_tool.commands.publish.GatewayClient", return_value=client),
            )
            args = SimpleNamespace(
                dir=str(root), force=False, price=None, currency=None, gateway_url=None,
                clear_icon=False, clear_banner=False,
            )
            with patches[0], patches[1], patches[2], patches[3], patches[4], redirect_stdout(io.StringIO()):
                cmd_publish(args)

            sent = client.publish.call_args.kwargs
            sent_manifest = sent["manifest"]
            self.assertEqual(sent_manifest["robots"], ["4", "4P", "4Q"])
            self.assertEqual(sent_manifest["timeout_ms"], 0)
            self.assertEqual(sent_manifest["abi"], sdk_abi_version())
            self.assertEqual(sent_manifest["features"], ["display", "network"])

            shipped_wasm = base64.b64decode(sent["artifact_b64"])
            self.assertEqual(shipped_wasm, (root / "build" / "wave.wasm").read_bytes())
            self.assertEqual(read_mpx_metadata(shipped_wasm)["timeout_ms"], 0)

            on_disk = json.loads(manifest_path.read_text())
            self.assertEqual(on_disk["features"], ["display", "network"])
            self.assertNotIn("username", on_disk)

    def test_inspect_outputs_human_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skill.wasm"
            manifest, _, final_wasm = sync_move_manifest(
                self._base_manifest(timeout_ms=0),
                make_wasm_imports([("env", "music_play", 0), ("env", "mpx_mic_start", 0)]),
            )
            path.write_bytes(final_wasm)

            buf = io.StringIO()
            with redirect_stdout(buf):
                cmd_move_inspect(SimpleNamespace(wasm=str(path), json=False))
            self.assertIn("audio, microphone", buf.getvalue())

            buf = io.StringIO()
            with redirect_stdout(buf):
                cmd_move_inspect(SimpleNamespace(wasm=str(path), json=True))
            report = json.loads(buf.getvalue())
            self.assertEqual(report["features"], ["audio", "microphone"])
            self.assertEqual(report["embedded"]["timeout_ms"], 0)
            self.assertEqual(manifest["features"], report["features"])


if __name__ == "__main__":
    unittest.main()
