"""Shared publish command for WASM (move), RL and AWA (web) skills.

The skill family is detected from the project's ``manifest.json``
(``skill_type``), and the artifact is found accordingly:

  - ``skill_type: WASM``  → ``build/*.wasm`` (or ``src/*.wasm``)
  - ``skill_type: RL``    → the manifest's relative ``artifact`` (.mpxp)
  - ``skill_type: AWA``   → ``skill.js`` (JavaScript artifact)
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

from mpx_tool.currency import parse_price_minor
from mpx_tool.manifest import parse_semver, write_manifest
from mpx_tool.move_manifest import sync_move_manifest
from mpx_tool.media import MEDIA_KINDS, discover_media, prepare_media
from mpx_tool.resources import DEVELOPER_PORTAL_URL, SKILL_TESTER_URL
from mpx_tool.rl import PolicyValidationError, inspect_policy
from mpx_tool.storefront import normalise_manifest_metadata
from mpx_tool.sdk.auth import (
    get_username_from_token,
    read_state,
    read_token,
    write_state,
)
from mpx_tool.sdk.gateway import GatewayClient, GatewayError

_WASM_TYPES = {"WASM"}
_MAX_WASM_BYTES = 256 * 1024


def add_publish_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "publish",
        help="Publish a skill to the marketplace",
        epilog=(
            f"Developer portal: {DEVELOPER_PORTAL_URL}\n"
            f"Move skill tester: {SKILL_TESTER_URL}"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "dir",
        nargs="?",
        default=".",
        help="Skill directory (default: current directory)",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Skip the skill-identity lock check",
    )
    p.add_argument(
        "--price",
        default=None,
        help="Listing price in major units, for example 4.99 (default for new skills: free)",
    )
    p.add_argument(
        "--currency",
        default=None,
        help="Provider-supported ISO 4217 currency for --price (default: USD)",
    )
    p.add_argument(
        "--clear-icon",
        action="store_true",
        help="Remove the current storefront icon without uploading a replacement",
    )
    p.add_argument(
        "--clear-banner",
        action="store_true",
        help="Remove the current promotional banner without uploading a replacement",
    )


# ── Semver helpers ──────────────────────────────────────────────

_parse_semver = parse_semver  # kept for backward-compatible imports


def _confirm_media_warnings() -> bool:
    """Confirm warned-about artwork; never bypass confirmation on input EOF."""
    while True:
        try:
            response = input("Proceed? (Y/n) ").strip().lower()
        except EOFError:
            print(
                "\n❌ Media confirmation is required. Run interactively or adjust the images.",
                file=sys.stderr,
            )
            raise SystemExit(1) from None
        if response in {"", "y", "yes"}:
            return True
        if response in {"n", "no"}:
            return False
        print("Please enter 'y' or 'n'.")


def _prompt_semver_bump(current_version: str) -> str | None:
    parsed = _parse_semver(current_version)
    if parsed is None:
        print(f"⚠️  Cannot parse version '{current_version}' for auto-bump")
        return None
    major, minor, patch = parsed

    print(f"   Current remote version: {current_version}")
    print("   Choose bump:")
    print(f"     1) patch  → {major}.{minor}.{patch + 1}")
    print(f"     2) minor  → {major}.{minor + 1}.0")
    print(f"     3) major  → {major + 1}.0.0")
    print("     4) cancel")

    choice = input("   Select [1-4]: ").strip()
    if choice == "1":
        return f"{major}.{minor}.{patch + 1}"
    if choice == "2":
        return f"{major}.{minor + 1}.0"
    if choice == "3":
        return f"{major + 1}.0.0"
    return None


# ── Family detection / artifact discovery ────────────────────────

def _infer_source_language(skill_dir: Path) -> str:
    src_dir = skill_dir / "src"
    if src_dir.is_dir():
        for f in sorted(src_dir.iterdir()):
            if f.suffix == ".c":
                return "c"
            if f.suffix == ".wat":
                return "wat"
            if f.suffix == ".ts":
                return "ts"
    return "c"


def _find_wasm(skill_dir: Path) -> Path | None:
    build_dir = skill_dir / "build"
    if build_dir.is_dir():
        wasm_files = list(build_dir.glob("*.wasm"))
        if wasm_files:
            return wasm_files[0]
    src_dir = skill_dir / "src"
    if src_dir.is_dir():
        wasm_files = list(src_dir.glob("*.wasm"))
        if wasm_files:
            return wasm_files[0]
    return None


def _find_rl_policy(skill_dir: Path, declared: object) -> tuple[Path, str]:
    """Resolve a policy inside the project and return its portable path."""
    if declared is not None:
        if not isinstance(declared, str) or not declared.strip():
            raise ValueError("RL manifest field 'artifact' must be a non-empty relative path.")
        candidate = Path(declared)
        if candidate.is_absolute():
            raise ValueError("RL manifest field 'artifact' must be relative to the skill directory.")
        policy_path = (skill_dir / candidate).resolve()
        try:
            relative = policy_path.relative_to(skill_dir)
        except ValueError:
            raise ValueError("RL policy artifact must be inside the skill directory.") from None
        if not policy_path.is_file():
            raise ValueError(f"RL policy artifact not found: {policy_path}")
        return policy_path, relative.as_posix()

    candidates = sorted((skill_dir / "build").glob("*.mpxp")) + sorted(skill_dir.glob("*.mpxp"))
    if not candidates:
        raise ValueError(
            "No .mpxp policy found in build/ or the skill directory. "
            "Run 'mpx rl export' and 'mpx rl manifest' first."
        )
    if len(candidates) > 1:
        raise ValueError("Several .mpxp policies found; set 'artifact' in manifest.json.")
    policy_path = candidates[0].resolve()
    return policy_path, policy_path.relative_to(skill_dir).as_posix()


# ── Main flow ────────────────────────────────────────────────────

def cmd_publish(args: argparse.Namespace) -> None:
    token = read_token()
    if not token:
        print("❌ Not logged in. Run 'mpx login' first.", file=sys.stderr)
        sys.exit(1)

    username = get_username_from_token(token)
    if not username:
        print("❌ Invalid token. Run 'mpx login' again.", file=sys.stderr)
        sys.exit(1)

    skill_dir = Path(args.dir).resolve()
    if not skill_dir.is_dir():
        print(f"❌ Directory not found: {skill_dir}", file=sys.stderr)
        sys.exit(1)

    manifest_path = skill_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"❌ No manifest.json found in {skill_dir}", file=sys.stderr)
        print("   Run 'mpx move init', 'mpx rl manifest <policy.mpxp>' or 'mpx web init' first.")
        sys.exit(1)

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"❌ Invalid manifest.json: {e}", file=sys.stderr)
        sys.exit(1)

    price_minor: int | None = None
    currency: str | None = None
    try:
        if args.price is not None:
            price_minor, currency = parse_price_minor(args.price, args.currency or "USD")
        elif args.currency is not None:
            raise ValueError("'--currency' requires '--price'.")

        manifest = normalise_manifest_metadata(manifest)
    except ValueError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)

    slug = manifest.get("slug") or manifest.get("domain") or skill_dir.name
    title = manifest.get("title", slug)
    version = str(manifest.get("version", "1.0.0")).strip()
    if _parse_semver(version) is None:
        print(f'❌ Invalid version "{version}". Must be semver (X.Y.Z).', file=sys.stderr)
        sys.exit(1)

    skill_type = str(manifest.get("skill_type", "AWA")).upper()

    # ── Resolve artifact per family ──────────────────────────────
    if skill_type in _WASM_TYPES:
        wasm_path = _find_wasm(skill_dir)
        if not wasm_path:
            print("❌ No .wasm file found in build/ or src/.", file=sys.stderr)
            print("   Run 'mpx move build' first.", file=sys.stderr)
            sys.exit(1)
        wasm_bytes = wasm_path.read_bytes()
        if not wasm_bytes:
            print("❌ WASM file is empty", file=sys.stderr)
            sys.exit(1)

        try:
            manifest, analysis, wasm_bytes = sync_move_manifest(manifest, wasm_bytes)
        except ValueError as e:
            print(f"❌ {e}", file=sys.stderr)
            sys.exit(1)
        wasm_path.write_bytes(wasm_bytes)

        wasm_size = len(wasm_bytes)
        if wasm_size > _MAX_WASM_BYTES:
            print(f"❌ WASM file too large ({wasm_size} bytes, max 256 KB)", file=sys.stderr)
            sys.exit(1)

        write_manifest(manifest_path, manifest)
        for unknown in analysis.unknown_host_imports:
            print(f"⚠️  Unknown env host import: {unknown}")

        source_language = _infer_source_language(skill_dir)
        artifact_b64 = base64.b64encode(wasm_bytes).decode("ascii")
        manifest["skill_type"] = "WASM"
        manifest["source_language"] = source_language
        manifest["username"] = username
        print(f"📦 WASM skill — {wasm_path} ({wasm_size / 1024:.1f} KB)")
        print(f"   Robots: {', '.join(manifest['robots'])} · ABI: v{manifest['abi']} · Timeout: {manifest['timeout_ms']} ms")
        print(f"   Features: {', '.join(manifest['features']) or 'none'}")
    elif skill_type == "RL":
        try:
            policy_path, artifact = _find_rl_policy(skill_dir, manifest.get("artifact"))
            policy = inspect_policy(policy_path)
            policy_data = policy_path.read_bytes()
            if (
                len(policy_data) != policy["size_bytes"]
                or hashlib.sha256(policy_data).hexdigest() != policy["sha256"]
            ):
                raise ValueError("RL policy changed while it was being prepared; try again.")
        except (OSError, PolicyValidationError, ValueError) as e:
            print(f"❌ {e}", file=sys.stderr)
            sys.exit(1)

        source_language = "mpxp"
        artifact_b64 = base64.b64encode(policy_data).decode("ascii")
        # The binary is authoritative: stale hand-edited compatibility or
        # digest metadata must never be sent to the marketplace.
        manifest.update({
            "skill_type": "RL",
            "source_language": source_language,
            "artifact": artifact,
            "robot": policy["robot"],
            "policy_name": policy["name"],
            "policy_kind": policy["kind"],
            "policy_format_version": policy["format_version"],
            "artifact_sha256": policy["sha256"],
            "artifact_size_bytes": policy["size_bytes"],
        })
        print(
            f"📦 RL {policy['kind']} policy — {policy_path} "
            f"({policy['size_bytes']} bytes, {policy['robot']})"
        )
    elif skill_type in {"AWA", "CAPABILITY"}:
        skill_path = skill_dir / "skill.js"
        if not skill_path.exists():
            print(f"❌ {skill_path} not found.", file=sys.stderr)
            sys.exit(1)

        source_language = "javascript"
        artifact_b64 = base64.b64encode(skill_path.read_bytes()).decode("ascii")
        manifest["skill_type"] = skill_type
        manifest["source_language"] = source_language
        print(f"📦 {skill_type} skill — {skill_path} ({skill_path.stat().st_size} bytes)")
    else:
        print(
            f"❌ Unsupported skill_type \"{manifest.get('skill_type')}\" in manifest.json. "
            "Supported: AWA, CAPABILITY, RL, WASM.",
            file=sys.stderr,
        )
        sys.exit(1)

    skill_id = f"{username}~{slug}"

    # ── Identity lock (slug ↔ skill_type) ────────────────────────
    state = read_state()
    if not args.force:
        locked = state.get(skill_id)
        if locked and locked.get("skill_type") != skill_type:
            print(
                f"❌ Skill identity '{skill_id}' was first published as "
                f"type '{locked.get('skill_type')}'. Pick a different slug.",
                file=sys.stderr,
            )
            sys.exit(1)

    # ── Storefront media ────────────────────────────────────────
    clear_media = {
        "icon": bool(getattr(args, "clear_icon", False)),
        "banner": bool(getattr(args, "clear_banner", False)),
    }
    try:
        local_media = discover_media(skill_dir)
        for kind in MEDIA_KINDS:
            if kind in local_media and clear_media[kind]:
                raise ValueError(f"Local {kind} media conflicts with '--clear-{kind}'.")
        prepared_media, media_warning_messages = prepare_media(local_media)
    except (OSError, ValueError) as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)

    for warning in media_warning_messages:
        print(f"⚠️  {warning}")
    if media_warning_messages and not _confirm_media_warnings():
        print("Publish cancelled. Update the images in 'media/' and try again.")
        return
    media_payload = {kind: item.payload() for kind, item in prepared_media.items()}

    # Keep source metadata separate: transient upload state and generated CDN
    # URLs must never leak into manifest.json during semver-conflict retries.
    publish_manifest = manifest.copy()
    for kind in MEDIA_KINDS:
        url_field = f"{kind}_url"
        if kind in prepared_media:
            publish_manifest.pop(url_field, None)
        elif clear_media[kind]:
            publish_manifest[url_field] = ""

    # ── Publish ──────────────────────────────────────────────────
    client = GatewayClient(gateway_url=getattr(args, "gateway_url", None))
    print(f"📤 Publishing '{title}' ({skill_id}) v{version}...")

    def _do_publish(ver: str) -> tuple[int, dict]:
        return client.publish(
            skill_id=skill_id,
            title=title,
            version=ver,
            artifact_b64=artifact_b64,
            manifest=publish_manifest,
            token=token,
            skill_type=skill_type,
            source_language=source_language,
            price_minor=price_minor,
            currency=currency,
            media=media_payload or None,
            clear_media=clear_media if any(clear_media.values()) else None,
        )

    try:
        status, body = _do_publish(version)
    except GatewayError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)

    while status == 409:
        current_remote = body.get("current_version", body.get("version", "?"))
        print(f"⚠️  Version conflict: v{version} already exists (remote: v{current_remote})")
        new_version = _prompt_semver_bump(current_remote)
        if new_version is None:
            print("Cancelled.")
            return

        manifest["version"] = new_version
        publish_manifest["version"] = new_version
        write_manifest(manifest_path, manifest)
        print(f"   Updated manifest.json version to {new_version}")
        version = new_version
        try:
            status, body = _do_publish(version)
        except GatewayError as e:
            print(f"❌ {e}", file=sys.stderr)
            sys.exit(1)

    if status in (200, 201):
        print(f"✅ Published '{title}' v{version}")
        if "message" in body:
            print(f"   {body['message']}")
        if "path" in body:
            print(f"   📍 {body['path']}")
        for field, label in (("icon_url", "Icon"), ("banner_url", "Banner")):
            if body.get(field):
                print(f"   🖼️  {label}: {body[field]}")
        if body.get("visibility") == "hidden":
            print(f"   🔒 Hidden from the store. Make public with: mpx visibility {skill_id} public")
        print(f"   Developer portal: {DEVELOPER_PORTAL_URL}")
        if skill_type in _WASM_TYPES:
            print(f"   Move skill tester: {SKILL_TESTER_URL}")
        state[skill_id] = {
            "skill_type": skill_type,
            "dir": str(skill_dir),
            "slug": slug,
        }
        write_state(state)
    else:
        error_msg = body.get("error", body.get("message", str(body))) if isinstance(body, dict) else str(body)
        print(f"❌ Publish failed (HTTP {status}): {error_msg}", file=sys.stderr)
        sys.exit(1)
