"""Extra P4 tests: manifest reader, G3 approval check and P2 task loader (gdaf_p4.contract)."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import IMP, TASK, Env, sha  # noqa: E402

from gdaf_p4 import contract  # noqa: E402
from gdaf_p4.policy import load_config  # noqa: E402

CFG = load_config()


class Base(unittest.TestCase):
    def setUp(self):
        self.env = Env()
        self.addCleanup(self.env.cleanup)

    def manifest(self, **kw):
        pkg = self.env.make(**kw)
        F = []
        m, entries = contract.read_manifest(pkg, TASK, IMP, F, CFG)
        return pkg, m, entries, F

    def codes(self, F):
        return {f.code for f in F}


class ReadManifest(Base):
    def test_valid_package_has_no_findings(self):
        _, m, entries, F = self.manifest()
        self.assertEqual(F, [])
        self.assertEqual({e["path"] for e in entries}, {"scripts/inventory.gd", "scripts/item.gd"})
        self.assertEqual(m["task_id"], TASK)

    def test_bom_is_tolerated(self):
        _, _, _, F = self.manifest(bom=True)
        self.assertEqual(F, [])

    def test_manifest_missing(self):
        pkg = self.env.make()
        (pkg / "manifest.json").unlink()
        F = []
        m, entries = contract.read_manifest(pkg, TASK, IMP, F, CFG)
        self.assertEqual((m, entries), (None, []))
        self.assertEqual(self.codes(F), {"MANIFEST_MISSING"})

    def test_manifest_not_json_or_not_object(self):
        for body in (b"{not json", b"[]", b"\xff\xfe\x00bad", b"42"):
            pkg = self.env.make()
            (pkg / "manifest.json").write_bytes(body)
            F = []
            self.assertEqual(contract.read_manifest(pkg, TASK, IMP, F, CFG), (None, []), body)
            self.assertEqual(self.codes(F), {"MANIFEST_INVALID"}, body)

    def test_header_mismatches(self):
        cases = {
            "MANIFEST_SCHEMA": lambda m: m.update(schema="2"),
            "MANIFEST_TASK_MISMATCH": lambda m: m.update(task_id="GDAF-20261220-0099"),
            "MANIFEST_IMPORT_MISMATCH": lambda m: m.update(import_id="imp-20261220T010203Z-ffffffff"),
            "MANIFEST_STATUS": lambda m: m.update(status="QUARANTINED"),
        }
        for code, mutate in cases.items():
            _, _, _, F = self.manifest(mutate_manifest=mutate)
            self.assertIn(code, self.codes(F), code)

    def test_bad_hash_fields(self):
        for key in ("package_sha256", "raw_sha256"):
            _, _, _, F = self.manifest(mutate_manifest=lambda m, k=key: m.update({k: "XYZ"}))
            self.assertIn("MANIFEST_FIELD", self.codes(F), key)

    def test_files_must_be_a_non_empty_list(self):
        for bad in ([], None, "x", {}):
            _, _, entries, F = self.manifest(mutate_manifest=lambda m, b=bad: m.update(files=b))
            self.assertIn("MANIFEST_FILES", self.codes(F), repr(bad))
            self.assertEqual(entries, [])

    def test_too_many_files(self):
        many = {f"scripts/f{i}.gd": "extends Node\n" for i in range(CFG["max_files"] + 1)}
        _, _, entries, F = self.manifest(files=many)
        self.assertIn("TOO_MANY_FILES", self.codes(F))
        self.assertEqual(entries, [])

    def test_entry_not_an_object(self):
        _, _, _, F = self.manifest(mutate_manifest=lambda m: m["files"].append("scripts/x.gd"))
        self.assertIn("MANIFEST_ENTRY", self.codes(F))

    def test_unsafe_and_non_canonical_paths(self):
        for bad in ("../evil.gd", "/abs.gd", "a//b.gd", "scripts\\win.gd", "C:/x.gd"):
            _, _, _, F = self.manifest(mutate_manifest=lambda m, b=bad: m["files"][0].update(path=b))
            self.assertIn("PATH_UNSAFE", self.codes(F), bad)

    def test_bad_size_or_entry_hash(self):
        for patch in ({"size": -1}, {"size": True}, {"size": "3"}, {"size": 1.5}, {"sha256": "nothex"}):
            _, _, _, F = self.manifest(mutate_manifest=lambda m, p=patch: m["files"][0].update(p))
            self.assertIn("MANIFEST_ENTRY", self.codes(F), patch)

    def test_duplicate_path_is_case_insensitive(self):
        def dup(m):
            e = dict(m["files"][0])
            e["path"] = e["path"].upper().replace("SCRIPTS/", "scripts/").replace(".GD", ".gd").replace(
                "INVENTORY", "Inventory")
            m["files"].append(e)
        _, _, _, F = self.manifest(mutate_manifest=dup)
        self.assertIn("DUPLICATE_PATH", self.codes(F))

    def test_package_hash_must_match_file_list(self):
        _, _, _, F = self.manifest(mutate_manifest=lambda m: m.update(package_sha256=sha(b"other")))
        self.assertIn("PACKAGE_HASH_MISMATCH", self.codes(F))

    def test_raw_result_missing_or_changed(self):
        pkg = self.env.make()
        (pkg / "raw_result.txt").write_bytes(b"tampered")
        F = []
        contract.read_manifest(pkg, TASK, IMP, F, CFG)
        self.assertEqual(self.codes(F), {"RAW_HASH_MISMATCH"})
        (pkg / "raw_result.txt").unlink()
        F = []
        contract.read_manifest(pkg, TASK, IMP, F, CFG)
        self.assertEqual(self.codes(F), {"RAW_MISSING"})


class CheckG3(Base):
    def run_g3(self, pkg, manifest):
        F = []
        contract.check_g3(pkg, TASK, IMP, manifest, F, CFG)
        return F

    def test_valid_approval(self):
        pkg, m, _, _ = self.manifest()
        self.assertEqual(self.run_g3(pkg, m), [])

    def test_approval_missing(self):
        pkg, m, _, _ = self.manifest(approval=False)
        self.assertEqual(self.codes(self.run_g3(pkg, m)), {"G3_MISSING"})

    def test_approval_not_json_object(self):
        pkg, m, _, _ = self.manifest()
        for body in ("nope", "[]", "7"):
            (pkg / "approval_G3.json").write_text(body)
            self.assertEqual(self.codes(self.run_g3(pkg, m)), {"G3_INVALID"}, body)

    def test_decision_must_be_approved(self):
        pkg, m, _, _ = self.manifest(mutate_approval=lambda a: a.update(decision="REJECTED"))
        self.assertIn("G3_NOT_APPROVED", self.codes(self.run_g3(pkg, m)))

    def test_ai_like_or_empty_approver_is_refused(self):
        for who in ("Claude", "ChatGPT", "orchestrator", "AI Agent", "", "   ", None, 5):
            pkg, m, _, _ = self.manifest(mutate_approval=lambda a, w=who: a.update(approver=w))
            self.assertIn("G3_APPROVER_INVALID", self.codes(self.run_g3(pkg, m)), repr(who))

    def test_approval_bound_to_other_task_or_import(self):
        pkg, m, _, _ = self.manifest(mutate_approval=lambda a: a.update(task_id="GDAF-20261220-0099"))
        self.assertIn("G3_MISMATCH", self.codes(self.run_g3(pkg, m)))
        pkg, m, _, _ = self.manifest(mutate_approval=lambda a: a.update(import_id="imp-20261220T010203Z-ffffffff"))
        self.assertIn("G3_MISMATCH", self.codes(self.run_g3(pkg, m)))

    def test_approval_bound_to_other_package_hash(self):
        pkg, m, _, _ = self.manifest(mutate_approval=lambda a: a.update(package_sha256=sha(b"x")))
        self.assertIn("G3_ARTIFACT_MISMATCH", self.codes(self.run_g3(pkg, m)))

    def test_hash_check_skipped_without_manifest(self):
        pkg, _, _, _ = self.manifest(mutate_approval=lambda a: a.update(package_sha256=sha(b"x")))
        self.assertEqual(self.run_g3(pkg, None), [])


class LoadTask(Base):
    def load(self):
        F = []
        return contract.load_task(self.env.root, TASK, F), F

    def test_missing_task_is_only_a_warning(self):
        t, F = self.load()
        self.assertIsNone(t)
        self.assertEqual([(f.level, f.code) for f in F], [("WARN", "P2_TASK_MISSING")])

    def test_valid_task(self):
        self.env.p2_task()
        t, F = self.load()
        self.assertEqual(F, [])
        self.assertEqual(t["state"], "IMPORTED")

    def test_invalid_json(self):
        d = self.env.root / "03_Task_Manager" / TASK
        d.mkdir(parents=True)
        (d / "task.json").write_text("{oops")
        t, F = self.load()
        self.assertIsNone(t)
        self.assertEqual(self.codes(F), {"TASK_INVALID"})

    def test_id_mismatch_closed_and_wrong_state(self):
        self.env.p2_task(state="HANDED_OFF", closed=True, id="GDAF-20261220-0099")
        _, F = self.load()
        self.assertEqual(self.codes(F), {"TASK_MISMATCH", "TASK_CLOSED", "TASK_STATE"})
        self.assertEqual({f.level for f in F if f.code == "TASK_STATE"}, {"BLOCKED"})


class TrailingNewlineIds(Base):
    """'$' also matches before a final newline; entry points must use fullmatch (regression)."""

    def test_validate_package_rejects_id_with_trailing_newline(self):
        self.env.make()
        ok = self.env.validate()
        self.assertNotIn("ID_INVALID", self.codes_of(ok))
        for task, imp in ((TASK + "\n", IMP), (TASK, IMP + "\n")):
            res = self.env.validate(task=task, imp=imp)
            self.assertIn("ID_INVALID", self.codes_of(res), repr((task, imp)))

    def test_sandbox_helpers_reject_id_with_trailing_newline(self):
        from gdaf_p4 import validate
        from gdaf_p4.pathsafe import PathViolation
        with self.assertRaises(PathViolation):
            validate.init_sandbox(self.env.root, TASK + "\n")
        with self.assertRaises(PathViolation):
            validate.sandbox_resolve(self.env.root, TASK + "\n", "a.gd")

    def test_sha_fields_reject_trailing_newline(self):
        _, _, _, F = self.manifest(mutate_manifest=lambda m: m.update(raw_sha256=m["raw_sha256"] + "\n"))
        self.assertIn("MANIFEST_FIELD", self.codes(F))

    @staticmethod
    def codes_of(res):
        return {f["code"] for f in res["findings"]}


class Helpers(unittest.TestCase):
    def test_finding_as_dict(self):
        f = contract.Finding("FAIL", "C", "m", "p")
        self.assertEqual(f.as_dict(), {"level": "FAIL", "code": "C", "msg": "m", "path": "p"})

    def test_clip_limits_length(self):
        self.assertLessEqual(len(contract.clip("x" * 500)), 90)

    def test_id_patterns(self):
        self.assertTrue(contract.TASK_ID_RE.fullmatch("GDAF-20261221-0001"))
        self.assertFalse(contract.TASK_ID_RE.fullmatch("GDAF-20261221-001"))
        self.assertTrue(contract.IMPORT_ID_RE.fullmatch("imp-20261221T032114Z-98b7737e"))
        self.assertTrue(contract.IMPORT_ID_RE.fullmatch("imp-20261221T032114Z-98b7737e-2"))
        self.assertFalse(contract.IMPORT_ID_RE.fullmatch("imp-20261221T032114Z-XYZ"))

    def test_package_hash_is_order_independent_and_task_bound(self):
        a = {"path": "a.gd", "sha256": sha(b"a")}
        b = {"path": "b.gd", "sha256": sha(b"b")}
        self.assertEqual(contract.package_sha256(TASK, [a, b]), contract.package_sha256(TASK, [b, a]))
        self.assertNotEqual(contract.package_sha256(TASK, [a, b]), contract.package_sha256("GDAF-20261221-0002", [a, b]))

    def test_sha256_file_matches_bytes(self, ):
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(b"x" * 200000)
        self.addCleanup(Path(fh.name).unlink)
        self.assertEqual(contract.sha256_file(fh.name), sha(b"x" * 200000))
        self.assertEqual(json.loads(json.dumps(contract.sha256_bytes(b""))), sha(b""))


if __name__ == "__main__":
    unittest.main()
