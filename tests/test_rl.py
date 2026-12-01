"""mpx rl: the policy helpers and the robot commands against a fake robot."""

import io
import json
import struct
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
                "last_stop": s.get("last_stop", ""), "steps": s.get("steps", 0),
                "skill": s.get("skill"), "getup_custom": s.get("getup_custom", False),
                "getup_name": s.get("getup_name", ""), "log_steps": s.get("log_steps", 2),
                "log_dropped": s.get("log_dropped", 0), "log_error": s.get("log_error", ""),
                **({"health": s["health"]} if "health" in s else {})}

    def do_GET(self):
        if self.path == "/v1/policy":
            return self._json(200, self._status())
        if self.path == "/v1/robot/status":
            return self._json(200, {"mode": "stand", "warnings": (FakeRobot.state.get("health") or {}).get("warnings", [])})
        if self.path == "/v1/system/health" and FakeRobot.state.get("health"):
            return self._json(200, FakeRobot.state["health"])
        if self.path == "/v1/fs/info" and FakeRobot.state.get("fs_info"):
            return self._json(200, FakeRobot.state["fs_info"])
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
            if s.get("refuse_507"):
                return self._json(507, self._status("storage full: the policy needs 300 KB, 100 KB free"))
            if body[:4] != b"MPXP":
                return self._json(400, self._status("not a .mpxp policy file"))
            if int.from_bytes(body[124:128], "little") & 2:   # a get-up: the robot's get-up, not "custom"
                s.update(getup_custom=True, getup_name="my_getup", uploaded=len(body))
                return self._json(200, self._status())
            s.update(name="walker_sku2", builtin="custom", builtins=["walk", "custom"], uploaded=len(body))
            return self._json(200, self._status())
        req = json.loads(body)
        s.setdefault("actions", []).append(req["action"])
        s.setdefault("bodies", []).append(req)
        if req["action"] in ("run", "getup"):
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

    def test_upload_of_a_getup_becomes_the_getup(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "getup.mpxp"
            head = bytearray(b"MPXP" + bytes(200))
            struct.pack_into("<I", head, 124, 2 | 32)        # FLAG_GETUP | FLAG_DECODER
            f.write_bytes(bytes(head))
            out = self.run_cmd(rl_cmd.cmd_rl_upload, mpxp=str(f))
        self.assertIn("Now the robot's get-up", out)
        self.assertEqual(FakeRobot.state["builtin"], "walk")      # the walk slot is untouched

    def test_a_oneshot_skill_runs_once_without_a_command(self):
        FakeRobot.state["skill"] = {"version": 2, "title": "Jump", "mode": "oneshot", "command": "none",
                                    "controls": "start_stop", "on_stand": True, "length_s": 1.2, "settle_s": 1.0,
                                    "max_s": 0, "inputs": ["gyro", "gravity", "phase"]}
        with self.assertRaises(SystemExit):   # no command for a Start/Stop skill
            self.run_cmd(rl_cmd.cmd_rl_run, vx=0.05, vy=0.0, wz=0.0, seconds=5, hold=2, policy=None,
                         force=False, dry=False, no_log=False, yes=True)
        self.assertNotIn("actions", FakeRobot.state)
        out = self.run_cmd(rl_cmd.cmd_rl_run, vx=0.0, vy=0.0, wz=0.0, seconds=10, hold=2, policy=None,
                           force=False, dry=False, no_log=False, yes=True)
        self.assertIn("its motion once (1.2 s", out)
        self.assertIn("lift the robot onto a stand", out)
        self.assertEqual(FakeRobot.state["actions"][0], "run")

    def test_a_forward_only_walk_refuses_turning(self):
        FakeRobot.state["skill"] = {"version": 2, "title": "Walk", "mode": "continuous", "command": "velocity",
                                    "controls": "forward", "length_s": 0, "inputs": []}
        with self.assertRaises(SystemExit):
            self.run_cmd(rl_cmd.cmd_rl_run, vx=0.05, vy=0.0, wz=0.3, seconds=5, hold=2, policy=None,
                         force=False, dry=False, no_log=False, yes=True)

    def test_getup_runs_and_builtin_switches_back(self):
        out = self.run_cmd(rl_cmd.cmd_rl_getup, builtin=False, force=False, yes=True)
        self.assertEqual(FakeRobot.state["actions"][0], "getup")
        self.assertIn("Done", out)
        self.run_cmd(rl_cmd.cmd_rl_getup, builtin=True, force=False, yes=True)
        self.assertEqual(FakeRobot.state["actions"][-1], "getup_builtin")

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


class RobotHealthTests(RobotCommandTests):
    """Storage and RAM: the warnings, and an upload that cannot fit refused before the transfer."""

    FULL = {"valid": True, "storage_total": 7274496, "storage_used": 7100000, "storage_free": 174496,
            "storage_used_pct": 98, "ram_free": 15000, "ram_min_free": 9000, "psram_free": 5000000,
            "psram_min_free": 4000000, "warnings": ["storage_full", "ram_low"]}

    def mpxp(self, tmp, size):
        f = Path(tmp) / "walker.mpxp"
        f.write_bytes(b"MPXP" + bytes(size - 4))
        return f

    def test_upload_that_cannot_fit_is_refused_before_sending(self):
        FakeRobot.state["health"] = self.FULL
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with redirect_stdout(out), self.assertRaises(SystemExit):
                rl_cmd.cmd_rl_upload(self.args(mpxp=str(self.mpxp(tmp, 400_000))))
        self.assertIn("Not enough room on the robot", out.getvalue())
        self.assertIn("170 KB free", out.getvalue())
        self.assertNotIn("uploaded", FakeRobot.state)

    def test_upload_that_fits_goes_through(self):
        FakeRobot.state["health"] = {**self.FULL, "storage_free": 2_000_000, "warnings": []}
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_cmd(rl_cmd.cmd_rl_upload, mpxp=str(self.mpxp(tmp, 400_000)))
        self.assertIn("Loaded as 'custom'", out)

    def test_the_robots_storage_full_refusal_is_shown(self):
        FakeRobot.state["refuse_507"] = True
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with redirect_stdout(out), self.assertRaises(SystemExit):
                rl_cmd.cmd_rl_upload(self.args(mpxp=str(self.mpxp(tmp, 300))))
        self.assertIn("storage full: the policy needs 300 KB, 100 KB free (HTTP 507)", out.getvalue())

    def test_older_firmware_falls_back_to_fs_info(self):
        FakeRobot.state["fs_info"] = {"total": 7274496, "used": 7200000}   # no /v1/system/health, no "warning"
        h = RobotClient("127.0.0.1", self.port).health()
        self.assertEqual(h["storage_free"], 74496)
        self.assertEqual(h["warnings"], ["storage_full"])

    def test_no_health_route_and_no_fs_info_means_unknown(self):
        self.assertIsNone(RobotClient("127.0.0.1", self.port).health())

    def test_status_shows_health_and_warnings(self):
        FakeRobot.state.update(health=self.FULL, log_error="storage full: the run log was not saved to flash")
        out = self.run_cmd(rl_cmd.cmd_rl_status, json=False)
        self.assertIn("Robot:      storage 6.8 of 6.9 MB used (98%), 170 KB free; RAM 14 KB free (lowest 8 KB)", out)
        self.assertIn("Storage FULL on the robot (170 KB free)", out)
        self.assertIn("Robot RAM low: 14 KB free (lowest 8 KB since boot)", out)
        self.assertIn("the run log was not saved to flash", out)

    def test_status_without_warnings_is_quiet(self):
        FakeRobot.state["health"] = {**self.FULL, "storage_free": 2_000_000, "ram_free": 80_000,
                                     "ram_min_free": 60_000, "warnings": []}
        out = self.run_cmd(rl_cmd.cmd_rl_status, json=False)
        self.assertNotIn("⚠️", out)

    def test_log_warns_when_cut_short_or_not_kept(self):
        FakeRobot.state.update(log_steps=500, log_error="storage full: the run log was not saved to flash")
        with tempfile.TemporaryDirectory() as tmp:
            out = self.run_cmd(rl_cmd.cmd_rl_log, out=str(Path(tmp) / "run.csv"))
        self.assertIn("2 of the 500 steps", out)
        self.assertIn("after a reboot this log is gone", out)

    def test_doctor_reports_storage_and_ram(self):
        from mpx_tool.commands import doctor
        FakeRobot.state["health"] = self.FULL
        out = io.StringIO()
        with redirect_stdout(out):
            doctor.cmd_doctor(SimpleNamespace(robot=True, ip="127.0.0.1", port=self.port))
        self.assertIn("Storage and RAM", out.getvalue())
        self.assertIn("Storage FULL on the robot", out.getvalue())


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

    def test_unknown_skill_option_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "policy.npz").write_bytes(b"")
            with self.assertRaises(ExportError) as cm:
                export_policy(tmp, Path(tmp) / "x.mpxp", jump_height=3)
            self.assertIn("jump_height", str(cm.exception))


