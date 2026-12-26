import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import gdaf_p5  # noqa: E402,F401  (adds P4 to sys.path)
from gdaf_p4.contract import package_sha256  # noqa: E402
from gdaf_p5 import runner, verify as V  # noqa: E402

TASK = "GDAF-20261221-0001"
IMP = "imp-20261221T010203Z-abcd1234"
OK_TEST = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(1, 1)\n"
BAD_TEST = OK_TEST.replace("(1, 1)", "(1, 2)")
GOOD = {"tests/test_ok.py": OK_TEST, "inv.gd": "extends RefCounted\n", "tests/test_inv.gd": "extends SceneTree\n"}
NO_TOOLS = {"gdlint": None, "gdformat": None, "godot": None, "ruff": None}


def approval(gate, decision="APPROVED", outcome="USED"):
    return {"gate": gate, "decision": decision, "outcome": outcome}


def yes(task_id, sha):
    return True


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "GDAF"
        self.base = self.tmp / "project"
        self.root.mkdir()
        self.base.mkdir()
        (self.base / "project.godot").write_text("config_version=5\n")

    def fake(self, name, body="", code=0):
        self.n = getattr(self, "n", 0) + 1
        p = self.tmp / f"fake_{name}{self.n}.py"
        p.write_text(f"import sys\nif '--version' in sys.argv: print('1.0'); sys.exit(0)\n{body}\nsys.exit({code})\n")
        return [sys.executable, str(p)]

    def tools(self, **kw):
        t = dict(NO_TOOLS, gdlint=self.fake("lint"), godot=self.fake("godot"))
        t.update(kw)
        return t

    def make(self, files=GOOD, state="APPROVED_FOR_TEST", p4="PASS", **task):
        d = self.root / "03_Task_Manager" / TASK
        d.mkdir(parents=True, exist_ok=True)
        t = {"id": TASK, "state": state, "closed": False, "context": {"project_root": str(self.base)},
             "approvals": [approval("G4"), approval("G5")], **task}
        (d / "task.json").write_text(json.dumps(t))
        pkg = self.root / "04_Workspace/Review" / TASK / IMP
        entries = []
        for rel, text in files.items():
            fp = pkg / "files" / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(text.encode())
            entries.append({"path": rel, "size": len(text.encode()), "sha256": V.sha256_file(fp)})
        (pkg / "raw_result.txt").write_bytes(b"x")
        sha = package_sha256(TASK, entries)
        ids = {"task_id": TASK, "import_id": IMP, "package_sha256": sha}
        (pkg / "manifest.json").write_text(json.dumps(
            {"schema": "1", "status": "VALIDATED", "raw_sha256": V.sha256_file(pkg / "raw_result.txt"),
             "files": entries, **ids}))
        (pkg / "approval_G3.json").write_text(json.dumps({"decision": "APPROVED", "approver": "Nguyen Van A", **ids}))
        if p4:
            (pkg / "p4_report.json").write_text(json.dumps({"status": p4, **ids}))
        return pkg

    def run_p5(self, tools=None, confirm=yes, **kw):
        return V.verify(self.root, TASK, IMP, confirm=confirm, tools=tools or self.tools(), **kw)

    def status(self, rep):
        return {x["name"]: x["status"] for x in rep["layers"]}

    def codes(self, rep):
        return {f["code"] for f in rep["findings"]}


class TestLayers(Base):
    def test_all_pass_and_outputs(self):
        self.make()
        rep = self.run_p5()
        self.assertEqual(rep["overall"], "PASS", rep)
        ev = self.root / "06_Test_Evidence" / TASK
        self.assertTrue((ev / "p5_report.md").is_file())
        for x in rep["layers"]:
            self.assertTrue((self.root / x["log_ref"]).is_file())
        self.assertTrue((self.root / "07_Logs/p5_audit.jsonl").is_file())
        self.assertFalse(list((self.root / "05_Sandbox" / TASK / "p5").iterdir()))

    def test_failing_unittest(self):
        self.make({**GOOD, "tests/test_ok.py": BAD_TEST})
        self.assertEqual(self.run_p5()["overall"], "FAILED")

    def test_python_syntax_error(self):
        self.make({**GOOD, "broken.py": "def (:\n"})
        self.assertEqual(self.status(self.run_p5())["python_unittest"], "FAIL")

    def test_missing_tools_are_blocked_with_reason(self):
        self.make()
        rep = self.run_p5(dict(NO_TOOLS))
        self.assertEqual(rep["overall"], "BLOCKED")
        for x in rep["layers"][1:]:
            self.assertEqual(x["status"], "SKIPPED")
            self.assertTrue(x["reason_if_skipped"])

    def test_no_python_tests_is_not_a_pass(self):
        self.make({"inv.gd": "extends RefCounted\n", "tests/test_inv.gd": "extends SceneTree\n"})
        self.assertEqual(self.run_p5()["overall"], "BLOCKED")

    def test_empty_and_skipped_tests_are_not_a_pass(self):
        skip = "import unittest\n@unittest.skip('x')\n" + OK_TEST.split("\n", 1)[1]
        for text in ("x = 1\n", skip):
            self.make({**GOOD, "tests/test_ok.py": text})
            self.assertEqual(self.status(self.run_p5())["python_unittest"], "SKIPPED", text)

    def test_lint_failure(self):
        self.make()
        self.assertEqual(self.run_p5(self.tools(gdlint=self.fake("lint", code=1)))["overall"], "FAILED")

    def test_godot_script_error_with_exit_zero(self):
        self.make()
        rep = self.run_p5(self.tools(godot=self.fake("godot", "print('SCRIPT ERROR: boom')")))
        self.assertEqual(self.status(rep)["godot_headless"], "FAIL")

    def test_timeout(self):
        self.make()
        rep = self.run_p5(self.tools(godot=self.fake("godot", "import time; time.sleep(30)")), timeout=2)
        self.assertEqual(self.status(rep)["godot_headless"], "FAIL")

    def test_no_confirmation_executes_nothing(self):
        marker = self.tmp / "ran"
        code = f"open({str(marker)!r}, 'w').close()\n" + OK_TEST
        self.make({**GOOD, "tests/test_ok.py": code})
        for confirm in (None, lambda *a: False):
            rep = self.run_p5(confirm=confirm)
            self.assertEqual(rep["overall"], "BLOCKED")
            self.assertEqual(self.status(rep)["gdscript_lint"], "PASS")
        self.assertFalse(marker.exists())

    def test_secrets_not_inherited_or_logged(self):
        import os
        os.environ["GDAF_TEST_API_KEY"] = "zzz"
        self.addCleanup(os.environ.pop, "GDAF_TEST_API_KEY")
        code = ("import os\nassert 'GDAF_TEST_API_KEY' not in os.environ\n"
                "print('sk-' + 'a' * 30, flush=True)\n" + OK_TEST)
        self.make({**GOOD, "tests/test_ok.py": code})
        rep = self.run_p5()
        self.assertEqual(rep["overall"], "PASS", rep)
        self.assertNotIn("sk-aaaa", (self.root / rep["layers"][0]["log_ref"]).read_text())


