"""Builds a throwaway GDAF root and P3-format packages (as left in Review by gdaf_bridge promote)."""
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TASK = "GDAF-20261220-0003"
IMP = "imp-20261220T010203Z-abcd1234"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def package_hash(task, entries):
    body = task + "\n" + "\n".join(f"{e['path']}\t{e['sha256']}" for e in sorted(entries, key=lambda x: x["path"]))
    return sha(body.encode("utf-8"))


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
                  "07_Logs", "03_Task_Manager", "00_Governance", "scripts"]:
            (self.root / d).mkdir(parents=True)
        self.base = self.tmp / "project"
        (self.base / "scripts").mkdir(parents=True)
        (self.base / "scripts/inventory.gd").write_text("extends Node\nvar count = 1\n")

    def cleanup(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    @property
    def pkg(self):
        return self.root / "04_Workspace/Review" / TASK / IMP

    def make(self, files=None, mutate_manifest=None, mutate_approval=None, task=TASK, imp=IMP, bom=False,
             raw=b"GDAF-RESULT v1\n", approval=True):
        files = files if files is not None else {"scripts/inventory.gd": "extends Node\nvar count = 2\n",
                                                 "scripts/item.gd": "extends Node\n"}
        pd = self.root / "04_Workspace/Review" / task / imp
        entries = []
        for rel, content in files.items():
            data = content if isinstance(content, bytes) else content.encode()
            fp = pd / "files" / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(data)
            entries.append({"path": rel, "size": len(data), "sha256": sha(data)})
        (pd / "raw_result.txt").write_bytes(raw)
        m = {"schema": "1", "task_id": task, "import_id": imp, "status": "VALIDATED", "source": "paste",
             "provider": "claude-free-manual", "summary": "test", "raw_sha256": sha(raw),
             "package_sha256": package_hash(task, entries), "files": entries, "warnings": [], "next": ""}
        if mutate_manifest:
            mutate_manifest(m)
        text = json.dumps(m, indent=2)
        (pd / "manifest.json").write_bytes((b"\xef\xbb\xbf" if bom else b"") + text.encode())
        (pd / "validation_report.json").write_text('{"status": "VALIDATED", "errors": [], "warnings": []}')
        if approval:
            a = {"gate": "G3 Import approval", "decision": "APPROVED", "approver": "Nguyen Van A",
                 "ts": "2026-12-20T00:00:00Z", "task_id": task, "import_id": imp,
                 "package_sha256": m["package_sha256"]}
            if mutate_approval:
                mutate_approval(a)
            (pd / "approval_G3.json").write_text(json.dumps(a))
        return pd

    def p2_task(self, state="IMPORTED", scope_in=("scripts",), project_root=None, **extra):
        d = self.root / "03_Task_Manager" / TASK
        d.mkdir(parents=True, exist_ok=True)
        t = {"id": TASK, "state": state, "scope_in": scope_in if isinstance(scope_in, str) else list(scope_in), "closed": False,
             "context": {"project_root": str(project_root or self.base)}}
        t.update(extra)
        (d / "task.json").write_text(json.dumps(t), encoding="utf-8")

    def validate(self, baseline=True, scope=("scripts",), task=TASK, imp=IMP):
        from gdaf_p4 import validate
        return validate.validate_package(self.root, task, imp, baseline=self.base if baseline else None,
                                         scope=list(scope) if scope else None)

    @staticmethod
    def codes(res):
        return {f["code"] for f in res["findings"]}

    def rejected(self):
        d = self.root / "04_Workspace/Rejected" / TASK
        return list(d.iterdir()) if d.exists() else []
