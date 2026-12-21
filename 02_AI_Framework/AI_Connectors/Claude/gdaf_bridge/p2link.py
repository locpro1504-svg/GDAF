"""Read-only link to the P2 Task Manager (03_Task_Manager). P3 never writes P2 files.

P2 is the source of truth for Task data, context manifests, task state and gates. This module reads
03_Task_Manager/<ID>/task.json and manifests/Mnnn.json, checks that the Task is in a state where P3 may act,
and adapts the record to the small dict shape the rest of P3 already uses.

What P3 does NOT do (by design):
- It does not change the Task state and does not record gates. The human does that with the P2 tools
  (Set-GDAFTaskGate.ps1 / Set-GDAFTaskState.ps1); P3 prints the next commands.
- It does not append to the P2 audit.jsonl (see audit.AuditLog.for_task).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import config, safety

TASK_DIR = "03_Task_Manager"
TEMPLATE_REL = "02_AI_Framework/Templates/Prompt_Template.md"   # GDAF-TPL-002 (P2)
ROOT_LABEL = "<gdaf-root>"                                      # what P2 writes when the project root is the GDAF root
P2_SCHEMA = "1.0"
REQUIRED_STATE = "HANDED_OFF"       # G2 approved and context verified by P2; the human sends the prompt from here
PROVIDER = "Claude_Manual"
MANIFEST_RE = re.compile(r"^M\d{3}\.json$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


class P2LinkError(Exception):
    def __init__(self, problems):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


@dataclass
class P2Context:
    task: dict                  # adapted to the P3 shape (task_id, title, objective, ..., allowed_paths, p2)
    p2: dict                    # raw P2 task.json (read-only)
    manifest: dict              # raw P2 manifest (read-only)
    manifest_id: str
    context_hash: str
    project_root: Path
    files: list = field(default_factory=list)       # [{path, size, sha256}] from the manifest
    warnings: list = field(default_factory=list)


def task_json_path(root, task_id) -> Path:
    if not isinstance(task_id, str) or not config.TASK_ID_RE.fullmatch(task_id):
        raise P2LinkError("task_id must look like GDAF-YYYYMMDD-XXXX")
    return Path(root) / TASK_DIR / task_id / "task.json"


def has_p2_task(root, task_id) -> bool:
    try:
        return task_json_path(root, task_id).is_file()
    except P2LinkError:
        return False


def _read_json(p: Path) -> dict:
    try:
        obj = json.loads(Path(p).read_text(encoding="utf-8-sig"))     # P2 on PS 5.1 may write a BOM
    except (OSError, ValueError) as e:                                 # UnicodeDecodeError is a ValueError
        raise P2LinkError(f"cannot read {Path(p).name}: {e}")
    if not isinstance(obj, dict):
        raise P2LinkError(f"{Path(p).name} is not a JSON object")
    return obj


def _header_problems(p2: dict, task_id: str, expect_state: str) -> list[str]:
    p = []
    if p2.get("schema_version") != P2_SCHEMA:
        p.append(f"unsupported P2 schema_version {p2.get('schema_version')!r} (expected {P2_SCHEMA!r})")
    if p2.get("id") != task_id:
        p.append("task.json id differs from the requested task")
    if p2.get("closed") is True:
        p.append("task is closed")
    pause = p2.get("pause")
    if isinstance(pause, dict) and pause.get("active") is True:
        p.append("task is paused (resume it with Set-GDAFTaskPause.ps1 first)")
    if p2.get("state") != expect_state:
        p.append(f"P2 state is {p2.get('state')!r}; expected {expect_state}. "
                 "Record G2 (Set-GDAFTaskGate) and move PREPARED -> HANDED_OFF with the P2 tools first")
    return p


def check_state(root, task_id, expect_state: str = REQUIRED_STATE):
    """Light check used by import/promote. Returns None when there is no P2 record (standalone mode)."""
    if not has_p2_task(root, task_id):
        return None
    p2 = _read_json(task_json_path(root, task_id))
    probs = _header_problems(p2, task_id, expect_state)
    if probs:
        raise P2LinkError(probs)
    return p2


def context_hash_of(files: list[dict]) -> str:
    """Same formula as P2 New-GdafManifest: sha256 of 'path:sha256' lines joined by LF, in manifest order."""
    canon = "\n".join(f"{f['path']}:{f['sha256']}" for f in files)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def project_root_of(root: Path, label) -> Path:
    if label == ROOT_LABEL:
        return Path(root).resolve()
    if not isinstance(label, str) or not label.strip():
        raise P2LinkError("manifest project_root is empty")
    p = Path(label)
    if not p.is_absolute():
        raise P2LinkError(f"manifest project_root is neither {ROOT_LABEL!r} nor an absolute path")
    if not p.is_dir():
        raise P2LinkError(f"project root from the manifest does not exist: {label}")
    return p.resolve()


def load(root, task_id: str, expect_state: str = REQUIRED_STATE) -> P2Context:
    """Read and check the P2 Task and its current manifest. Raises P2LinkError listing every problem found."""
    root = Path(root).resolve()
    tj = task_json_path(root, task_id)
    if not tj.is_file():
        raise P2LinkError(f"no P2 task record at {TASK_DIR}/{task_id}/task.json "
                          "(create it with New-GDAFTask.ps1, or use the standalone --task file)")
    p2 = _read_json(tj)
    probs = _header_problems(p2, task_id, expect_state)

    if p2.get("provider") != PROVIDER:
        probs.append(f"provider is {p2.get('provider')!r}; P3 serves only {PROVIDER!r}")
    if p2.get("data_class") not in config.DATA_CLASSES_SENDABLE:
        probs.append("data_class must be PUBLIC or PROJECT (CONFIDENTIAL/SECRET are not sent to external providers)")
    if p2.get("permission_level") not in config.PERMISSION_LEVELS:
        probs.append("permission_level must be P1, P2 or P3 (AI never exceeds P3)")
    for k in ("title", "objective", "agent"):
        if not str(p2.get(k, "")).strip():
            probs.append(f"missing {k}")

    scope_in = p2.get("scope_in")
    if not isinstance(scope_in, list) or not scope_in or not all(isinstance(x, str) and x.strip() for x in scope_in):
        probs.append("scope_in must be a non-empty list of strings")
        scope_in = []
    for ap in scope_in:
        base = ap[:-1] if ap.endswith("/") else ap
        pr = safety.check_rel_path(base)
        if pr:
            probs.append(f"scope_in entry {ap!r}: {pr[0]} (P3 uses scope_in as the allowed paths: "
                         "a file path, or a folder ending with '/', relative to the project root)")
    scope_out = p2.get("scope_out", [])
    if not isinstance(scope_out, list) or not all(isinstance(x, str) for x in scope_out):
        probs.append("scope_out must be a list of strings")
        scope_out = []

    ac = p2.get("acceptance_criteria")
    criteria = []
    if not isinstance(ac, list) or not ac:
        probs.append("acceptance_criteria must be a non-empty list")
    else:
        for c in ac:
            txt = c.get("text") if isinstance(c, dict) else c
            if not isinstance(txt, str) or not txt.strip():
                probs.append("acceptance_criteria entry without text")
                break
            criteria.append(txt)

    ctx = p2.get("context") if isinstance(p2.get("context"), dict) else {}
    cur, chash = ctx.get("current_manifest"), ctx.get("context_hash")
    if not isinstance(cur, str) or not MANIFEST_RE.fullmatch(cur):
        probs.append("no current context manifest in task.json (build one with New-GDAFManifest.ps1)")
    if not isinstance(chash, str) or not SHA_RE.fullmatch(chash):
        probs.append("task.json has no valid context_hash")

    # G2 must be bound to exactly this context (P2 enforces it at the HANDED_OFF transition; re-checked here)
    g2 = [a for a in (p2.get("approvals") or []) if isinstance(a, dict)
          and a.get("gate") == "G2" and a.get("decision") == "APPROVED" and a.get("context_hash") == chash]
    if chash and not g2:
        probs.append("no APPROVED G2 decision bound to the current context hash")

    manifest, files, warnings, project_root = {}, [], [], Path(root)
    if isinstance(cur, str) and MANIFEST_RE.fullmatch(cur):
        mp = tj.parent / "manifests" / cur
        if not mp.is_file():
            probs.append(f"manifest {cur} not found")
        else:
            manifest = _read_json(mp)
            if manifest.get("task_id") != task_id:
                probs.append("manifest task_id differs from the task")
            if manifest.get("context_hash") != chash:
                probs.append("manifest context_hash differs from task.json (manifest changed after G2?)")
            mf = manifest.get("files")
            if not isinstance(mf, list) or not mf:
                probs.append("manifest has no files")
            else:
                seen = set()
                for i, f in enumerate(mf):
                    path = f.get("path") if isinstance(f, dict) else None
                    sha, size = (f.get("sha256"), f.get("size")) if isinstance(f, dict) else (None, None)
                    if not isinstance(path, str) or safety.check_rel_path(path):
                        probs.append(f"manifest files[{i}]: unsafe or missing path")
                        continue
                    fn = safety.check_file_name(path)
                    if fn:
                        probs.append(f"manifest file {path!r}: {fn[0]} (rebuild the manifest without it)")
                        continue
                    if (not isinstance(sha, str) or not SHA_RE.fullmatch(sha)
                            or not isinstance(size, int) or isinstance(size, bool) or size < 0):
                        probs.append(f"manifest file {path!r}: size/sha256 invalid")
                        continue
                    if path.lower() in seen:
                        probs.append(f"manifest file {path!r}: duplicate path")
                        continue
                    seen.add(path.lower())
                    files.append({"path": path, "size": size, "sha256": sha})
                if len(files) == len(mf) and chash and context_hash_of(files) != chash:
                    probs.append("recomputed context hash differs from the manifest (manifest edited by hand?)")
            if manifest.get("validation_status") != "CLEAN":
                warnings.append(f"manifest validation_status is {manifest.get('validation_status')!r}: "
                                "files were excluded as suspected secrets; review them (see the manifest)")
            try:
                project_root = project_root_of(root, manifest.get("project_root"))
            except P2LinkError as e:
                probs += e.problems

    if probs:
        raise P2LinkError(probs)

    task = {
        "task_id": task_id, "title": p2["title"], "objective": p2["objective"],
        "scope_in": list(scope_in), "scope_out": list(scope_out), "acceptance_criteria": criteria,
        "allowed_paths": list(scope_in),                      # same convention P4 uses (scope_in = allowed paths)
        "data_class": p2["data_class"], "permission_level": p2["permission_level"],
        "p2": {"change_id": p2.get("change_id") or "", "agent": p2["agent"], "manifest_id": manifest.get("manifest_id", ""),
               "context_hash": chash, "state": p2.get("state")},
    }
    return P2Context(task=task, p2=p2, manifest=manifest, manifest_id=str(manifest.get("manifest_id", "")),
                     context_hash=chash, project_root=project_root, files=files, warnings=warnings)
