"""P3 <-> P2 link tests. P2 records are built here in the same shape P2 writes (checked against real P2 output
by scripts/Test-P3-P2Link.ps1, which uses the P2 PowerShell library itself)."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gdaf_bridge import cli, exporter, importer, p2link  # noqa: E402
from gdaf_bridge.audit import AuditLog  # noqa: E402

REPO = Path(__file__).resolve().parents[4]
REAL_TEMPLATE = REPO / "02_AI_Framework" / "Templates" / "Prompt_Template.md"
TID = "GDAF-20261220-0004"
SRC = "extends Node\nfunc add_item(): pass\n"
DOC = "# Design\nInventory holds items.\n"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def result(files, task_id=TID):
    out = f"GDAF-RESULT v1\ntask_id: {task_id}\nprovider: claude-free-manual\nsummary: s\n\n"
    for p, c in files:
        out += f"-----FILE: {p}-----\n{c}-----END FILE-----\n"
    return out


def build_p2(root: Path, project: Path | None = None, *, state="HANDED_OFF", provider="Claude_Manual",
             data_class="PROJECT", perm="P3", scope_in=("src/inventory.gd",), closed=False, paused=False,
             g2=True, label=None):
    """Write 03_Task_Manager/<TID>/{task.json,manifests/M001.json,audit.jsonl} plus the project files."""
    proj = project or root
    (proj / "src").mkdir(parents=True, exist_ok=True)
    (proj / "docs").mkdir(parents=True, exist_ok=True)
    (proj / "src" / "inventory.gd").write_bytes(SRC.encode())
    (proj / "docs" / "design.md").write_bytes(DOC.encode())
    files = [{"path": "docs/design.md", "size": len(DOC.encode()), "type": ".md", "sha256": sha(DOC.encode()), "change": "context"},
             {"path": "src/inventory.gd", "size": len(SRC.encode()), "type": ".gd", "sha256": sha(SRC.encode()), "change": "context"}]
    chash = p2link.context_hash_of(files)
    tdir = root / "03_Task_Manager" / TID
    (tdir / "manifests").mkdir(parents=True, exist_ok=True)
    manifest = {"schema_version": "1.0", "manifest_id": TID + "-M001", "task_id": TID, "change_id": "GDAF-CHG-20261220-0004",
                "provider": provider, "data_class": data_class,
                "project_root": label if label else (p2link.ROOT_LABEL if proj == root else str(proj)),
                "files": files, "excluded": [], "context_hash": chash, "validation_status": "CLEAN"}
    (tdir / "manifests" / "M001.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    approvals = [{"gate": "G1", "decision": "APPROVED", "approver": "Test Owner", "context_hash": None, "outcome": "USED"}]
    if g2:
        approvals.append({"gate": "G2", "decision": "APPROVED", "approver": "Test Owner", "context_hash": chash,
                          "scope_ref": "x", "seq": 6, "consumed_by_seq": 7, "outcome": "USED"})
    task = {"schema_version": "1.0", "id": TID, "change_id": "GDAF-CHG-20261220-0004", "change_class": "CODE",
            "title": "Inventory", "objective": "Add inventory", "project_id": "TEST", "task_type": "CODE",
            "scope_in": list(scope_in), "scope_out": ["UI"], "dependencies": [], "context_refs": ["src/inventory.gd"],
            "agent": "Gameplay Programmer", "provider": provider, "permission_level": perm, "data_class": data_class,
            "risk": "LOW",
            "acceptance_criteria": [{"id": 1, "text": "add works", "result": "PENDING", "evidence": ""},
                                    {"id": 2, "text": "remove missing does not crash", "result": "PENDING", "evidence": ""}],
            "state": state, "pause": {"active": paused}, "approvals": approvals,
            "context": {"current_manifest": "M001.json", "context_hash": chash, "built_at_seq": 4,
                        "project_root": manifest["project_root"]},
            "closed": closed, "audit_head": {"seq": 7, "hash": "ab" * 32}}
    (tdir / "task.json").write_text(json.dumps(task, indent=2), encoding="utf-8")
    (tdir / "audit.jsonl").write_text('{"seq":1,"note":"p2 chain placeholder"}\n', encoding="utf-8")
    return tdir


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        (self.root / "00_Governance").mkdir()
        tdir = self.root / "02_AI_Framework" / "Templates"
        tdir.mkdir(parents=True)
        if not REAL_TEMPLATE.is_file():
            self.skipTest("P2 Prompt_Template.md not found in the repo")
        (tdir / "Prompt_Template.md").write_bytes(REAL_TEMPLATE.read_bytes())
        self.tdir = build_p2(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def snapshot(self):
        return {str(p.relative_to(self.tdir)): p.read_bytes() for p in self.tdir.rglob("*")
                if p.is_file() and p.name != "bridge_audit.jsonl"}

    def edit_task(self, fn):
        p = self.tdir / "task.json"
        t = json.loads(p.read_text(encoding="utf-8"))
        fn(t)
        p.write_text(json.dumps(t), encoding="utf-8")

    def edit_manifest(self, fn):
        p = self.tdir / "manifests" / "M001.json"
        m = json.loads(p.read_text(encoding="utf-8"))
        fn(m)
        p.write_text(json.dumps(m), encoding="utf-8")


class TestLoad(Base):
    def test_ok_and_adaptation(self):
        c = p2link.load(self.root, TID)
        t = c.task
        self.assertEqual(t["task_id"], TID)
        self.assertEqual(t["allowed_paths"], ["src/inventory.gd"])
        self.assertEqual(t["acceptance_criteria"], ["add works", "remove missing does not crash"])
        self.assertEqual(t["p2"]["agent"], "Gameplay Programmer")
        self.assertEqual([f["path"] for f in c.files], ["docs/design.md", "src/inventory.gd"])
        self.assertEqual(c.project_root, self.root)

    def test_bom_tolerated(self):
        p = self.tdir / "task.json"
        p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes())
        self.assertEqual(p2link.load(self.root, TID).task["task_id"], TID)

    def test_wrong_states_refused(self):
        for st in ("PROPOSED", "APPROVED", "PREPARED", "IMPORTED", "VALIDATED", "INTEGRATED"):
            self.edit_task(lambda t, st=st: t.update(state=st))
            with self.assertRaises(p2link.P2LinkError, msg=st) as cm:
                p2link.load(self.root, TID)
            self.assertIn("HANDED_OFF", str(cm.exception))

    def test_other_refusals(self):
        cases = {
            "closed": lambda t: t.update(closed=True),
            "paused": lambda t: t.update(pause={"active": True}),
            "provider": lambda t: t.update(provider="Local_AI"),
            "confidential": lambda t: t.update(data_class="CONFIDENTIAL"),
            "perm": lambda t: t.update(permission_level="P0"),
            "schema": lambda t: t.update(schema_version="9.9"),
            "id": lambda t: t.update(id="GDAF-20261220-0099"),
            "no_scope": lambda t: t.update(scope_in=[]),
            "backslash_scope": lambda t: t.update(scope_in=["src\\inventory.gd"]),
            "traversal_scope": lambda t: t.update(scope_in=["../x.gd"]),
            "no_criteria": lambda t: t.update(acceptance_criteria=[]),
        }
        for name, fn in cases.items():
            with self.subTest(name):
                build_p2(self.root)                     # fresh, valid record
                self.edit_task(fn)
                with self.assertRaises(p2link.P2LinkError):
                    p2link.load(self.root, TID)

    def test_g2_missing_or_for_other_context(self):
        self.edit_task(lambda t: t.update(approvals=[a for a in t["approvals"] if a["gate"] != "G2"]))
        with self.assertRaises(p2link.P2LinkError) as cm:
            p2link.load(self.root, TID)
        self.assertIn("G2", str(cm.exception))
        self.edit_task(lambda t: t["approvals"].append({"gate": "G2", "decision": "APPROVED", "context_hash": "0" * 64}))
        with self.assertRaises(p2link.P2LinkError):
            p2link.load(self.root, TID)

    def test_manifest_tampering(self):
        self.edit_manifest(lambda m: m["files"][0].update(sha256="1" * 64))
        with self.assertRaises(p2link.P2LinkError) as cm:
            p2link.load(self.root, TID)
        self.assertIn("hash", str(cm.exception))

    def test_manifest_hash_differs_from_task(self):
        self.edit_manifest(lambda m: m.update(context_hash="2" * 64))
        with self.assertRaises(p2link.P2LinkError):
            p2link.load(self.root, TID)

    def test_manifest_missing_or_bad_name(self):
        (self.tdir / "manifests" / "M001.json").unlink()
        with self.assertRaises(p2link.P2LinkError):
            p2link.load(self.root, TID)

    def test_manifest_unsafe_path_and_extension(self):
        def bad_path(m):
            m["files"][0]["path"] = "../evil.gd"
        self.edit_manifest(bad_path)
        with self.assertRaises(p2link.P2LinkError):
            p2link.load(self.root, TID)

    def test_needs_review_is_only_a_warning(self):
        self.edit_manifest(lambda m: m.update(validation_status="NEEDS_REVIEW"))
        self.assertTrue(p2link.load(self.root, TID).warnings)

    def test_no_p2_record(self):
        with self.assertRaises(p2link.P2LinkError):
            p2link.load(self.root, "GDAF-20261220-0077")
        self.assertFalse(p2link.has_p2_task(self.root, "../etc"))
        self.assertIsNone(p2link.check_state(self.root, "GDAF-20261220-0077"))

    def test_bad_project_root(self):
        self.edit_manifest(lambda m: m.update(project_root="relative/dir"))
        with self.assertRaises(p2link.P2LinkError):
            p2link.load(self.root, TID)
        self.edit_manifest(lambda m: m.update(project_root=str(self.root / "does_not_exist")))
        with self.assertRaises(p2link.P2LinkError):
            p2link.load(self.root, TID)


class TestExportP2(Base):
    def test_export_fills_p2_template(self):
        before = self.snapshot()
        r = exporter.export_prompt_p2(self.root, TID)
        text = r["prompt"].read_text(encoding="utf-8")
        for must in (TID, "GDAF-CHG-20261220-0004", "Gameplay Programmer", "Add inventory", "- src/inventory.gd",
                     "- UI", "- add works", TID + "-M001", p2link.load(self.root, TID).context_hash,
                     "-----CONTEXT FILE: src/inventory.gd-----", "func add_item", "GDAF-RESULT v1",
                     "Quy tắc bất biến", "Đường dẫn được phép"):
            self.assertIn(must, text)
        self.assertNotIn("{{", text)
        self.assertNotIn("## FILE:", text)                 # the P2 result format was replaced
        self.assertNotIn("## NOTES", text)
        m = r["manifest"]
        self.assertEqual(m["p2"]["manifest_id"], TID + "-M001")
        self.assertEqual(len(m["p2"]["template_sha256"]), 64)
        self.assertEqual(before, self.snapshot(), "P3 must not modify any P2 file")
        self.assertTrue((self.tdir / "bridge_audit.jsonl").is_file())
        self.assertFalse((self.root / "07_Logs" / "audit.jsonl").exists())
        e = [json.loads(x) for x in (self.tdir / "bridge_audit.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(e[0]["event"], "PROMPT_EXPORTED")
        self.assertEqual(e[0]["details"]["p2_state"], "HANDED_OFF")
        self.assertEqual(e[0]["details"]["p2_audit_seq"], 7)
        self.assertTrue(AuditLog.for_task(self.root, TID).verify()[0])

    def test_versions_increment(self):
        a = exporter.export_prompt_p2(self.root, TID)["dir"].name
        b = exporter.export_prompt_p2(self.root, TID)["dir"].name
        self.assertEqual((a, b), ("v001", "v002"))

    def test_external_project_root(self):
        with tempfile.TemporaryDirectory() as ext:
            proj = Path(ext).resolve()
            build_p2(self.root, project=proj)
            text = exporter.export_prompt_p2(self.root, TID)["prompt"].read_text(encoding="utf-8")
            self.assertIn("func add_item", text)

    def test_changed_context_file_refused(self):
        (self.root / "src" / "inventory.gd").write_text(SRC + "# edited\n", encoding="utf-8")
        with self.assertRaises(exporter.ExportError) as cm:
            exporter.export_prompt_p2(self.root, TID)
        self.assertIn("changed since the P2 manifest", str(cm.exception))
        self.assertFalse((self.root / "04_Workspace" / "Prepared" / TID).exists())

    def test_secret_in_context_refused(self):
        secret = "pass" + "word = Sup3rS3cretValue99\n"
        (self.root / "docs" / "design.md").write_text(DOC + secret, encoding="utf-8")
        data = (self.root / "docs" / "design.md").read_bytes()
        self.edit_manifest(lambda m: m["files"][0].update(sha256=sha(data), size=len(data)))
        self.edit_manifest(lambda m: m.update(context_hash=p2link.context_hash_of(m["files"])))
        self.edit_task(lambda t: t["context"].update(context_hash=p2link.context_hash_of(
            json.loads((self.tdir / "manifests" / "M001.json").read_text(encoding="utf-8"))["files"])))
        self.edit_task(lambda t: t["approvals"][-1].update(context_hash=t["context"]["context_hash"]))
        with self.assertRaises(exporter.ExportError) as cm:
            exporter.export_prompt_p2(self.root, TID)
        self.assertIn("possible secret", str(cm.exception))
        self.assertNotIn("Sup3rS3cret", str(cm.exception))

    def test_state_refused(self):
        self.edit_task(lambda t: t.update(state="PREPARED"))
        with self.assertRaises(exporter.ExportError):
            exporter.export_prompt_p2(self.root, TID)

    def test_placeholder_like_text_in_context_is_not_expanded(self):
        data = ("# note {{TASK_ID}} {{CONTEXT_HASH}}\n").encode()
        (self.root / "docs" / "design.md").write_bytes(data)
        self.edit_manifest(lambda m: m["files"][0].update(sha256=sha(data), size=len(data)))
        newh = p2link.context_hash_of(json.loads((self.tdir / "manifests" / "M001.json").read_text(encoding="utf-8"))["files"])
        self.edit_manifest(lambda m: m.update(context_hash=newh))
        self.edit_task(lambda t: t["context"].update(context_hash=newh))
        self.edit_task(lambda t: t["approvals"][-1].update(context_hash=newh))
        text = exporter.export_prompt_p2(self.root, TID)["prompt"].read_text(encoding="utf-8")
        self.assertIn("# note {{TASK_ID}} {{CONTEXT_HASH}}", text)

    def test_template_drift_refused(self):
        tp = self.root / "02_AI_Framework" / "Templates" / "Prompt_Template.md"
        orig = tp.read_text(encoding="utf-8")
        tp.write_text(orig.replace("{{AGENT}}", "{{AGENT}} {{NEW_THING}}"), encoding="utf-8")
        with self.assertRaises(exporter.ExportError) as cm:
            exporter.export_prompt_p2(self.root, TID)
        self.assertIn("NEW_THING", str(cm.exception))
        tp.write_text(orig.replace("## Định dạng kết quả bắt buộc", "## Other heading"), encoding="utf-8")
        with self.assertRaises(exporter.ExportError):
            exporter.export_prompt_p2(self.root, TID)
        tp.write_text(orig.replace("=====", "-----"), encoding="utf-8")
        with self.assertRaises(exporter.ExportError):
            exporter.export_prompt_p2(self.root, TID)
        tp.unlink()
        with self.assertRaises(exporter.ExportError):
            exporter.export_prompt_p2(self.root, TID)

    def test_standalone_mode_cannot_bypass_p2(self):
        tf = self.root / "task.json"
        tf.write_text(json.dumps({
            "task_id": TID, "title": "t", "objective": "o", "scope_in": ["a"], "acceptance_criteria": ["c"],
            "allowed_paths": ["src/"], "data_class": "PROJECT", "permission_level": "P2"}), encoding="utf-8")
        with self.assertRaises(exporter.ExportError) as cm:
            exporter.export_prompt(self.root, tf, ["docs/design.md"])
        self.assertIn("--task-id", str(cm.exception))
        legacy = json.loads(tf.read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            importer.intake(self.root, legacy, result([("src/a.gd", "x\n")]).encode())


class TestImportPromoteP2(Base):
    def flow(self):
        info = p2link.load(self.root, TID)
        res = importer.intake(self.root, info.task, result([("src/inventory.gd", SRC + "# new\n")]).encode())
        return info, res

    def test_full_flow_leaves_p2_untouched(self):
        exporter.export_prompt_p2(self.root, TID)
        before = self.snapshot()
        info, res = self.flow()
        self.assertEqual(res.status, "VALIDATED", res.errors)
        dst = importer.promote(self.root, TID, res.import_id, "Test Owner", res.package_sha256[:12])
        self.assertTrue((dst / "approval_G3.json").is_file())
        self.assertEqual(before, self.snapshot())
        log = AuditLog.for_task(self.root, TID)
        self.assertTrue(log.verify()[0])
        ev = [json.loads(x)["event"] for x in log.path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(ev, ["PROMPT_EXPORTED", "RESULT_VALIDATED", "IMPORT_APPROVED_G3"])
        self.assertFalse((self.root / "07_Logs").exists())

    def test_out_of_scope_result_rejected(self):
        info = p2link.load(self.root, TID)
        res = importer.intake(self.root, info.task, result([("src/other.gd", "x\n")]).encode())
        self.assertEqual(res.status, "REJECTED")
        self.assertTrue(any("allowed_paths" in e for e in res.errors))

    def test_state_changed_after_export_blocks_import_promote_reject(self):
        info, res = self.flow()
        self.edit_task(lambda t: t.update(state="IMPORTED"))
        with self.assertRaises(ValueError):
            importer.promote(self.root, TID, res.import_id, "Test Owner", res.package_sha256[:12])
        with self.assertRaises(ValueError):
            importer.reject(self.root, TID, res.import_id, "Test Owner", "no")
        with self.assertRaises(ValueError):
            importer.intake(self.root, info.task, result([("src/inventory.gd", "x\n")]).encode())

    def test_closed_task_blocks_promote(self):
        info, res = self.flow()
        self.edit_task(lambda t: t.update(closed=True))
        with self.assertRaises(ValueError):
            importer.promote(self.root, TID, res.import_id, "Test Owner", res.package_sha256[:12])

    def test_p2_audit_chain_never_touched(self):
        before = (self.tdir / "audit.jsonl").read_bytes()
        exporter.export_prompt_p2(self.root, TID)
        info, res = self.flow()
        importer.reject(self.root, TID, res.import_id, "Test Owner", "not good")
        self.assertEqual((self.tdir / "audit.jsonl").read_bytes(), before)

    def test_standalone_task_still_uses_legacy_log(self):
        # a Task without P2 record keeps the old behaviour (07_Logs)
        other = "GDAF-20261220-0090"
        task = {"task_id": other, "title": "t", "objective": "o", "scope_in": ["a"], "scope_out": [],
                "acceptance_criteria": ["c"], "allowed_paths": ["game/"], "data_class": "PROJECT", "permission_level": "P2"}
        importer.intake(self.root, task, result([("game/a.gd", "x\n")], task_id=other).encode())
        self.assertTrue((self.root / "07_Logs" / "audit.jsonl").is_file())


class TestCliP2(Base):
    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--root", str(self.root), *argv])
        return code, out.getvalue()

    def test_export_import_promote_hints(self):
        code, out = self.run_cli("export", "--task-id", TID)
        self.assertEqual(code, 0, out)
        self.assertIn("import --task-id " + TID, out)
        rf = self.root / "result.txt"
        rf.write_text(result([("src/inventory.gd", SRC + "# new\n")]), encoding="utf-8")
        code, out = self.run_cli("import", "--task-id", TID, "--file", str(rf))
        self.assertEqual(code, 0, out)
        imp = [ln for ln in out.splitlines() if ln.startswith("[VALIDATED]")][0].split("import_id=")[1]
        conf = [ln for ln in out.splitlines() if "confirm (first 12" in ln][0].split(": ")[-1].strip()
        code, out = self.run_cli("promote", "--task-id", TID, "--import-id", imp, "--approver", "Test Owner", "--confirm", conf)
        self.assertEqual(code, 0, out)
        self.assertIn("Set-GDAFTaskGate.ps1 -TaskId " + TID + " -Gate G3", out)
        self.assertIn("Set-GDAFTaskState.ps1 -TaskId " + TID + " -To IMPORTED", out)
        self.assertIn("does NOT change the P2 Task", out)
        code, out = self.run_cli("verify-audit", "--task-id", TID)
        self.assertEqual(code, 0)
        self.assertIn("3 entries", out)

    def test_argument_errors(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_cli("export", "--task-id", TID, "--task", "x.json")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_cli("export")
        code, out = self.run_cli("export", "--task-id", TID, "--context", "a.md")
        self.assertEqual(code, 2)
        self.assertIn("[ERROR]", out)

    def test_wrong_state_message(self):
        self.edit_task(lambda t: t.update(state="PREPARED"))
        code, out = self.run_cli("export", "--task-id", TID)
        self.assertEqual(code, 2)
        self.assertIn("HANDED_OFF", out)


if __name__ == "__main__":
    unittest.main()
