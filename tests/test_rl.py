"""mpx rl: the policy helpers and the robot commands against a fake robot."""

import io
import json
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from mpx_tool.commands import rl as rl_cmd
from mpx_tool.rl import ExportError, bundled_mount, default_name, detect_robot, export_policy, find_contract
from mpx_tool.sdk.robot import RobotClient, RobotError


class FakeRobot(BaseHTTPRequestHandler):
    """The firmware's /v1/policy routes, just enough to drive a run."""

    state = {}

    def log_message(self, *args):  # keep the test output clean
        pass

    def _json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _status(self, error=None):
        s = FakeRobot.state
        return {"ok": error is None, **({"error": error} if error else {}), "state": s["phase"], "phase": s["phase"],
                "active": s["phase"] != "idle", "loaded": True, "name": s["name"], "robot": s["robot"],
                "this_robot": "sku2", "builtin": s["builtin"], "builtins": s["builtins"],
                "last_stop": s.get("last_stop", ""), "steps": s.get("steps", 0)}

    def do_GET(self):
        if self.path == "/v1/policy":
            return self._json(200, self._status())
        if self.path == "/v1/policy/log":
            body = b"t,step\n0,1\n0.02,2\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        self._json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        s = FakeRobot.state
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/v1/policy/upload":
            if body[:4] != b"MPXP":
                return self._json(400, self._status("not a .mpxp policy file"))
            s.update(name="walker_sku2", builtin="custom", builtins=["walk", "custom"], uploaded=len(body))
            return self._json(200, self._status())
        req = json.loads(body)
        s.setdefault("actions", []).append(req["action"])
        if req["action"] == "run":
            s["phase"], s["cmds"] = "running", 0
        elif req["action"] == "cmd":
            s["cmds"] = s.get("cmds", 0) + 1
            if s["cmds"] >= 3:   # the run ends by itself after a few keepalives
                s.update(phase="idle", last_stop="time up", steps=150)
        elif req["action"] == "stop":
            s["phase"] = "idle"
        elif req["action"] == "policy" and req.get("name") not in s["builtins"]:
            return self._json(409, self._status(f"no built-in policy '{req.get('name')}'"))
        self._json(200, self._status())


class RobotCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeRobot)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        FakeRobot.state = {"phase": "idle", "name": "sku2_recovery_walker", "robot": "sku2",
                           "builtin": "walk", "builtins": ["walk"]}
        rl_cmd.KEEPALIVE_S = 0.01

    def args(self, **kw):
        return SimpleNamespace(ip="127.0.0.1", port=self.port, **kw)

    def run_cmd(self, fn, **kw):
        out = io.StringIO()
        with redirect_stdout(out):
            fn(self.args(**kw))
        return out.getvalue()

    def test_upload_loads_custom(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "walker.mpxp"
            f.write_bytes(b"MPXP" + bytes(200))
            out = self.run_cmd(rl_cmd.cmd_rl_upload, mpxp=str(f))
        self.assertIn("Loaded as 'custom'", out)
        self.assertEqual(FakeRobot.state["uploaded"], 204)

    def test_upload_refuses_non_policy_files_locally(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "skill.wasm"
            f.write_bytes(b"\0asm" + bytes(200))
            with self.assertRaises(RobotError):
                RobotClient("127.0.0.1", self.port).upload_policy(str(f))

    def test_run_keeps_alive_until_the_run_ends(self):
        out = self.run_cmd(rl_cmd.cmd_rl_run, vx=0.05, vy=0.0, wz=0.0, seconds=5, hold=2, policy=None,
                           force=False, dry=False, no_log=False, yes=True)
        self.assertEqual(FakeRobot.state["actions"][:4], ["run", "cmd", "cmd", "cmd"])
        self.assertIn("Done: time up", out)
        self.assertIn("150 policy steps", out)

    def test_run_refuses_a_policy_for_the_other_robot_without_force(self):
        FakeRobot.state["robot"] = "sku1"
        with self.assertRaises(SystemExit):
            self.run_cmd(rl_cmd.cmd_rl_run, vx=0.0, vy=0.0, wz=0.0, seconds=5, hold=2, policy=None,
                         force=False, dry=False, no_log=False, yes=True)
        self.assertNotIn("actions", FakeRobot.state)

    def test_refusal_reason_comes_from_the_robot(self):
        with self.assertRaises(RobotError) as cm:
            RobotClient("127.0.0.1", self.port).policy_action("policy", name="nope")
        self.assertIn("no built-in policy 'nope'", str(cm.exception))

    def test_log_is_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_cmd(rl_cmd.cmd_rl_log, out=str(Path(tmp) / "run.csv"))
            self.assertIn("2 steps", out)
            self.assertTrue((Path(tmp) / "run.csv").read_text().startswith("t,step"))


class PolicyHelperTests(unittest.TestCase):
    def test_default_name_from_the_bank_layout(self):
        self.assertEqual(default_name(Path("mp4_rl/skills/walker/policies/sku2")), "walker_sku2")

    def test_contract_and_robot_from_the_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "sku1_contract.json").write_text("{}")
            contract = find_contract(d)
            self.assertEqual(contract.name, "sku1_contract.json")
            self.assertEqual(detect_robot(d, contract), "sku1")

    def test_missing_policy_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ExportError) as cm:
                export_policy(tmp, Path(tmp) / "x.mpxp")
            self.assertIn("policy.npz", str(cm.exception))

    def test_bundled_imu_mount(self):
        self.assertEqual(json.loads(bundled_mount().read_text())["mount"], "swap_xy")


if __name__ == "__main__":
    unittest.main()
