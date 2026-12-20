import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import IMP, TASK, Env, sha, tree_hash  # noqa: E402

from gdaf_p4 import validate  # noqa: E402
from gdaf_p4.__main__ import main as cli_main  # noqa: E402
from gdaf_p4.contract import IMPORT_ID_RE, TASK_ID_RE  # noqa: E402
from gdaf_p4.pathsafe import PathViolation, WriteGuard, normalize_rel, safe_join  # noqa: E402
from gdaf_p4.policy import approver_ok, load_config, name_problems, secret_hits  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.addCleanup(self.env.cleanup)


class TestPaths(unittest.TestCase):
    def test_bad_paths_rejected(self):
        for bad in ["../x", "a/../b", "/etc/passwd", "C:/x", "C:\\x", "\\\\srv\\share\\x", "a//b", "a/./b",
                    "a:stream", "CON", "dir/nul.txt", "a.", "a ", "x\x00y", "a*b", "", None]:
            with self.assertRaises(PathViolation, msg=repr(bad)):
                normalize_rel(bad)

    def test_good_paths(self):
        self.assertEqual(normalize_rel("src\\b.gd"), "src/b.gd")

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


class TestPolicy(unittest.TestCase):
    cfg = load_config()

    def test_name_rules_match_p3(self):
        self.assertEqual(name_problems("scripts/a.gd", self.cfg), [])
        for bad in ["a.exe", "a.ps1", ".env", "dir/.hidden/a.gd", "my_token.gd", "a.png", "noext", "a.PEM"]:
            self.assertTrue(name_problems(bad, self.cfg), bad)

    def test_secret_no_value(self):
        hits = secret_hits('x = 1\npassword = "hunter2hunter2hunter2"\n-----BEGIN RSA PRIVATE KEY-----\n')
        self.assertEqual([h[1] for h in hits], [2, 3])
        self.assertNotIn("hunter2", str(hits))

    def test_approver(self):
        c = self.cfg
        self.assertTrue(approver_ok("Nguyen Van A", c))
        self.assertTrue(approver_ok("Hai", c))
        for bad in ["Claude", "AI Agent", "", "  ", None, "GPT bot"]:
            self.assertFalse(approver_ok(bad, c), bad)

    def test_id_formats_match_p3(self):
        self.assertTrue(TASK_ID_RE.match(TASK) and IMPORT_ID_RE.match(IMP))
        self.assertFalse(TASK_ID_RE.match("GDAF-20261220-00AB"))
        self.assertFalse(IMPORT_ID_RE.match("../imp-20261220T010203Z-abcd1234"))


class TestWriteGuard(Base):
    def test_guard(self):
        r = self.env.root
        g = validate.Ctx(r, baseline=self.env.base).guard
        g.write_text(r / "07_Logs/ok.txt", "x")
        for bad in [self.env.base / "scripts/inventory.gd", r / "04_Workspace/Incoming/x.txt",
                    r / "03_Task_Manager/t.json", r / "scripts/a.ps1", r / "00_Governance/a.md",
                    r / "07_Logs/../00_Governance/a.md", self.env.tmp / "outside.txt"]:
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
        w = validate.init_sandbox(self.env.root, TASK)
        self.assertTrue(w.is_dir())
        with self.assertRaises(PathViolation):
            validate.sandbox_resolve(self.env.root, TASK, "../../x")
        with self.assertRaises(PathViolation):
            validate.init_sandbox(self.env.root, "../evil")


