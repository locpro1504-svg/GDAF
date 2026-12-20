"""Artifact manifest parsing (GDAF-CC-003 section 1)."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from .pathsafe import PathViolation, is_link_or_reparse, normalize_rel

TASK_RE = re.compile(r"^GDAF-\d{8}-[A-Z0-9]{4}$")
CHG_RE = re.compile(r"^GDAF-CHG-\d{8}-[A-Z0-9]{4}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
ACTIONS = {"added", "modified", "deleted", "renamed"}
REQUIRED_TOP = ("task_id", "change_id", "provider", "handoff_date", "scope", "baseline_ref", "files")


@dataclass
class Finding:
    level: str  # FAIL | BLOCKED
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


def load_manifest(pkg: Path, task_id: str):
    F = []
    mp = pkg / "manifest.json"
    if not mp.is_file() or is_link_or_reparse(mp):
        F.append(Finding("BLOCKED", "MANIFEST_MISSING", "manifest.json missing or not a regular file"))
        return None, None, F
    raw = mp.read_bytes()
    try:
        m = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        F.append(Finding("FAIL", "MANIFEST_INVALID", "manifest.json is not valid UTF-8 JSON"))
        return None, None, F
    if not isinstance(m, dict):
        F.append(Finding("FAIL", "MANIFEST_INVALID", "manifest root must be an object"))
        return None, None, F
    for k in REQUIRED_TOP:
        if k not in m:
            F.append(Finding("FAIL", "MANIFEST_FIELD", f"missing field '{k}'"))
    if not TASK_RE.match(str(m.get("task_id", ""))):
        F.append(Finding("FAIL", "MANIFEST_TASK_ID", "task_id has invalid format"))
    elif m["task_id"] != task_id or pkg.name != task_id:
        F.append(Finding("FAIL", "MANIFEST_TASK_ID", "task_id does not match package folder"))
    if not CHG_RE.match(str(m.get("change_id", ""))):
        F.append(Finding("FAIL", "MANIFEST_CHANGE_ID", "change_id has invalid format"))
    return m, sha256_bytes(raw), F


def parse_entries(m: dict, F: list, cfg: dict):
    out, seen = [], set()
    files = m.get("files")
    if not isinstance(files, list) or not files:
        F.append(Finding("FAIL", "MANIFEST_FILES", "files must be a non-empty list"))
        return out
    if len(files) > cfg["max_files"]:
        F.append(Finding("FAIL", "TOO_MANY_FILES", f"more than {cfg['max_files']} files"))
        return out
    for i, e in enumerate(files):
        label = f"files[{i}]"
        if not isinstance(e, dict):
            F.append(Finding("FAIL", "MANIFEST_ENTRY", f"{label} is not an object"))
            continue
        act = e.get("action")
        if act not in ACTIONS:
            F.append(Finding("FAIL", "MANIFEST_ENTRY", f"{label}: invalid action {clip(act)}"))
            continue
        try:
            path = normalize_rel(e.get("path"))
            target = normalize_rel(e.get("target") or e.get("path"))
            rf = normalize_rel(e.get("renamed_from")) if act == "renamed" else None
        except PathViolation as ex:
            F.append(Finding("FAIL", "PATH_UNSAFE", f"{label}: {ex}", clip(e.get("path"))))
            continue
        typ, sha, size = e.get("type"), e.get("sha256"), e.get("size")
        if act != "deleted":
            if typ not in ("text", "binary"):
                F.append(Finding("FAIL", "MANIFEST_ENTRY", f"{label}: type must be text or binary", path))
                continue
            if not SHA_RE.match(str(sha)):
                F.append(Finding("FAIL", "MANIFEST_ENTRY", f"{label}: sha256 must be 64 lowercase hex", path))
                continue
            if not isinstance(size, int) or isinstance(size, bool) or size < 0:
                F.append(Finding("FAIL", "MANIFEST_ENTRY", f"{label}: size must be a non-negative integer", path))
                continue
        key = target.lower()
        if key in seen:
            F.append(Finding("FAIL", "DUPLICATE_TARGET", f"{label}: duplicate target (case-insensitive)", target))
            continue
        seen.add(key)
        out.append({"action": act, "path": path, "target": target, "renamed_from": rf,
                    "type": typ, "sha256": sha, "size": size})
    return out
