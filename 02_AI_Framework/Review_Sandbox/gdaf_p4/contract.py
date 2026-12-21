"""Readers for the P3 package and the P2 task record. Pure checks, no writes."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from .pathsafe import PathViolation, is_link_or_reparse, normalize_rel
from .policy import approver_ok

TASK_ID_RE = re.compile(r"^GDAF-\d{8}-\d{4}$")                       # same as gdaf_bridge.config
IMPORT_ID_RE = re.compile(r"^imp-\d{8}T\d{6}Z-[0-9a-f]{8}(-\d+)?$")   # same as gdaf_bridge.config
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass
class Finding:
    level: str  # FAIL | BLOCKED | WARN
    code: str
    msg: str
    path: str | None = None

    def as_dict(self):
        return {"level": self.level, "code": self.code, "msg": self.msg, "path": self.path}


def clip(s, n=90):
    return repr(s)[:n]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def package_sha256(task_id: str, files: list) -> str:
    """Same formula as gdaf_bridge.importer.package_sha256."""
    body = task_id + "\n" + "\n".join(f"{f['path']}\t{f['sha256']}" for f in sorted(files, key=lambda x: x["path"]))
    return sha256_bytes(body.encode("utf-8"))


def read_json(p: Path):
    """UTF-8, BOM tolerated (Windows PowerShell 5.1 writes a BOM with -Encoding UTF8)."""
    return json.loads(p.read_text(encoding="utf-8-sig"))


def read_manifest(pkg: Path, task_id: str, import_id: str, F: list, cfg: dict):
    mp = pkg / "manifest.json"
    if not mp.is_file() or is_link_or_reparse(mp):
        F.append(Finding("FAIL", "MANIFEST_MISSING", "manifest.json missing or not a regular file"))
        return None, []
    try:
        m = read_json(mp)
        if not isinstance(m, dict):
            raise ValueError
    except (UnicodeDecodeError, ValueError):
        F.append(Finding("FAIL", "MANIFEST_INVALID", "manifest.json is not a valid UTF-8 JSON object"))
        return None, []
    if str(m.get("schema")) != "1":
        F.append(Finding("FAIL", "MANIFEST_SCHEMA", "unsupported manifest schema"))
    if m.get("task_id") != task_id:
        F.append(Finding("FAIL", "MANIFEST_TASK_MISMATCH", "manifest task_id differs from the requested task"))
    if m.get("import_id") != import_id:
        F.append(Finding("FAIL", "MANIFEST_IMPORT_MISMATCH", "manifest import_id differs from the folder"))
    if m.get("status") != "VALIDATED":
        F.append(Finding("FAIL", "MANIFEST_STATUS", "manifest status is not VALIDATED"))
    for k in ("package_sha256", "raw_sha256"):
        if not SHA_RE.fullmatch(str(m.get(k))):
            F.append(Finding("FAIL", "MANIFEST_FIELD", f"{k} must be 64 lowercase hex"))
    files = m.get("files")
    entries, seen = [], set()
    if not isinstance(files, list) or not files:
        F.append(Finding("FAIL", "MANIFEST_FILES", "files must be a non-empty list"))
        return m, entries
    if len(files) > cfg["max_files"]:
        F.append(Finding("FAIL", "TOO_MANY_FILES", f"more than {cfg['max_files']} files"))
        return m, entries
    for i, e in enumerate(files):
        label = f"files[{i}]"
        if not isinstance(e, dict):
            F.append(Finding("FAIL", "MANIFEST_ENTRY", f"{label} is not an object"))
            continue
        raw = e.get("path")
        try:
            norm = normalize_rel(raw)
        except PathViolation as ex:
            F.append(Finding("FAIL", "PATH_UNSAFE", f"{label}: {ex}", clip(raw)))
            continue
        if norm != raw:
            F.append(Finding("FAIL", "PATH_UNSAFE", f"{label}: path is not canonical", clip(raw)))
            continue
        size, sha = e.get("size"), e.get("sha256")
        if not SHA_RE.fullmatch(str(sha)) or not isinstance(size, int) or isinstance(size, bool) or size < 0:
            F.append(Finding("FAIL", "MANIFEST_ENTRY", f"{label}: size/sha256 invalid", norm))
            continue
        if norm.lower() in seen:
            F.append(Finding("FAIL", "DUPLICATE_PATH", f"{label}: duplicate path (case-insensitive)", norm))
            continue
        seen.add(norm.lower())
        entries.append({"path": norm, "size": size, "sha256": sha})
    if len(entries) == len(files) and SHA_RE.fullmatch(str(m.get("package_sha256"))):
        if package_sha256(task_id, entries) != m["package_sha256"]:
            F.append(Finding("FAIL", "PACKAGE_HASH_MISMATCH", "package_sha256 does not match the file list"))
    rp = pkg / "raw_result.txt"
    if not rp.is_file() or is_link_or_reparse(rp):
        F.append(Finding("FAIL", "RAW_MISSING", "raw_result.txt missing (original must be kept for traceability)"))
    elif SHA_RE.fullmatch(str(m.get("raw_sha256"))) and sha256_file(rp) != m["raw_sha256"]:
        F.append(Finding("FAIL", "RAW_HASH_MISMATCH", "raw_result.txt differs from raw_sha256"))
    return m, entries


def check_g3(pkg: Path, task_id: str, import_id: str, manifest: dict | None, F: list, cfg: dict):
    ap = pkg / "approval_G3.json"
    if not ap.is_file() or is_link_or_reparse(ap):
        F.append(Finding("FAIL", "G3_MISSING", "approval_G3.json missing: package did not come through P3 promote"))
        return
    try:
        a = read_json(ap)
        if not isinstance(a, dict):
            raise ValueError
    except (UnicodeDecodeError, ValueError):
        F.append(Finding("FAIL", "G3_INVALID", "approval_G3.json is not a valid JSON object"))
        return
    if a.get("decision") != "APPROVED":
        F.append(Finding("FAIL", "G3_NOT_APPROVED", "G3 decision is not APPROVED"))
    if not approver_ok(a.get("approver"), cfg):
        F.append(Finding("FAIL", "G3_APPROVER_INVALID", "approver is empty or looks like an AI/agent"))
    if a.get("task_id") != task_id or a.get("import_id") != import_id:
        F.append(Finding("FAIL", "G3_MISMATCH", "approval task_id/import_id differ from the package"))
    if manifest is not None and a.get("package_sha256") != manifest.get("package_sha256"):
        F.append(Finding("FAIL", "G3_ARTIFACT_MISMATCH", "approval is bound to a different package hash"))


def load_task(root: Path, task_id: str, F: list):
    """P2 task record (optional). Returns dict or None."""
    p = root / "03_Task_Manager" / task_id / "task.json"
    if not p.is_file():
        F.append(Finding("WARN", "P2_TASK_MISSING", "no P2 task.json; task state not checked, scope/baseline must be given"))
        return None
    try:
        t = read_json(p)
        if not isinstance(t, dict):
            raise ValueError
    except (UnicodeDecodeError, ValueError):
        F.append(Finding("FAIL", "TASK_INVALID", "task.json is not a valid JSON object"))
        return None
    if t.get("id") != task_id:
        F.append(Finding("FAIL", "TASK_MISMATCH", "task.json id differs from requested task"))
    if t.get("closed") is True:
        F.append(Finding("FAIL", "TASK_CLOSED", "task is closed"))
    if t.get("state") != "IMPORTED":
        F.append(Finding("BLOCKED", "TASK_STATE", f"P2 state is {t.get('state')!r}; expected IMPORTED "
                         "(record G3 with Set-GDAFTaskGate, then move HANDED_OFF -> IMPORTED)"))
    return t
