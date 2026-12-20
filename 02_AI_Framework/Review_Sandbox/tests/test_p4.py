import datetime
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gdaf_p4 import pipeline, states  # noqa: E402
from gdaf_p4.pathsafe import PathViolation, WriteGuard, normalize_rel, safe_join  # noqa: E402
from gdaf_p4.policy import secret_hits  # noqa: E402

TASK = "GDAF-20261220-0001"
CHG = "GDAF-CHG-20261220-0001"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tree_hash(root):
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        h.update(str(p.relative_to(root)).encode())
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()


class Env:
    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.root = self.tmp / "GDAF"
        for d in ["04_Workspace/Incoming", "04_Workspace/Review", "04_Workspace/Rejected", "05_Sandbox",
                  "07_Logs", "03_Task_Manager/Approvals", "00_Governance"]:
            (self.root / d).mkdir(parents=True)
        self.base = self.tmp / "baseline"
        (self.base / "src/inv").mkdir(parents=True)
        (self.base / "src/inv/old.gd").write_text("extends Node\nvar a = 1\n")
        (self.base / "src/inv/gone.gd").write_text("x\n")

    def cleanup(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    @property
    def pkg_dir(self):
        return self.root / "04_Workspace/Incoming" / TASK

    def package(self, files=None, extra=(), deleted=(), scope=("src/inv",), mutate=None, entry_mutate=None):
        files = files if files is not None else {"src/inv/old.gd": "extends Node\nvar a = 2\n",
                                                 "src/inv/new.gd": "extends Node\n"}
        pd = self.pkg_dir
        entries = []
        for rel, content in files.items():
            data = content if isinstance(content, bytes) else content.encode()
            fp = pd / "files" / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(data)
            act = "modified" if (self.base / rel).exists() else "added"
            entries.append({"path": rel, "action": act, "type": "text", "size": len(data), "sha256": sha(data)})
        for rel in deleted:
            entries.append({"path": rel, "action": "deleted"})
        for rel in extra:  # unlisted files
            fp = pd / "files" / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text("junk\n")
        if entry_mutate:
            entry_mutate(entries)
        m = {"task_id": TASK, "change_id": CHG, "provider": "Claude (manual handoff)",
             "handoff_date": "2026-12-20", "scope": list(scope), "baseline_ref": "baseline-test",
             "files": entries, "known_limitations": "none", "refs": {}}
        if mutate:
            mutate(m)
        raw = json.dumps(m, indent=2).encode()
        (pd / "manifest.json").write_bytes(raw)
        return sha(raw)

    def approve(self, msha, **g3):
        gate = {"decision": "APPROVED", "approver": "Human Project Owner",
                "date": datetime.date.today().isoformat(), "artifact_ref": msha,
                "scope_paths": ["src/inv"], "allow_delete_rename": False}
        gate.update(g3)
        rec = {"task_id": TASK, "change_id": CHG, "gates": {"G3": gate}}
        (self.root / "03_Task_Manager/Approvals" / f"{TASK}.approval.json").write_text(json.dumps(rec))

    def imp(self):
        return pipeline.import_package(self.root, TASK, baseline=self.base)

    def val(self, baseline=True):
        return pipeline.validate_package(self.root, TASK, baseline=self.base if baseline else None)

    def codes(self, res):
        return {f["code"] for f in res["findings"]}

    def rejected(self):
        return list((self.root / "04_Workspace/Rejected").iterdir())

    def review_exists(self):
        return (self.root / "04_Workspace/Review" / TASK).exists()


class Base(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.addCleanup(self.env.cleanup)

    def good(self, **kw):
        ms = self.env.package(**kw)
        self.env.approve(ms)
        return ms


class TestPaths(unittest.TestCase):
    def test_bad_paths_rejected(self):
        for bad in ["../x", "a/../b", "/etc/passwd", "C:/x", "C:\\x", "\\\\srv\\share\\x", "a//b", "a/./b",
                    "a:stream", "CON", "dir/nul.txt", "a.", "a ", "x\x00y", "a*b", "", None]:
            with self.assertRaises(PathViolation, msg=repr(bad)):
                normalize_rel(bad)

    def test_good_paths(self):
        self.assertEqual(normalize_rel("src\\b.gd"), "src/b.gd")
        self.assertEqual(normalize_rel("src/a.gd"), "src/a.gd")

    def test_safe_join_symlink(self):
        tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "root").mkdir()
        (tmp / "out").mkdir()
        try:
            os.symlink(tmp / "out", tmp / "root" / "lnk")
        except (OSError, NotImplementedError):
            self.skipTest("symlink not permitted on this system")
        with self.assertRaises(PathViolation):
            safe_join(tmp / "root", "lnk/x.gd")


class TestWriteGuard(Base):
    def test_guard(self):
        r = self.env.root
        g = pipeline.Ctx(r, baseline=self.env.base).guard
        g.write_text(r / "07_Logs/ok.txt", "x")
        g.write_text(r / "05_Sandbox/t/work/a.txt", "x")
        for bad in [self.env.base / "src/inv/old.gd", r / "04_Workspace/Incoming/x.txt", r / "06_Game_Project/a.gd",
                    r / "00_Governance/a.md", r / "07_Logs/../00_Governance/a.md", self.env.tmp / "outside.txt"]:
            with self.assertRaises(PathViolation, msg=str(bad)):
                g.write_text(bad, "x")
        self.assertFalse((self.env.tmp / "outside.txt").exists())

    def test_protected_overrides_allowed(self):
        r = self.env.root
        g = WriteGuard([r / "05_Sandbox"], [r / "05_Sandbox" / "frozen"])
        g.write_text(r / "05_Sandbox/t/a.txt", "x")
        with self.assertRaises(PathViolation):
            g.write_text(r / "05_Sandbox/frozen/a.txt", "x")

    def test_sandbox(self):
        w = pipeline.init_sandbox(self.env.root, TASK)
        self.assertTrue(w.is_dir())
        self.assertEqual(pipeline.sandbox_resolve(self.env.root, TASK, "a/b.gd"), w / "a/b.gd")
        with self.assertRaises(PathViolation):
            pipeline.sandbox_resolve(self.env.root, TASK, "../../x")
        with self.assertRaises(PathViolation):
            pipeline.init_sandbox(self.env.root, "../evil")


class TestHappyPath(Base):
    def test_import_validate_diff(self):
        self.good()
        before_base = tree_hash(self.env.base)
        before_in = tree_hash(self.env.pkg_dir)
        r = self.env.imp()
        self.assertEqual(r["status"], "PASS", r["findings"])
        rv = self.env.root / "04_Workspace/Review" / TASK
        self.assertTrue((rv / "files/src/inv/new.gd").is_file())
        v = self.env.val()
        self.assertEqual(v["status"], "PASS", v["findings"])
        self.assertIn("-var a = 1", (rv / "diff/src__inv__old.gd.diff").read_text())
        self.assertTrue((rv / "report.json").is_file() and (rv / "report.md").is_file())
        self.assertEqual(before_base, tree_hash(self.env.base))
        self.assertEqual(before_in, tree_hash(self.env.pkg_dir))

    def test_audit_chain(self):
        self.good()
        self.env.imp()
        self.env.val()
        lines = (self.env.root / "07_Logs/p4_audit.jsonl").read_bytes().splitlines()
        self.assertGreaterEqual(len(lines), 2)
        for i in range(1, len(lines)):
            self.assertEqual(json.loads(lines[i])["prev"], sha(lines[i - 1]))

    def test_double_import(self):
        self.good()
        self.env.imp()
        r = self.env.imp()
        self.assertIn("ALREADY_IMPORTED", self.env.codes(r))

    def test_bad_task_id(self):
        r = pipeline.import_package(self.env.root, "../x")
        self.assertEqual(r["status"], "FAILED")


class TestApproval(Base):
    def test_missing_blocks(self):
        self.env.package()
        r = self.env.imp()
        self.assertEqual(r["status"], "BLOCKED")
        self.assertFalse(self.env.review_exists())

    def test_pending_blocks(self):
        ms = self.env.package()
        self.env.approve(ms, decision="PENDING")
        self.assertEqual(self.env.imp()["status"], "BLOCKED")
        self.assertFalse(self.env.review_exists())

    def test_ai_or_unknown_approver(self):
        for name in ("Claude", "AI Agent", "Someone Else", ""):
            ms = self.env.package()
            self.env.approve(ms, approver=name)
            r = self.env.imp()
            self.assertEqual(r["status"], "FAILED", name)
            self.assertIn("G3_APPROVER_INVALID", self.env.codes(r))
            self.assertFalse(self.env.review_exists())

    def test_artifact_ref_mismatch(self):
        self.good()
        (self.env.pkg_dir / "manifest.json").write_text(
            (self.env.pkg_dir / "manifest.json").read_text() + " ")
        self.assertIn("G3_ARTIFACT_MISMATCH", self.env.codes(self.env.imp()))

    def test_task_mismatch(self):
        ms = self.env.package()
        self.env.approve(ms)
        p = self.env.root / "03_Task_Manager/Approvals" / f"{TASK}.approval.json"
        d = json.loads(p.read_text())
        d["task_id"] = "GDAF-20261220-0002"
        p.write_text(json.dumps(d))
        self.assertIn("G3_TASK_MISMATCH", self.env.codes(self.env.imp()))

    def test_future_date(self):
        ms = self.env.package()
        self.env.approve(ms, date=(datetime.date.today() + datetime.timedelta(days=30)).isoformat())
        self.assertIn("G3_DATE_INVALID", self.env.codes(self.env.imp()))


class TestIntakeRejections(Base):
    def assert_rejected(self, code, **kw):
        self.good(**kw)
        r = self.env.imp()
        self.assertEqual(r["status"], "FAILED", r["findings"])
        self.assertIn(code, self.env.codes(r))
        self.assertFalse(self.env.review_exists())
        self.assertTrue(self.env.rejected())
        self.assertFalse((self.env.tmp / "evil.gd").exists())

    def test_traversal(self):
        self.assert_rejected("PATH_UNSAFE", entry_mutate=lambda E: E.append(
            {"path": "../../evil.gd", "action": "added", "type": "text", "size": 1, "sha256": "0" * 64}))

    def test_absolute(self):
        self.assert_rejected("PATH_UNSAFE", entry_mutate=lambda E: E.append(
            {"path": "C:\\Windows\\x.gd", "action": "added", "type": "text", "size": 1, "sha256": "0" * 64}))

    def test_hash_mismatch(self):
        self.assert_rejected("HASH_MISMATCH", entry_mutate=lambda E: E[0].update(sha256="1" * 64))

    def test_unlisted_file(self):
        self.assert_rejected("FILE_UNLISTED", extra=("src/inv/hidden.gd",))

    def test_missing_file(self):
        def mut(E):
            E.append({"path": "src/inv/ghost.gd", "action": "added", "type": "text", "size": 1, "sha256": "2" * 64})
        self.assert_rejected("FILE_MISSING", entry_mutate=mut)

    def test_out_of_scope(self):
        self.assert_rejected("OUT_OF_SCOPE", files={"src/other/a.gd": "x\n"})

    def test_approved_scope_narrower(self):
        ms = self.env.package(scope=("src",), files={"src/other/a.gd": "x\n"})
        self.env.approve(ms)
        r = self.env.imp()
        self.assertIn("OUT_OF_APPROVED_SCOPE", self.env.codes(r))

    def test_denied_names(self):
        for name in (".env", "src/inv/key.pem", "src/inv/my_secret.json"):
            shutil.rmtree(self.env.pkg_dir, ignore_errors=True)
            ms = self.env.package(files={name: "A=1\n"}, scope=("src", ".env"))
            self.env.approve(ms, scope_paths=["src", ".env"])
            r = self.env.imp()
            self.assertIn("DENIED_PATH", self.env.codes(r), name)

    def test_binary_and_nul(self):
        self.assert_rejected("TYPE_NOT_ALLOWED", files={"src/inv/a.png": b"\x89PNG"})

    def test_nul_in_text(self):
        self.assert_rejected("BINARY_IN_TEXT", files={"src/inv/a.gd": b"ab\x00cd"})

    def test_symlink(self):
        self.good()
        try:
            os.symlink(self.env.tmp, self.env.pkg_dir / "files/src/inv/lnk")
        except (OSError, NotImplementedError):
            self.skipTest("symlink not permitted on this system")
        r = self.env.imp()
        self.assertIn("LINK_FOUND", self.env.codes(r))
        self.assertFalse(self.env.review_exists())

    def test_unexpected_top_level(self):
        self.good()
        (self.env.pkg_dir / "run.ps1").write_text("calc\n")
        self.assertIn("LAYOUT_UNEXPECTED", self.env.codes(self.env.imp()))

    def test_delete_requires_approval(self):
        self.assert_rejected("DELETE_RENAME_NOT_APPROVED", deleted=("src/inv/gone.gd",))

    def test_delete_when_approved(self):
        ms = self.env.package(deleted=("src/inv/gone.gd",))
        self.env.approve(ms, allow_delete_rename=True)
        self.assertEqual(self.env.imp()["status"], "PASS")
        v = self.env.val()
        self.assertEqual(v["status"], "PASS", v["findings"])


class TestValidation(Base):
    def test_secret_moves_to_rejected_and_not_leaked(self):
        self.good(files={"src/inv/cfg.gd": 'var api_key = "abcd1234efgh5678"\n'})
        self.assertEqual(self.env.imp()["status"], "PASS")
        v = self.env.val()
        self.assertEqual(v["status"], "FAILED")
        self.assertIn("SECRET_PATTERN", self.env.codes(v))
        self.assertFalse(self.env.review_exists())
        rep = (self.env.rejected()[0] / "report.json").read_text()
        self.assertNotIn("abcd1234efgh5678", rep)

    def test_no_baseline_blocks(self):
        self.good()
        self.env.imp()
        v = self.env.val(baseline=False)
        self.assertEqual(v["status"], "BLOCKED")
        self.assertIn("BASELINE_MISSING", self.env.codes(v))
        self.assertTrue(self.env.review_exists())

    def test_action_mismatch(self):
        self.good(entry_mutate=lambda E: E[0].update(action="added"))
        self.env.imp()
        v = self.env.val()
        self.assertEqual(v["status"], "FAILED")
        self.assertIn("ACTION_MISMATCH", self.env.codes(v))

    def test_tamper_after_import(self):
        self.good()
        self.env.imp()
        (self.env.root / "04_Workspace/Review" / TASK / "files/src/inv/new.gd").write_text("evil\n")
        v = self.env.val()
        self.assertIn("HASH_MISMATCH", self.env.codes(v))
        self.assertFalse(self.env.review_exists())


class TestStates(unittest.TestCase):
    def test_chain(self):
        chain = ["PROPOSED", "APPROVED", "PREPARED", "HANDED_OFF", "IMPORTED", "VALIDATED", "REVIEW_REQUIRED",
                 "APPROVED_FOR_TEST", "VERIFIED", "INTEGRATED"]
        for a, b in zip(chain, chain[1:]):
            actor = "human" if b in states.HUMAN_ONLY else "tool"
            self.assertTrue(states.check_transition(a, b, actor))

    def test_illegal(self):
        for frm, to, actor in [("IMPORTED", "INTEGRATED", "human"), ("IMPORTED", "VERIFIED", "human"),
                               ("REVIEW_REQUIRED", "VERIFIED", "human"), ("INTEGRATED", "PROPOSED", "human"),
                               ("PROPOSED", "NOPE", "human"), ("VERIFIED", "INTEGRATED", "tool"),
                               ("APPROVED_FOR_TEST", "VERIFIED", "ai"), ("REVIEW_REQUIRED", "APPROVED_FOR_TEST", "tool"),
                               ("BLOCKED", "PREPARED", "human")]:
            with self.assertRaises(states.TransitionError, msg=f"{frm}->{to}/{actor}"):
                states.check_transition(frm, to, actor)

    def test_blocked_return(self):
        self.assertTrue(states.check_transition("BLOCKED", "PREPARED", "human", prev="PREPARED"))
        self.assertTrue(states.check_transition("BLOCKED", "CANCELLED", "human"))


class TestSecrets(unittest.TestCase):
    def test_no_value_returned(self):
        hits = secret_hits('x = 1\npassword = "hunter2hunter2"\n-----BEGIN RSA PRIVATE KEY-----\n')
        self.assertEqual([h[1] for h in hits], [2, 3])
        self.assertNotIn("hunter2", str(hits))


if __name__ == "__main__":
    unittest.main()