def _tiny_policy(folder: Path, inputs: int = 45, **meta) -> None:
    """A small omniRL-style walk (45 -> 8 -> 12) with its contract: enough to export, not to walk."""
    import numpy as np

    rng = np.random.default_rng(0)
    w0 = rng.normal(0, 0.1, (8, inputs)).astype(np.float32)
    w1 = rng.normal(0, 0.1, (12, 8)).astype(np.float32)
    b0, b1 = np.zeros(8, np.float32), np.zeros(12, np.float32)
    obs = rng.normal(0, 0.5, (4, inputs)).astype(np.float32)
    h = obs @ w0.T + b0
    act = (np.where(h > 0, h, np.expm1(np.minimum(h, 0))) @ w1.T + b1).astype(np.float32)
    m = {"kind": "walk", "omni": False, "history": 0, "robot": "sku2", **meta}
    np.savez(folder / "policy.npz", n_layers=2, W0=w0, b0=b0, W1=w1, b1=b1, scale=np.full(12, 0.5, np.float32),
             meta=json.dumps(m), fixture_obs=obs, fixture_act=act)
    (folder / "sku2_contract.json").write_text(json.dumps(
        {"signs": [1.0] * 12, "offsets_deg": [0.0] * 12, "stand_dd": [1550] * 12}))


