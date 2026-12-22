"""Unified token/state file management (Decision #3).

Stores:
  - JWT session token at ``~/.mpx-token`` (mode ``0o600``)
  - Publish state at ``~/.mpx-state.json``
"""

from __future__ import annotations

import base64
import json
import stat

from mpx_tool.config import STATE_FILE, TOKEN_FILE

# ── Token operations ─────────────────────────────────────────────

def read_token() -> str | None:
    """Return the stored JWT, or None when absent or unreadable."""
    if not TOKEN_FILE.exists():
        return None
    try:
        token = TOKEN_FILE.read_text().strip()
        return token if token else None
    except OSError:
        return None


def write_token(token: str) -> None:
    """Write the JWT to ``~/.mpx-token`` with mode ``0o600``."""
    TOKEN_FILE.write_text(token.strip() + "\n")
    TOKEN_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)


def clear_token() -> None:
    """Remove the unified token file."""
    if TOKEN_FILE.exists():
        TOKEN_FILE.unlink()


def get_username_from_token(token: str) -> str | None:
    """Decode the ``username`` claim from a JWT payload (no signature check)."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        payload_b64 = parts[1]
        padding = 4 - len(payload_b64) % 4
        if padding != 4:
            payload_b64 += "=" * padding
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
        return payload.get("username")
    except Exception:
        return None


# ── State operations ─────────────────────────────────────────────

def read_state() -> dict:
    """Read ``~/.mpx-state.json`` ({} if absent or malformed)."""
    if not STATE_FILE.exists():
        return {}
    try:
        data = json.loads(STATE_FILE.read_text())
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def write_state(state: dict) -> None:
    """Write the unified state file."""
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n")