class TestHappyPath(Base):
    def test_pass_reports_and_diff(self):
        pd = self.env.make()
        before = tree_hash(self.env.base)
        r = self.env.validate()
        self.assertEqual(r["status"], "PASS", r["findings"])
        self.assertTrue((pd / "p4_report.json").is_file() and (pd / "p4_report.md").is_file())
        diff = (pd / "p4_diff/scripts__inventory.gd.diff").read_text()
        self.assertIn("-var count = 1", diff)
        self.assertIn("+var count = 2", diff)
        self.assertIn("--- /dev/null", (pd / "p4_diff/scripts__item.gd.diff").read_text())
        self.assertEqual(before, tree_hash(self.env.base))
        self.assertTrue(any("VALIDATED" in s and "Set-GDAFTaskState" in s for s in r["next"]))
        self.assertTrue(pd.exists())  # stays in Review

    def test_rerun_is_idempotent(self):
        self.env.make()
        self.assertEqual(self.env.validate()["status"], "PASS")
        self.assertEqual(self.env.validate()["status"], "PASS")

    def test_bom_manifest_tolerated(self):
        self.env.make(bom=True)
        self.assertEqual(self.env.validate()["status"], "PASS")

    def test_uses_p2_task_for_scope_and_baseline(self):
        self.env.make()
        self.env.p2_task()
        r = validate.validate_package(self.env.root, TASK, IMP)
        self.assertEqual(r["status"], "PASS", r["findings"])

    def test_p2_gdaf_root_label_and_string_scope(self):
        (self.env.root / "scripts/inventory.gd").write_text("extends Node\nvar count = 1\n")
        self.env.make()
        self.env.p2_task(scope_in="scripts", project_root="<gdaf-root>")
        r = validate.validate_package(self.env.root, TASK, IMP)
        self.assertEqual(r["status"], "PASS", r["findings"])
        self.assertTrue((self.env.pkg / "p4_report.json").is_file())
        with self.assertRaises(PathViolation):
            validate.Ctx(self.env.root, baseline=self.env.root).guard.write_text(self.env.root / "scripts/x.gd", "x")

    def test_audit_chain(self):
        self.env.make()
        self.env.validate()
        self.env.validate()
        lines = (self.env.root / "07_Logs/p4_audit.jsonl").read_bytes().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[1])["prev"], sha(lines[0]))


class TestBlocked(Base):
    def test_no_baseline(self):
        pd = self.env.make()
        r = self.env.validate(baseline=False)
        self.assertEqual(r["status"], "BLOCKED")
        self.assertIn("BASELINE_MISSING", self.env.codes(r))
        self.assertTrue(pd.exists() and not (pd / "p4_report.json").exists())

    def test_no_scope(self):
        self.env.make()
        r = self.env.validate(scope=None)
        self.assertIn("SCOPE_UNKNOWN", self.env.codes(r))
        self.assertEqual(r["status"], "BLOCKED")

    def test_task_state_not_imported(self):
        self.env.make()
        self.env.p2_task(state="HANDED_OFF")
        r = self.env.validate()
        self.assertEqual(r["status"], "BLOCKED")
        self.assertIn("TASK_STATE", self.env.codes(r))

    def test_package_missing(self):
        self.assertEqual(self.env.validate()["status"], "BLOCKED")

    def test_p2_task_missing_is_only_a_warning(self):
        self.env.make()
        r = self.env.validate()
        self.assertEqual(r["status"], "PASS")
        self.assertIn("P2_TASK_MISSING", self.env.codes(r))