def _skill_block(path: Path) -> dict | None:
    """The SKL1 block of a .mpxp (policy_core.h mpxp_skill_t), or None for a version 1 file."""
    b = path.read_bytes()
    if struct.unpack_from("<I", b, 4)[0] != 2:
        return None
    k = b[-340:]
    magic, version, words = struct.unpack_from("<3I", k, 0)
    mode, command, controls, flags = struct.unpack_from("<4I", k, 140)
    n = struct.unpack_from("<I", k, 176)[0]
    ids = [struct.unpack_from("<I", k, 180 + 8 * i)[0] for i in range(n)]
    return {"magic": magic, "words": words, "title": k[12:44].rstrip(b"\0").decode(), "mode": mode,
            "command": command, "controls": controls, "stand": flags & 1, "inputs": ids}


class CliParseTests(unittest.TestCase):
    """Through the real `mpx` parser: an rl option must never take over the CLI's own names (args.command)."""

    def test_every_rl_command_parses_with_all_its_options(self):
        from mpx_tool.cli import build_parser

        parser = build_parser()
        args = parser.parse_args(["rl", "export", "pol", "--mode", "oneshot", "--length", "1.2", "--command", "none",
                                  "--controls", "start_stop", "--inputs", "gyro", "--format", "2", "--title", "J"])
        self.assertEqual((args.command, args.rl_command), ("rl", "export"))
        self.assertEqual(args.skill_command, "none")
        for argv in (["rl", "run", "--vx", "0.1", "--ip", "1.2.3.4"], ["rl", "getup", "--builtin"],
                     ["rl", "status", "--json"], ["rl", "upload", "x.mpxp"]):
            a = parser.parse_args(argv)
            self.assertEqual((a.command, a.rl_command), ("rl", argv[1]))


class SkillExportTests(unittest.TestCase):
    """The skill block the exporter writes (version 2), as the firmware's parser expects it."""

    def setUp(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("needs numpy")

    def test_a_walk_gets_its_skill_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            _tiny_policy(d)
            f = export_policy(d, d / "w.mpxp", title="Trot", summary="a forward walk")
            k = _skill_block(f)
            self.assertEqual(k["magic"], 0x314C4B53)
            self.assertEqual(k["words"], 85)
            self.assertEqual(k["title"], "Trot")
            self.assertEqual((k["mode"], k["command"], k["controls"]), (0, 1, 1))   # continuous, velocity, forward
            self.assertEqual(k["inputs"], [1, 2, 3, 6, 7, 8])

    def test_format_1_has_no_skill_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            _tiny_policy(d)
            f1 = export_policy(d, d / "w1.mpxp", format=1)
            f2 = export_policy(d, d / "w2.mpxp")
            self.assertIsNone(_skill_block(f1))
            self.assertEqual(f2.stat().st_size, f1.stat().st_size + 340)

    def test_inputs_must_match_the_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            _tiny_policy(d, inputs=47)
            with self.assertRaises(ExportError) as cm:
                export_policy(d, d / "w.mpxp")
            self.assertIn("47 inputs", str(cm.exception))
            f = export_policy(d, d / "w.mpxp", inputs="gyro,gravity,command,joint_pos,joint_vel,prev_action,clock:1.5")
            self.assertEqual(_skill_block(f)["inputs"], [1, 2, 3, 6, 7, 8, 5])

    def test_a_new_kind_needs_its_run_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            _tiny_policy(d, kind="wave")
            with self.assertRaises(ExportError) as cm:
                export_policy(d, d / "w.mpxp")
            self.assertIn("--mode", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
