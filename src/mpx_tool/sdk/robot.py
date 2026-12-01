"""HTTP client for the MPX-Dog robot (move family)."""

from __future__ import annotations

import json
import os
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from mpx_tool.config import DEFAULT_ROBOT_HOST, DEFAULT_ROBOT_PORT


class RobotError(Exception):
    """Raised when the robot returns a non-OK response."""


# The robot keeps this much storage free for its file system (firmware fs::RESERVE_BYTES): a file must fit beside it.
STORAGE_RESERVE_BYTES = 32 * 1024


def health_warnings(h: dict[str, Any] | None) -> list[str]:
    """The robot's health warnings (GET /v1/system/health), as sentences for a person."""
    if not h:
        return []
    kb = lambda key: int(h.get(key) or 0) // 1024  # noqa: E731
    out = []
    warns = h.get("warnings") or []
    if "storage_full" in warns:
        out.append(f"Storage FULL on the robot ({kb('storage_free')} KB free): uploads and saves are refused. "
                   "Delete skills, GIFs or Lua scripts in the app (or mpx move delete <skill>).")
    elif "storage_low" in warns:
        out.append(f"Storage almost full on the robot: {kb('storage_free')} KB free of {kb('storage_total')} KB.")
    if "ram_low" in warns:
        out.append(f"Robot RAM low: {kb('ram_free')} KB free (lowest {kb('ram_min_free')} KB since boot). "
                   "Restart the robot if it misbehaves.")
    return out


def health_line(h: dict[str, Any] | None) -> str:
    """One line: storage used and free, RAM free (what is known)."""
    if not h or not h.get("storage_total"):
        return "unknown (this firmware does not report it)"
    total, used = int(h["storage_total"]), int(h.get("storage_used") or 0)
    line = (f"storage {used / 1048576:.1f} of {total / 1048576:.1f} MB used ({h.get('storage_used_pct', 0)}%), "
            f"{int(h.get('storage_free') or 0) // 1024} KB free")
    if h.get("ram_free"):
        line += f"; RAM {int(h['ram_free']) // 1024} KB free (lowest {int(h.get('ram_min_free') or 0) // 1024} KB)"
    return line


def _http_error_text(e: HTTPError) -> str:
    """The robot's own reason for an HTTP error, when its body carries one."""
    try:
        body = e.read().decode("utf-8", errors="replace")
    except Exception:  # pragma: no cover - a closed socket
        body = ""
    try:
        parsed = json.loads(body)
        if isinstance(parsed, dict) and parsed.get("error"):
            return f"{parsed['error']} (HTTP {e.code})"
    except json.JSONDecodeError:
        pass
    return f"HTTP {e.code}: {body.strip()[:200] or e.reason}"


