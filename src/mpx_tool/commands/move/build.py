"""mpx move build — compile C/WAT/TS sources to WASM.

Compilation runs inside the pinned Docker toolchain image
(``mangdang/mpx-move-toolchain``); the image is auto-pulled on first
use. Without Docker (or with ``--local``) it uses local toolchains:

- C:   WASI_CC / the WASI SDK's clang, else zig from the ``ziglang`` wheel
       (``pip install "mpx-sdk[local]"``: no SDK to install, every OS), else clang
- WAT: wat2wasm, else the ``wasmtime`` wheel
- TS:  AssemblyScript's ``asc`` (``npm install -g assemblyscript``)

``--validate`` / ``--inspect`` use WABT when it is there, else ``wasmtime``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from mpx_tool.config import MOVE_TOOLCHAIN_IMAGE
from mpx_tool.manifest import write_manifest
from mpx_tool.move_manifest import find_move_manifest, sync_move_manifest
from mpx_tool.resources import SKILL_TESTER_URL
from mpx_tool.sdk.docker import DockerError, docker_available, ensure_image, run_image

# ── Local toolchain detection (fallback) ─────────────────────────

def _find_binary(candidates: list[str]) -> str | None:
    for cand in candidates:
        if cand and os.path.isfile(cand):
            return cand
    for cand in candidates:
        resolved = shutil.which(cand or "")
        if resolved:
            return resolved
    return None


def _detect_cc() -> str | None:
    return _find_binary([os.environ.get("WASI_CC", ""), "/opt/wasi-sdk/bin/clang", "clang"])


def _detect_wat2wasm() -> str | None:
    return _find_binary(["/opt/wabt/bin/wat2wasm", "wat2wasm"])


def _detect_asc() -> str | None:
    return _find_binary(["asc"])


def _detect_wasi_sdk() -> str | None:
    """A clang that surely targets wasm32: WASI_CC or the WASI SDK's (a plain
    system clang often has no wasm linker, so it is only the last resort)."""
    return _find_binary([os.environ.get("WASI_CC", ""), "/opt/wasi-sdk/bin/clang"])


def _zig_cc() -> list[str] | None:
    """``python -m ziglang cc``: the C compiler of ``pip install "mpx-sdk[local]"``."""
    if importlib.util.find_spec("ziglang") is None:
        return None
    return [sys.executable, "-m", "ziglang", "cc"]


def _have_wasmtime() -> bool:
    return importlib.util.find_spec("wasmtime") is not None


def detect_all() -> dict[str, str | None]:
    zig = _zig_cc()
    return {
        "wasi": _detect_wasi_sdk(),
        "zig": "python -m ziglang cc" if zig else None,
        "wabt": _detect_wat2wasm(),
        "wasmtime": "python wasmtime" if _have_wasmtime() else None,
        "asc": _detect_asc(),
    }


# What the C skill must look like for the robot (the Docker build's flags):
# no entry point, on_start exported, every host function left as an "env"
# import, a 64 KB stack (2 pages of memory, not zig's default 1 MB).
_ZIG_FLAGS = [
    "--target=wasm32-wasi",
    "-mno-call-indirect-overlong",
    "-Os",
    "-mexec-model=reactor",
    "-Wl,--no-entry",
    "-Wl,--export=on_start",
    "-Wl,--import-symbols",
    "-Wl,-z,stack-size=65536",
]


def _docker_ready() -> bool:
    """Docker on PATH *and* its daemon answering (Docker Desktop may be installed but stopped)."""
    if not docker_available():
        return False
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


# ── CLI parser ───────────────────────────────────────────────────

def add_move_build_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("build", help="Compile a C/WAT/TS source file to .wasm")
    p.add_argument("source", nargs="?", help="Source file (.c, .wat, .ts)")
    p.add_argument("-o", "--output", default=None, help="Output .wasm path (default: build/<name>.wasm)")
    p.add_argument("--validate", action="store_true", help="Run wasm-validate on the output")
    p.add_argument("--inspect", action="store_true", help="Show imports/exports via wasm-objdump")
    p.add_argument("--show-toolchains", action="store_true", help="List detected toolchains and exit")
    p.add_argument(
        "--local",
        action="store_true",
        help="Use local toolchains (pip install \"mpx-sdk[local]\") even when Docker is available",
    )


# ── Build implementation ─────────────────────────────────────────

def _default_build_output(source: Path) -> Path:
    return source.parent.parent / "build" / f"{source.stem}.wasm"


def _rel_path(path: Path, cwd: Path) -> str:
    """Path relative to cwd using POSIX separators, or absolute if outside.

    The result is embedded into container-side paths like ``/work/<rel>``
    and handed to Linux tools (clang/wat2wasm/asc), so it must always use
    forward slashes even on Windows (where ``Path`` uses backslashes).
    """
    try:
        return path.resolve().relative_to(cwd).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _compile_in_docker(source: Path, output: Path, cwd: Path) -> None:
    ensure_image(MOVE_TOOLCHAIN_IMAGE)

    ext = source.suffix.lower()
    rel_src = _rel_path(source, cwd)
    rel_out = _rel_path(output, cwd)
    work_src = f"/work/{rel_src}"
    work_out = f"/work/{rel_out}"

    if ext in (".c", ".cc", ".cpp"):
        args = [
            "--target=wasm32-wasip1",
            "-nostartfiles",
            "-Wl,--no-entry",
            "-Wl,--export=on_start",
            "-Wl,--import-undefined",
        ]
        # Auto-add -I flags for nearby include/ directories
        seen: set[str] = set()
        for candidate in [
            source.parent / "include",
            source.parent.parent / "include",
            cwd / "include",
        ]:
            resolved = candidate.resolve()
            inc = _rel_path(resolved, cwd)
            if resolved.is_dir() and inc not in seen:
                args.append(f"-I/work/{inc}")
                seen.add(inc)
        args += ["-o", work_out, work_src]
        binary = "clang"
    elif ext == ".wat":
        args = [work_src, "-o", work_out]
        binary = "wat2wasm"
    elif ext == ".ts":
        args = [work_src, "--importMemory", "--exportRuntime", "--outFile", work_out]
        binary = "asc"
    else:
        print(f"❌ Unsupported extension '{ext}' — use .c, .cc, .cpp, .wat, or .ts")
        raise SystemExit(1)

    output.parent.mkdir(parents=True, exist_ok=True)
    run_image(MOVE_TOOLCHAIN_IMAGE, [binary, *args], workdir="/work", cwd=str(cwd))


def _run_local(cmd: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stderr or proc.stdout)
    except FileNotFoundError:
        return -1, "command not found"
    except subprocess.TimeoutExpired:
        return -1, "timed out"


def _compile_local(source: Path, output: Path, cwd: Path) -> None:
    ext = source.suffix.lower()
    output.parent.mkdir(parents=True, exist_ok=True)

    if ext in (".c", ".cc", ".cpp"):
        includes: list[str] = []
        for candidate in [source.parent / "include", source.parent.parent / "include", cwd / "include"]:
            if candidate.is_dir() and str(candidate) not in includes:
                includes.extend(["-I", str(candidate)])
        cc = _detect_wasi_sdk()
        zig = None if cc else _zig_cc()
        cc = cc or (None if zig else _find_binary(["clang"]))
        if zig:
            print("  🦎 C compiler: zig (from the ziglang package)")
            cmd = [*zig, *_ZIG_FLAGS, "-o", str(output), *includes, str(source)]
        elif cc:
            cmd = [
                cc,
                "--target=wasm32-wasip1",
                "-nostartfiles",
                "-Wl,--no-entry",
                "-Wl,--export=on_start",
                "-Wl,--import-undefined",
                "-o", str(output),
                *includes,
                str(source),
            ]
        else:
            print("❌ No C compiler for WebAssembly found. The easiest fix (no Docker needed):")
            print('     pip install "mpx-sdk[local]"')
            raise SystemExit(1)
    elif ext == ".wat":
        wat2wasm = _detect_wat2wasm()
        if not wat2wasm:
            if not _have_wasmtime():
                print("❌ No WAT compiler found. The easiest fix (no Docker needed):")
                print('     pip install "mpx-sdk[local]"')
                raise SystemExit(1)
            import wasmtime

            try:
                output.write_bytes(wasmtime.wat2wasm(source.read_text(encoding="utf-8")))
            except Exception as e:  # wasmtime reports the line and column
                print(f"❌ Compilation failed:\n{e}")
                raise SystemExit(1)
            return
        cmd = [wat2wasm, str(source), "-o", str(output)]
    elif ext == ".ts":
        asc = _detect_asc()
        if not asc:
            print("❌ AssemblyScript compiler (asc) not found")
            raise SystemExit(1)
        cmd = [asc, str(source), "--importMemory", "--exportRuntime", "--outFile", str(output)]
    else:
        print(f"❌ Unsupported extension '{ext}' — use .c, .cc, .cpp, .wat, or .ts")
        raise SystemExit(1)

    rc, err = _run_local(cmd)
    if rc != 0:
        print(f"❌ Compilation failed (exit code {rc})")
        if err:
            print(err)
        if ext in (".c", ".cc", ".cpp") and cmd[0] == _find_binary(["clang"]) and not _detect_wasi_sdk():
            print("   This is the system clang, which usually cannot build WebAssembly. Use the")
            print('   no-Docker toolchain instead:  pip install "mpx-sdk[local]"')
        raise SystemExit(1)


def _validate(output: Path, cwd: Path, use_docker: bool) -> None:
    rel_out = f"/work/{_rel_path(output, cwd)}"
    if use_docker:
        ensure_image(MOVE_TOOLCHAIN_IMAGE)
        run_image(MOVE_TOOLCHAIN_IMAGE, ["wasm-validate", rel_out], workdir="/work", cwd=str(cwd))
        print(f"✅ {output.name} is valid")
    else:
        wv = _find_binary(["/opt/wabt/bin/wasm-validate", "wasm-validate"])
        if not wv and _have_wasmtime():
            import wasmtime

            try:
                wasmtime.Module.validate(wasmtime.Engine(), output.read_bytes())
                print(f"✅ {output.name} is valid")
            except Exception as e:
                print(f"❌ {output.name} is INVALID:\n{e}")
            return
        if not wv:
            print("⚠️  wasm-validate not found — skipping validation")
            return
        rc, err = _run_local([wv, str(output)])
        print(f"✅ {output.name} is valid" if rc == 0 else f"❌ {output.name} is INVALID:\n{err}")


def _inspect(output: Path, cwd: Path, use_docker: bool) -> None:
    rel_out = f"/work/{_rel_path(output, cwd)}"
    if use_docker:
        ensure_image(MOVE_TOOLCHAIN_IMAGE)
        run_image(MOVE_TOOLCHAIN_IMAGE, ["wasm-objdump", "-x", rel_out], workdir="/work", cwd=str(cwd))
    else:
        wod = _find_binary(["/opt/wabt/bin/wasm-objdump", "wasm-objdump"])
        if not wod and _have_wasmtime():
            print(f"🔍 {output.name} imports/exports:\n" + "\n".join(describe_module(output)))
            return
        if not wod:
            print("⚠️  wasm-objdump not found")
            return
        rc, out = _run_local([wod, "-x", str(output)])
        if rc == 0:
            lines: list[str] = []
            capture = False
            for line in out.splitlines():
                if line.startswith("Import"):
                    capture = True
                if line.startswith("Custom"):
                    capture = False
                if capture:
                    lines.append(line)
            print(f"🔍 {output.name} imports/exports:\n" + "\n".join(lines))


def describe_module(path: Path) -> list[str]:
    """The module's imports and exports with their types (wasmtime), e.g.
    ``import env.print : (i32, i32) -> i32``."""
    import wasmtime

    def sig(t) -> str:
        if isinstance(t, wasmtime.FuncType):
            params = ", ".join(str(p) for p in t.params)
            results = ", ".join(str(r) for r in t.results) or "nil"
            return f"({params}) -> {results}"
        if isinstance(t, wasmtime.MemoryType):
            return f"memory, {t.limits.min} page(s) of 64 KB"
        return type(t).__name__

    module = wasmtime.Module(wasmtime.Engine(), path.read_bytes())
    lines = [f"  import {i.module}.{i.name} : {sig(i.type)}" for i in module.imports]
    lines += [f"  export {e.name} : {sig(e.type)}" for e in module.exports]
    return lines


def _check_header(source: Path, cwd: Path) -> None:
    """Warn when the project's include/mpx_host.h is not the one this mpx ships.

    `mpx move init` copies the header into the project, and the build compiles
    against that copy. After an mpx upgrade (a new host ABI), an old copy gives
    a binary the firmware cannot link (docs/move/ROBOT.md)."""
    if source.suffix.lower() not in (".c", ".cc", ".cpp"):
        return
    import importlib.resources

    bundled = importlib.resources.files("mpx_tool.commands.resource.move") / "mpx_host.h"
    for inc in (source.parent / "include", source.parent.parent / "include", cwd / "include"):
        header = inc / "mpx_host.h"
        if header.is_file():
            if header.read_bytes().replace(b"\r\n", b"\n") != bundled.read_bytes().replace(b"\r\n", b"\n"):
                print(f"  ⚠️  {header} differs from the header of this mpx {_mpx_version()}.")
                print(f"     After upgrading mpx, copy the new one over it and rebuild:\n     {bundled}")
            return


def _mpx_version() -> str:
    from mpx_tool import __version__

    return __version__


def cmd_move_build(args: argparse.Namespace) -> None:
    if args.show_toolchains:
        print("🔧 Toolchains:")
        tcs = detect_all()
        for key, label in [("wasi", "WASI SDK"), ("zig", "zig (C)"), ("wabt", "WABT"),
                           ("wasmtime", "wasmtime (WAT)"), ("asc", "AssemblyScript")]:
            bin_path = tcs.get(key)
            print(f"  {f'{label}:':<16s} {'✅ ' + bin_path if bin_path else '❌ not found'}")
        print(f"\n  Docker image: {MOVE_TOOLCHAIN_IMAGE}")
        return

    if not args.source:
        print("❌ No source file specified")
        return

    source = Path(args.source)
    if not source.exists():
        print(f"❌ Source file not found: {source}")
        return

    output = Path(args.output) if args.output else _default_build_output(source)
    cwd = Path.cwd()
    _check_header(source, cwd)

    use_docker = (not args.local) and _docker_ready()
    if use_docker:
        print(f"  🔨 Building in Docker image: {MOVE_TOOLCHAIN_IMAGE}")
    elif args.local:
        print("  🖥️  Building with local toolchains (--local)")
    elif docker_available():
        print("  ℹ️  Docker is installed but not running — building with local toolchains.")
    else:
        print("  🖥️  No Docker — building with local toolchains.")

    try:
        if use_docker:
            _compile_in_docker(source, output, cwd)
        else:
            _compile_local(source, output, cwd)
    except SystemExit:
        raise
    except DockerError as e:
        # Compiler diagnostics (if any) were already streamed to the terminal;
        # surface a clean failure instead of a traceback.
        print(f"❌ Build failed: {e}")
        raise SystemExit(1)
    except Exception as e:  # pragma: no cover — defensive
        print(f"❌ Build failed: {e}")
        raise SystemExit(1)

    print(f"✅ Compiled {source.name} → {output}")
    try:
        _sync_artifact_metadata(source, output)
    except (ValueError, OSError) as e:
        print(f"❌ Manifest/metadata sync failed: {e}", file=sys.stderr)
        raise SystemExit(1)

    size_kb = output.stat().st_size / 1024
    print(f"   📦 Size: {size_kb:.1f} KB")

    if args.validate:
        _validate(output, cwd, use_docker)
    if args.inspect:
        _inspect(output, cwd, use_docker)

    print(f"   🧪 Move skill tester: {SKILL_TESTER_URL}")


def _sync_artifact_metadata(source: Path, output: Path) -> None:
    """Refresh manifest compatibility/feature fields and embed ``"mpx"`` metadata."""
    wasm = output.read_bytes()
    manifest_path = find_move_manifest([output.parent, source.parent])
    manifest: dict = {}
    if manifest_path is not None:
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid {manifest_path}: {e}") from e
        if not isinstance(loaded, dict):
            raise ValueError(f"Invalid {manifest_path}: expected a JSON object")
        manifest = loaded

    updated, analysis, new_wasm = sync_move_manifest(manifest, wasm)
    if new_wasm != wasm:
        output.write_bytes(new_wasm)
    if manifest_path is not None and updated != manifest:
        write_manifest(manifest_path, updated)

    timeout_label = "unlimited" if updated["timeout_ms"] == 0 else f"{updated['timeout_ms']} ms"
    features_label = ", ".join(analysis.features) if analysis.features else "none (core runtime only)"
    print(f"   🤖 Robots: {', '.join(updated['robots'])} · ABI: v{updated['abi']} · Timeout: {timeout_label}")
    print(f"   🧩 Features: {features_label}")
    if analysis.unknown_host_imports:
        print(f"   ⚠️  Unknown env host imports: {', '.join(analysis.unknown_host_imports)}")
    if analysis.external_imports:
        print(f"   ⚠️  Non-host imports (check firmware WASI support): {', '.join(analysis.external_imports)}")
