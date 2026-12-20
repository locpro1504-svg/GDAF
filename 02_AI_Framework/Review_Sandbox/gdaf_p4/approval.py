"""G3 Import approval record check (GDAF-WF-004, GDAF-CC-002)."""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from .manifest import CHG_RE, TASK_RE, Finding
from .pathsafe import is_link_or_reparse
from .policy import approver_ok


def check_g3(path, task_id, change_id, manifest_sha, cfg):
    F = []
    p = Path(path) if path else None
    if p is None or not p.is_file():
        F.append(Finding("BLOCKED", "G3_MISSING", "approval record not found; blank is not approval"))
        return F, None
    if is_link_or_reparse(p):
        F.append(Finding("FAIL", "G3_INVALID", "approval record is a link"))
        return F, None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
    except (UnicodeDecodeError, ValueError):
        F.append(Finding("FAIL", "G3_INVALID", "approval record is not valid JSON object"))
        return F, None
    if data.get("task_id") != task_id:
        F.append(Finding("FAIL", "G3_TASK_MISMATCH", "approval task_id differs from package"))
    if data.get("change_id") != change_id:
        F.append(Finding("FAIL", "G3_CHANGE_MISMATCH", "approval change_id differs from manifest"))
    g = (data.get("gates") or {}).get("G3") if isinstance(data.get("gates"), dict) else None
    if not isinstance(g, dict):
        F.append(Finding("BLOCKED", "G3_MISSING", "no G3 entry in approval record"))
        return F, None
    if g.get("decision") != "APPROVED":
        F.append(Finding("BLOCKED", "G3_NOT_APPROVED", "G3 decision is not APPROVED (PENDING/blank is not approval)"))
        return F, None
    if not approver_ok(g.get("approver"), cfg):
        F.append(Finding("FAIL", "G3_APPROVER_INVALID", "approver is not an authorized human"))
    try:
        d = datetime.date.fromisoformat(str(g.get("date")))
        if d > datetime.date.today() + datetime.timedelta(days=1):
            F.append(Finding("FAIL", "G3_DATE_INVALID", "approval date is in the future"))
    except ValueError:
        F.append(Finding("FAIL", "G3_DATE_INVALID", "approval date must be YYYY-MM-DD"))
    if g.get("artifact_ref") != manifest_sha:
        F.append(Finding("FAIL", "G3_ARTIFACT_MISMATCH", "approval artifact_ref does not match manifest SHA-256"))
    sp = g.get("scope_paths")
    if not isinstance(sp, list) or not sp:
        F.append(Finding("FAIL", "G3_SCOPE", "approval scope_paths missing"))
    return F, g