class RobotClient:
    """HTTP client for the MPX-Dog robot's REST API."""

    def __init__(self, host: str = DEFAULT_ROBOT_HOST, port: int = DEFAULT_ROBOT_PORT) -> None:
        self.host = host
        self.port = port
        self._base = f"http://{host}:{port}"

    def _url(self, path: str) -> str:
        return urljoin(self._base, path)

    def _request(
        self,
        method: str,
        path: str,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        timeout: float = 15,
    ) -> Any:
        url = self._url(path)
        req = Request(url, data=data, method=method)
        if headers:
            for k, v in headers.items():
                req.add_header(k, v)
        try:
            with urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8")
                if resp.status == 200 and body:
                    return json.loads(body)
                return {"ok": resp.status == 200}
        except HTTPError as e:
            # The robot explains a refusal in the body ({"ok":false,"error":"..."}): say that, not "HTTP 409".
            raise RobotError(_http_error_text(e)) from e
        except URLError as e:
            raise RobotError(f"Connection to {self.host}:{self.port} failed: {e}") from e
        except json.JSONDecodeError as e:
            raise RobotError(f"Invalid JSON from robot: {e}") from e

    def _request_text(self, path: str, timeout: float = 30) -> str:
        """GET a non-JSON resource (a CSV log)."""
        try:
            with urlopen(Request(self._url(path), method="GET"), timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except HTTPError as e:
            raise RobotError(_http_error_text(e)) from e
        except URLError as e:
            raise RobotError(f"Connection to {self.host}:{self.port} failed: {e}") from e

    # ── Skills API ───────────────────────────────────────────────

    def list_skills(self) -> list[dict[str, Any]]:
        """List all .wasm skills installed on the robot."""
        result = self._request("GET", "/v1/skills/list")
        if isinstance(result, list):
            return result
        if isinstance(result, dict) and "skills" in result:
            return list(result["skills"])
        return []

    def upload_skill(self, wasm_path: str) -> dict[str, Any]:
        """Upload a .wasm file to the robot (raw binary body)."""
        filename = os.path.basename(wasm_path)
        if not filename.endswith(".wasm"):
            print("⚠️  Warning: file does not end with .wasm", file=sys.stderr)

        with open(wasm_path, "rb") as f:
            data = f.read()

        if len(data) == 0:
            raise RobotError("Empty file — nothing to upload")
        if len(data) > 256 * 1024:
            raise RobotError(f"File too large ({len(data)} bytes) — max is 256 KB")

        headers = {"Content-Type": "application/octet-stream"}
        return self._request("POST", f"/v1/skills/upload?name={filename}", data=data, headers=headers)

    def run_skill(self, skill_name: str) -> dict[str, Any]:
        """Execute a skill by filename on the robot."""
        payload = json.dumps({"skill": skill_name}, separators=(",", ":")).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        return self._request("POST", "/v1/skills/run", data=payload, headers=headers)

    # ── File system API ──────────────────────────────────────────

    def list_files(self) -> list[dict[str, Any]]:
        """List all files on the robot's LittleFS."""
        result = self._request("GET", "/v1/fs/list")
        if isinstance(result, list):
            return result
        if isinstance(result, dict) and "files" in result:
            return list(result["files"])
        return []

    def fs_info(self) -> dict[str, Any]:
        return self._request("GET", "/v1/fs/info")

    def health(self) -> dict[str, Any] | None:
        """Storage, RAM and the warnings (GET /v1/system/health). Firmware without that route: the storage from
        /v1/fs/info. None when neither answers."""
        try:
            h = self._request("GET", "/v1/system/health", timeout=5)
            if isinstance(h, dict) and "storage_total" in h:
                return h
        except RobotError:
            pass
        try:
            fi = self.fs_info()
        except RobotError:
            return None
        total, used = int(fi.get("total") or 0), int(fi.get("used") or 0)
        if total <= 0:
            return None
        free = max(0, total - used)
        warn = fi.get("warning")
        if warn is None and "warning" not in fi:   # an older firmware: the same limits as the robot's
            warn = ("storage_full" if free < 256 * 1024 else
                    "storage_low" if free < 1024 * 1024 or used * 100 >= 90 * total else None)
        return {"valid": True, "storage_total": total, "storage_used": used, "storage_free": free,
                "storage_used_pct": round(used * 100 / total), "warnings": [warn] if warn else []}

    def storage_free(self) -> int | None:
        """Free bytes on the robot's storage, None when unknown."""
        h = self.health()
        return int(h["storage_free"]) if h and "storage_free" in h else None

    def delete_file(self, path: str) -> dict[str, Any]:
        """Delete a file from the robot's LittleFS."""
        payload = json.dumps({"path": path}, separators=(",", ":")).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        return self._request("POST", "/v1/fs/delete", data=payload, headers=headers)

    # ── RL policies (/v1/policy: the walk policy running on the robot's ESP32) ──

    def policy_status(self) -> dict[str, Any]:
        """State of the RL runner: loaded policy, its robot, the built-ins, the last run."""
        return self._request("GET", "/v1/policy")

    def policy_action(self, action: str, timeout: float = 30, **fields: Any) -> dict[str, Any]:
        """POST /v1/policy {"action": ..., **fields}: run, cmd, keepalive, stop, policy, getup ..."""
        payload = json.dumps({"action": action, **fields}, separators=(",", ":")).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        return self._request("POST", "/v1/policy", data=payload, headers=headers, timeout=timeout)

    def upload_policy(self, mpxp_path: str) -> dict[str, Any]:
        """Upload a walk policy (.mpxp); the robot saves it and loads it as "custom"."""
        with open(mpxp_path, "rb") as f:
            data = f.read()
        if len(data) < 64 or data[:4] != b"MPXP":
            raise RobotError(f"{os.path.basename(mpxp_path)} is not a .mpxp policy file (make one with: mpx rl export)")
        if len(data) > 2 * 1024 * 1024:
            raise RobotError(f"Policy too large ({len(data)} bytes) — max is 2 MB")
        headers = {"Content-Type": "application/octet-stream"}
        # Saving ~400 KB to flash, then the self-test: give it time.
        return self._request("POST", "/v1/policy/upload", data=data, headers=headers, timeout=120)

    def policy_log(self) -> str:
        """The last run's log, one CSV line per 20 ms policy step."""
        return self._request_text("/v1/policy/log")

    # ── Robot status ─────────────────────────────────────────────

    def get_status(self) -> dict[str, Any]:
        return self._request("GET", "/v1/robot/status")

    def __repr__(self) -> str:
        return f"RobotClient(host={self.host!r}, port={self.port})"
