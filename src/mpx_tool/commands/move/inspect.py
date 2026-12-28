"""mpx move inspect — inspect host imports, features and embedded metadata."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from mpx_tool.move_manifest import (
    analyze_wasm,
    read_mpx_metadata,
    sdk_abi_version,
)


def add_move_inspect_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "inspect",
        help="Auto-detect features, ABI floor and embedded metadata from a .wasm file",
    )
    p.add_argument("wasm", help="Path to a compiled .wasm skill")
    p.add_argument("--json", action="store_true", help="Print machine-readable JSON")


def cmd_move_inspect(args: argparse.Namespace) -> None:
    wasm_path = Path(args.wasm)
    if not wasm_path.is_file():
        print(f"❌ File not found: {wasm_path}", file=sys.stderr)
        raise SystemExit(1)

    data = wasm_path.read_bytes()
    try:
        analysis = analyze_wasm(data)
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        raise SystemExit(1)

    embedded = read_mpx_metadata(data)
    sdk_abi = sdk_abi_version()

    if args.json:
        report = {
            "path": str(wasm_path),
            "size_bytes": len(data),
            "sdk_abi": sdk_abi,
            "min_abi": analysis.min_abi,
            "features": analysis.features,
            "feature_functions": analysis.feature_functions,
            "host_imports": analysis.host_imports,
            "unknown_host_imports": analysis.unknown_host_imports,
            "other_env_imports": analysis.other_env_imports,
            "external_imports": analysis.external_imports,
            "embedded": embedded,
        }
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return

    print(f"🔍 {wasm_path} ({len(data) / 1024:.1f} KB)")
    print(f"   ABI: minimum required by imports v{analysis.min_abi} · current SDK host ABI v{sdk_abi}")
    features = ", ".join(analysis.features) if analysis.features else "none (core runtime only)"
    print(f"   Features ({len(analysis.features)}): {features}")
    for feat, funcs in analysis.feature_functions.items():
        print(f"     {feat}: {', '.join(funcs)}")
    print(f"   Host imports ({len(analysis.host_imports)}): {', '.join(analysis.host_imports) or '-'}")
    if analysis.unknown_host_imports:
        print(f"   ⚠️  Unknown env host imports: {', '.join(analysis.unknown_host_imports)}")
    if analysis.other_env_imports:
        print(f"   Other env imports: {', '.join(analysis.other_env_imports)}")
    if analysis.external_imports:
        print(f"   ⚠️  External imports: {', '.join(analysis.external_imports)}")
    if embedded is not None:
        print(f"   Embedded \"mpx\" metadata: {json.dumps(embedded, ensure_ascii=False)}")
    else:
        print('   Embedded "mpx" metadata: none (run mpx move build to embed)')