class TestEnvironment(Base):
    def test_broken_tool_is_skipped_not_failed(self):
        self.make()
        broken = [sys.executable, "-c", "raise SystemExit(1)"]
        rep = self.run_p5(self.tools(gdlint=broken, godot=broken))
        self.assertEqual(rep["overall"], "BLOCKED", rep)
        self.assertEqual([x["status"] for x in rep["layers"][1:]], ["SKIPPED", "SKIPPED"])

    def test_user_site_survives_redirected_home(self):
        import site
        home = self.tmp / "h"
        home.mkdir()
        code, out = runner.run([sys.executable, "-c", "import site; print(site.getuserbase())"], home, home, 30)
        self.assertEqual((code, out.strip()), (0, site.getuserbase()))


class TestGuards(Base):
    def test_preconditions_blocked(self):
        for kw, code in (({"state": "IMPORTED"}, "TASK_STATE"), ({"closed": True}, "TASK_CLOSED"),
                         ({"pause": {"active": True}}, "TASK_PAUSED"), ({"p4": None}, "P4_REPORT_MISSING"),
                         ({"p4": "BLOCKED"}, "P4_NOT_PASS"), ({"context": {}}, "BASELINE_MISSING")):
            shutil.rmtree(self.root / "04_Workspace", True)
            self.make(**kw)
            rep = self.run_p5()
            self.assertEqual((rep["overall"], code in self.codes(rep)), ("BLOCKED", True), (kw, rep["findings"]))

    def test_needs_g4_and_g5_before_running(self):
        g4, g5 = approval("G4"), approval("G5")
        cases = ([], [g4], [g5], [g4, approval("G5", "REJECTED")], [g4, approval("G5", outcome="EXPIRED")],
                 [g4, approval("G5", outcome=None)], [g4, g5, approval("G5", "REJECTED")], None)
        for i, approvals in enumerate(cases):
            with self.subTest(case=i):
                self.setUp()
                self.make(approvals=approvals)
                rep = self.run_p5()
                self.assertEqual(rep["overall"], "BLOCKED")
                self.assertIn("TEST_NOT_APPROVED", self.codes(rep))

    def test_old_validated_state_is_refused(self):
        self.make(state="VALIDATED")
        self.assertIn("TASK_STATE", self.codes(self.run_p5()))

    def test_tamper_after_p4(self):
        pkg = self.make()
        (pkg / "files/inv.gd").write_text("extends Node\n")
        rep = self.run_p5()
        self.assertEqual(rep["overall"], "FAILED")
        self.assertIn("HASH_MISMATCH", self.codes(rep))

    def test_code_that_edits_baseline_is_caught(self):
        target = self.base / "project.godot"
        self.make({**GOOD, "tests/test_ok.py": f"open({str(target)!r}, 'a').write('x')\n" + OK_TEST})
        self.assertIn("BASELINE_CHANGED", self.codes(self.run_p5()))

    def test_baseline_and_task_untouched(self):
        self.make()
        task = self.root / "03_Task_Manager" / TASK / "task.json"
        before = (task.read_bytes(), sorted(p.name for p in self.base.rglob("*")))
        self.run_p5()
        self.assertEqual(before, (task.read_bytes(), sorted(p.name for p in self.base.rglob("*"))))

    def test_history_kept_and_audit_chained(self):
        self.make()
        self.run_p5()
        self.run_p5()
        self.assertTrue((self.root / "06_Test_Evidence" / TASK / "history/0001/p5_report.json").is_file())
        lines = (self.root / "07_Logs/p5_audit.jsonl").read_bytes().splitlines()
        self.assertEqual(json.loads(lines[1])["prev"], V.hashlib.sha256(lines[0]).hexdigest())

    def test_unknown_task_and_bad_id(self):
        self.assertEqual(V.verify(self.root, TASK, IMP)["overall"], "BLOCKED")
        self.assertFalse((self.root / "06_Test_Evidence").exists())
        self.assertEqual(V.verify(self.root, "../x", IMP)["overall"], "BLOCKED")

    def test_redact(self):
        self.assertNotIn("AKIA", runner.redact("k AKIA" + "A" * 16))


if __name__ == "__main__":
    unittest.main()