class TestRejections(Base):
    def assert_failed(self, code, **kw):
        pd = self.env.make(**kw)
        r = self.env.validate()
        self.assertEqual(r["status"], "FAILED", r["findings"])
        self.assertIn(code, self.env.codes(r))
        self.assertFalse(pd.exists(), "package must leave Review")
        self.assertEqual(len(self.env.rejected()), 1)
        self.assertTrue((self.env.rejected()[0] / "p4_report.json").is_file())
        return r

    def test_hash_mismatch(self):
        self.env.make()
        (self.env.pkg / "files/scripts/item.gd").write_text("tampered\n")
        r = self.env.validate()
        self.assertIn("HASH_MISMATCH", self.env.codes(r))
        self.assertFalse(self.env.pkg.exists())

    def test_unlisted_and_missing(self):
        self.env.make()
        (self.env.pkg / "files/scripts/extra.gd").write_text("x\n")
        (self.env.pkg / "files/scripts/item.gd").unlink()
        r = self.env.validate()
        self.assertTrue({"FILE_UNLISTED", "FILE_MISSING"} <= self.env.codes(r))

    def test_manifest_task_mismatch(self):
        self.assert_failed("MANIFEST_TASK_MISMATCH", mutate_manifest=lambda m: m.update(task_id="GDAF-20261220-0009"))

    def test_manifest_status(self):
        self.assert_failed("MANIFEST_STATUS", mutate_manifest=lambda m: m.update(status="REJECTED"))

    def test_package_hash_tampered(self):
        self.assert_failed("PACKAGE_HASH_MISMATCH", mutate_manifest=lambda m: m.update(package_sha256="0" * 64))

    def test_raw_result_altered(self):
        self.env.make()
        (self.env.pkg / "raw_result.txt").write_bytes(b"changed")
        self.assertIn("RAW_HASH_MISMATCH", self.env.codes(self.env.validate()))

    def test_g3_missing(self):
        self.assert_failed("G3_MISSING", approval=False)

    def test_g3_variants(self):
        for mut, code in [(lambda a: a.update(decision="PENDING"), "G3_NOT_APPROVED"),
                          (lambda a: a.update(approver="Claude"), "G3_APPROVER_INVALID"),
                          (lambda a: a.update(task_id="GDAF-20261220-0009"), "G3_MISMATCH"),
                          (lambda a: a.update(package_sha256="1" * 64), "G3_ARTIFACT_MISMATCH")]:
            shutil.rmtree(self.env.root / "04_Workspace/Review", ignore_errors=True)
            shutil.rmtree(self.env.root / "04_Workspace/Rejected", ignore_errors=True)
            self.env.make(mutate_approval=mut)
            self.assertIn(code, self.env.codes(self.env.validate()), code)

    def test_manifest_traversal_path(self):
        def mut(m):
            m["files"].append({"path": "../../evil.gd", "size": 1, "sha256": "2" * 64})
        self.assert_failed("PATH_UNSAFE", mutate_manifest=mut)
        self.assertFalse((self.env.tmp / "evil.gd").exists())

    def test_out_of_scope(self):
        self.assert_failed("OUT_OF_SCOPE", files={"other/a.gd": "x\n"})

    def test_denied_names_and_ext(self):
        for name in ("scripts/key.pem", "scripts/my_token.gd", "scripts/run.ps1", "scripts/a.png"):
            shutil.rmtree(self.env.root / "04_Workspace/Review", ignore_errors=True)
            shutil.rmtree(self.env.root / "04_Workspace/Rejected", ignore_errors=True)
            self.env.make(files={name: "x\n"})
            self.assertIn("DENIED_PATH", self.env.codes(self.env.validate()), name)

    def test_nul_byte(self):
        self.assert_failed("BINARY_IN_TEXT", files={"scripts/a.gd": b"ab\x00cd"})

    def test_secret_not_leaked(self):
        self.assert_failed("SECRET_PATTERN", files={"scripts/cfg.gd": 'var api_key = "abcd1234efgh5678ijkl"\n'})
        rep = (self.env.rejected()[0] / "p4_report.json").read_text()
        log = (self.env.root / "07_Logs/p4_audit.jsonl").read_text()
        self.assertNotIn("abcd1234efgh5678", rep + log)

    def test_unexpected_top_level(self):
        self.env.make()
        (self.env.pkg / "run.ps1").write_text("calc\n")
        self.assertIn("LAYOUT_UNEXPECTED", self.env.codes(self.env.validate()))

    def test_symlink(self):
        self.env.make()
        try:
            os.symlink(self.env.tmp, self.env.pkg / "files/scripts/lnk")
        except (OSError, NotImplementedError):
            self.skipTest("symlink not permitted on this system")
        self.assertIn("LINK_FOUND", self.env.codes(self.env.validate()))

    def test_too_large(self):
        self.assert_failed("TOO_LARGE", files={"scripts/big.gd": "x" * (256 * 1024 + 1)})

    def test_task_closed(self):
        self.env.make()
        self.env.p2_task(closed=True)
        self.assertIn("TASK_CLOSED", self.env.codes(self.env.validate()))

    def test_rejected_name_collision_is_unique(self):
        self.env.make(files={"other/a.gd": "x\n"})
        self.env.validate()
        self.env.make(files={"other/a.gd": "x\n"})
        self.env.validate()
        self.assertEqual(len(self.env.rejected()), 2)

    def test_bad_ids_do_not_touch_disk(self):
        for t, i in [("../x", IMP), (TASK, "../../x"), ("", IMP)]:
            r = validate.validate_package(self.env.root, t, i, baseline=self.env.base, scope=["scripts"])
            self.assertEqual(r["status"], "FAILED")


class TestCli(Base):
    def test_exit_codes(self):
        self.env.make()
        base = ["--root", str(self.env.root)]
        self.assertEqual(cli_main(base + ["validate", "--task", TASK, "--import-id", IMP,
                                          "--baseline", str(self.env.base), "--scope", "scripts"]), 0)
        self.assertEqual(cli_main(base + ["validate", "--task", TASK, "--import-id", IMP]), 2)
        self.assertEqual(cli_main(["check-path", "..\\x"]), 1)


if __name__ == "__main__":
    unittest.main()
