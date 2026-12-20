"""Intake (import) and validation pipeline. Never writes outside Review/Rejected/Sandbox/Logs."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .approval import check_g3
from .manifest import TASK_RE, Finding, clip, load_manifest, parse_entries, sha256_file
from .pathsafe import PathViolation, WriteGuard, is_link_or_reparse, normalize_rel, safe_join
from .policy import deny_reason, ext_of, in_scope, load_config, normalize_scopes, secret_hits
from .states import check_transition

INTAKE_TOP = ("manifest.json", "files")
REVIEW_TOP = ("manifest.json", "files", "approval.json", "report.json", "report.md", "diff")
NOTE = "Technical result only. This is not human approval (G4 belongs to the Human Project Owner)."


def _now():
    return datetime.now(timezone.utc)


class Ctx:
    def __init__(self, root, cfg=None, baseline=None):
        self.root = Path(root).resolve()
        self.cfg = cfg or load_config()
        self.baseline = Path(baseline).resolve() if baseline else None
        r = self.root
        allowed = [r / "04_Workspace" / "Review", r / "04_Workspace" / "Rejected", r / "05_Sandbox", r / "07_Logs"]
        protected = [r / p for p in self.cfg["protected_roots"]]
        if self.baseline:
            protected.append(self.baseline)
        self.guard = WriteGuard(allowed, protected)


@dataclass
class Result:
    findings: list = field(default_factory=list)
    manifest: dict | None = None
    manifest_sha: str | None = None
    entries: list = field(default_factory=list)
    diffs: dict = field(default_factory=dict)

    @property
    def status(self):
        if any(f.level == "FAIL" for f in self.findings):
            return "FAILED"
        if any(f.level == "BLOCKED" for f in self.findings):
            return "BLOCKED"
        return "PASS"


# ----------------------------------------------------------------------------- audit
def audit(ctx, event, task_id, **kw):
    path = ctx.root / "07_Logs" / "p4_audit.jsonl"
    prev = "0" * 64
    if path.is_file():
        lines = [ln for ln in path.read_bytes().splitlines() if ln.strip()]
        if lines:
            prev = hashlib.sha256(lines[-1]).hexdigest()
    rec = {"ts": _now().isoformat(timespec="seconds"), "event": event, "task_id": task_id,
           "actor": "tool", "tool_version": __version__, "prev": prev}
    rec.update(kw)
    ctx.guard.append_text(path, json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")


# ----------------------------------------------------------------------------- inspection
def _make_diff(old, new, a, b, limit):
    lines = list(difflib.unified_diff(old.splitlines(), new.splitlines(), fromfile=a, tofile=b, lineterm=""))
    if len(lines) > limit:
        total = len(lines)
        lines = lines[:limit] + [f"... truncated ({total} lines total)"]
    return "\n".join(lines) + "\n"


def _read_text(p: Path, limit):
    data = p.read_bytes()
    if len(data) > limit or b"\x00" in data:
        return None
    return data.decode("utf-8", "replace")


def inspect(ctx, pkg: Path, task_id, approval_path, baseline, full, allowed_top):
    cfg = ctx.cfg
    R = Result()
    F = R.findings
    m, msha, f0 = load_manifest(pkg, task_id)
    F.extend(f0)
    if m is None:
        return R
    R.manifest, R.manifest_sha = m, msha
    entries = parse_entries(m, F, cfg)
    R.entries = entries

    mscopes, errs = normalize_scopes(m.get("scope"))
    for e in errs:
        F.append(Finding("FAIL", "SCOPE_INVALID", e))
    appr_check, g3 = check_g3(approval_path, task_id, m.get("change_id"), msha, cfg)
    F.extend(appr_check)
    ascopes, allow_dr = None, False
    if g3:
        ascopes, errs = normalize_scopes(g3.get("scope_paths"))
        for e in errs:
            F.append(Finding("FAIL", "G3_SCOPE", e))
        allow_dr = g3.get("allow_delete_rename") is True

    for child in pkg.iterdir():
        if child.name not in allowed_top:
            F.append(Finding("FAIL", "LAYOUT_UNEXPECTED", "unexpected top-level entry", clip(child.name)))
        elif is_link_or_reparse(child):
            F.append(Finding("FAIL", "LINK_FOUND", "top-level entry is a link", clip(child.name)))

    files_dir = pkg / "files"
    fs = {}
    if files_dir.is_dir() and not is_link_or_reparse(files_dir):
        for dp, dns, fns in os.walk(files_dir, followlinks=False):
            for n in dns + fns:
                p = Path(dp) / n
                if is_link_or_reparse(p):
                    F.append(Finding("FAIL", "LINK_FOUND", "symlink/junction inside package",
                                     clip(p.relative_to(files_dir).as_posix())))
            for n in fns:
                p = Path(dp) / n
                if is_link_or_reparse(p):
                    continue
                rel = p.relative_to(files_dir).as_posix()
                try:
                    normalize_rel(rel)
                except PathViolation as ex:
                    F.append(Finding("FAIL", "PATH_UNSAFE", str(ex), clip(rel)))
                    continue
                if not p.is_file():
                    F.append(Finding("FAIL", "NOT_REGULAR_FILE", "not a regular file", rel))
                    continue
                if rel.lower() in fs:
                    F.append(Finding("FAIL", "DUPLICATE_CASE", "paths differ only by case", rel))
                    continue
                fs[rel.lower()] = rel

    expected = {e["path"].lower(): e for e in entries if e["action"] != "deleted"}
    for key, rel in fs.items():
        if key not in expected:
            F.append(Finding("FAIL", "FILE_UNLISTED", "file present but not in manifest", rel))

    text_ext = set(cfg["text_extensions"])
    bin_ext = set(cfg["binary_extensions_allowed"])
    limit = cfg["max_file_bytes"]

    for e in entries:
        t = e["target"]
        for label, rel in (("path", e["path"]), ("target", t), ("renamed_from", e["renamed_from"])):
            if rel:
                why = deny_reason(rel, cfg)
                if why:
                    F.append(Finding("FAIL", "DENIED_PATH", f"{label}: {why}", rel))
        for rel in (t, e["renamed_from"]):
            if not rel:
                continue
            if not in_scope(rel, mscopes):
                F.append(Finding("FAIL", "OUT_OF_SCOPE", "outside manifest scope", rel))
            if ascopes is not None and not in_scope(rel, ascopes):
                F.append(Finding("FAIL", "OUT_OF_APPROVED_SCOPE", "outside G3-approved scope", rel))
        if e["action"] in ("deleted", "renamed") and g3 and not allow_dr:
            F.append(Finding("FAIL", "DELETE_RENAME_NOT_APPROVED",
                             "deletion/rename needs explicit allow_delete_rename in approval", t))
        if e["action"] in ("deleted", "renamed") and not g3:
            F.append(Finding("FAIL", "DELETE_RENAME_NOT_APPROVED", "deletion/rename without approval", t))
        if e["action"] == "deleted":
            continue
        key = e["path"].lower()
        if key not in fs:
            F.append(Finding("FAIL", "FILE_MISSING", "listed in manifest but absent from package", e["path"]))
            continue
        if fs[key] != e["path"]:
            F.append(Finding("FAIL", "CASE_MISMATCH", "manifest path case differs from file", e["path"]))
            continue
        try:
            fp = safe_join(files_dir, e["path"])
            actual = fp.stat().st_size
        except (PathViolation, OSError) as ex:
            F.append(Finding("FAIL", "PATH_UNSAFE", str(ex), e["path"]))
            continue
        if actual != e["size"]:
            F.append(Finding("FAIL", "SIZE_MISMATCH", "size differs from manifest", e["path"]))
        if actual > limit:
            F.append(Finding("FAIL", "TOO_LARGE", f"larger than {limit} bytes", e["path"]))
            continue
        if sha256_file(fp) != e["sha256"]:
            F.append(Finding("FAIL", "HASH_MISMATCH", "SHA-256 differs from manifest", e["path"]))
        ext = ext_of(e["path"])
        data = fp.read_bytes()
        if ext in text_ext:
            if e["type"] != "text":
                F.append(Finding("FAIL", "TYPE_MISMATCH", "declared type is not text", e["path"]))
            if b"\x00" in data:
                F.append(Finding("FAIL", "BINARY_IN_TEXT", "NUL byte inside text file", e["path"]))
            elif full:
                for rule, line in secret_hits(data.decode("utf-8", "replace")):
                    F.append(Finding("FAIL", "SECRET_PATTERN", f"{rule} at line {line} (value not shown)", e["path"]))
        elif ext in bin_ext:
            if e["type"] != "binary":
                F.append(Finding("FAIL", "TYPE_MISMATCH", "declared type is not binary", e["path"]))
        else:
            F.append(Finding("FAIL", "TYPE_NOT_ALLOWED", f"extension '{ext}' is not on the allowlist", e["path"]))

    if full:
        _baseline_checks(ctx, R, files_dir, baseline)
    return R


def _baseline_checks(ctx, R, files_dir, baseline):
    F = R.findings
    if baseline is None or not Path(baseline).is_dir():
        F.append(Finding("BLOCKED", "BASELINE_MISSING", "no approved baseline directory; review is blocked (CC-003 s2)"))
        return
    base = Path(baseline)
    lim, dl = ctx.cfg["max_file_bytes"], ctx.cfg["max_diff_lines"]
    for e in R.entries:
        t, act = e["target"], e["action"]
        try:
            bp = safe_join(base, t)
            old_path = safe_join(base, e["renamed_from"]) if act == "renamed" else bp
        except PathViolation as ex:
            F.append(Finding("FAIL", "BASELINE_PATH", str(ex), t))
            continue
        exists = bp.is_file()
        if act == "added" and exists:
            F.append(Finding("FAIL", "ACTION_MISMATCH", "declared added but target exists in baseline", t))
            continue
        if act in ("modified", "deleted") and not exists:
            F.append(Finding("FAIL", "ACTION_MISMATCH", f"declared {act} but target missing in baseline", t))
            continue
        if act == "renamed":
            if not old_path.is_file():
                F.append(Finding("FAIL", "ACTION_MISMATCH", "renamed_from missing in baseline", e["renamed_from"]))
                continue
            if exists:
                F.append(Finding("FAIL", "ACTION_MISMATCH", "rename target already exists in baseline", t))
                continue
        old_text = ""
        if act in ("modified", "deleted", "renamed"):
            old_text = _read_text(old_path, lim)
            if old_text is None:
                F.append(Finding("FAIL", "BASELINE_BINARY", "baseline file binary or too large; no text diff possible", t))
                continue
        new_text = ""
        if act != "deleted":
            new_text = _read_text(files_dir / e["path"], lim)
            if new_text is None:
                F.append(Finding("FAIL", "NO_TEXT_DIFF", "binary or large file needs content-specific inspection", t))
                continue
        a = "/dev/null" if act == "added" else "a/" + (e["renamed_from"] or t)
        b = "/dev/null" if act == "deleted" else "b/" + t
        R.diffs[t] = _make_diff(old_text, new_text, a, b, dl)


# ----------------------------------------------------------------------------- reports
def _report(task_id, R, stage):
    m = R.manifest or {}
    return {
        "task_id": task_id, "change_id": m.get("change_id"), "stage": stage, "status": R.status,
        "tool_version": __version__, "generated_utc": _now().isoformat(timespec="seconds"),
        "manifest_sha256": R.manifest_sha,
        "files": [{k: e[k] for k in ("action", "target", "renamed_from", "type", "sha256", "size")} for e in R.entries],
        "findings": [f.as_dict() for f in R.findings], "note": NOTE,
    }


def _report_md(rep):
    L = [f"# P4 report - {rep['task_id']}", "", f"- Stage: {rep['stage']}", f"- Status: **{rep['status']}**",
         f"- Change ID: {rep['change_id']}", f"- Manifest SHA-256: {rep['manifest_sha256']}", "",
         "## Files", "", "| Action | Target | Type | Size |", "|---|---|---|---|"]
    for f in rep["files"]:
        L.append(f"| {f['action']} | {f['target']} | {f['type']} | {f['size']} |")
    L += ["", "## Findings", ""]
    L += [f"- [{x['level']}] {x['code']} {x['path'] or ''}: {x['msg']}" for x in rep["findings"]] or ["- none"]
    L += ["", f"> {rep['note']}", ""]
    return "\n".join(L)


def _reject_dir(ctx, task_id):
    stamp = _now().strftime("%Y%m%dT%H%M%SZ")
    return ctx.root / "04_Workspace" / "Rejected" / f"{task_id}-{stamp}"


def _out(R, stage, dest=None, events=None, proposed=None):
    return {"status": R.status, "stage": stage, "findings": [f.as_dict() for f in R.findings],
            "dest": str(dest) if dest else None, "events": events or [], "proposed_state": proposed}


def _early(code, msg, level="FAIL"):
    R = Result(findings=[Finding(level, code, msg)])
    return _out(R, "precheck")


# ----------------------------------------------------------------------------- public API
def import_package(root, task_id, baseline=None, approval=None, cfg=None):
    """HANDED_OFF -> IMPORTED. Copies an approved, verified package into 04_Workspace/Review."""
    if not TASK_RE.match(task_id or ""):
        return _early("TASK_ID_INVALID", "task id has invalid format")
    ctx = Ctx(root, cfg, baseline)
    pkg = ctx.root / "04_Workspace" / "Incoming" / task_id
    dest = ctx.root / "04_Workspace" / "Review" / task_id
    if not pkg.is_dir() or is_link_or_reparse(pkg):
        return _early("PACKAGE_MISSING", "package folder not found in Incoming", "BLOCKED")
    if dest.exists():
        return _early("ALREADY_IMPORTED", "Review folder for this task already exists; nothing overwritten")
    approval = Path(approval) if approval else ctx.root / "03_Task_Manager" / "Approvals" / f"{task_id}.approval.json"
    R = inspect(ctx, pkg, task_id, approval, None, False, INTAKE_TOP)
    if R.status != "PASS":
        rd = None
        if R.status == "FAILED":
            rd = _reject_dir(ctx, task_id)
            ctx.guard.write_text(rd / "report.json",
                                 json.dumps(_report(task_id, R, "import"), indent=2, ensure_ascii=False))
        audit(ctx, "IMPORT_REFUSED", task_id, status=R.status, codes=sorted({f.code for f in R.findings}))
        return _out(R, "import", rd, proposed="IMPORT_REJECTED" if R.status == "FAILED" else None)
    try:
        for e in R.entries:
            if e["action"] == "deleted":
                continue
            src = safe_join(pkg / "files", e["path"])
            dst = safe_join(dest / "files", e["path"])
            ctx.guard.copy(src, dst)
            if sha256_file(dst) != e["sha256"]:
                raise PathViolation("hash changed during copy")
        ctx.guard.copy(pkg / "manifest.json", dest / "manifest.json")
        if sha256_file(dest / "manifest.json") != R.manifest_sha:
            raise PathViolation("manifest changed during copy")
        ctx.guard.copy(approval, dest / "approval.json")
    except (PathViolation, OSError) as ex:
        R.findings.append(Finding("FAIL", "COPY_FAILED", str(ex)))
        if dest.exists():
            ctx.guard.move_tree(dest, _reject_dir(ctx, task_id))
        audit(ctx, "IMPORT_REFUSED", task_id, status="FAILED", codes=["COPY_FAILED"])
        return _out(R, "import", proposed="IMPORT_REJECTED")
    check_transition("HANDED_OFF", "IMPORTED", "tool")
    audit(ctx, "IMPORTED", task_id, change_id=R.manifest.get("change_id"), from_state="HANDED_OFF",
          to_state="IMPORTED", manifest_sha256=R.manifest_sha, files=len(R.entries))
    return _out(R, "import", dest, events=[("HANDED_OFF", "IMPORTED")])


def validate_package(root, task_id, baseline=None, cfg=None):
    """IMPORTED -> VALIDATED -> REVIEW_REQUIRED (proposal). Failure quarantines into Rejected."""
    if not TASK_RE.match(task_id or ""):
        return _early("TASK_ID_INVALID", "task id has invalid format")
    ctx = Ctx(root, cfg, baseline)
    rv = ctx.root / "04_Workspace" / "Review" / task_id
    if not rv.is_dir() or is_link_or_reparse(rv):
        return _early("REVIEW_MISSING", "task not imported into Review", "BLOCKED")
    R = inspect(ctx, rv, task_id, rv / "approval.json", baseline, True, REVIEW_TOP)
    rep = _report(task_id, R, "validate")
    if R.status == "BLOCKED":
        audit(ctx, "VALIDATE_BLOCKED", task_id, codes=sorted({f.code for f in R.findings}))
        return _out(R, "validate", rv)
    if R.status == "FAILED":
        ctx.guard.write_text(rv / "report.json", json.dumps(rep, indent=2, ensure_ascii=False))
        rd = _reject_dir(ctx, task_id)
        ctx.guard.move_tree(rv, rd)
        audit(ctx, "VALIDATION_FAILED", task_id, codes=sorted({f.code for f in R.findings}))
        return _out(R, "validate", rd, proposed="IMPORT_REJECTED")
    ctx.guard.write_text(rv / "report.json", json.dumps(rep, indent=2, ensure_ascii=False))
    ctx.guard.write_text(rv / "report.md", _report_md(rep))
    for target, text in R.diffs.items():
        ctx.guard.write_text(rv / "diff" / (target.replace("/", "__") + ".diff"), text)
    check_transition("IMPORTED", "VALIDATED", "tool")
    check_transition("VALIDATED", "REVIEW_REQUIRED", "tool")
    audit(ctx, "VALIDATED", task_id, change_id=R.manifest.get("change_id"), manifest_sha256=R.manifest_sha,
          from_state="IMPORTED", to_state="REVIEW_REQUIRED", files=len(R.entries))
    return _out(R, "validate", rv, events=[("IMPORTED", "VALIDATED"), ("VALIDATED", "REVIEW_REQUIRED")])


def init_sandbox(root, task_id, cfg=None):
    """Create 05_Sandbox/<task>/work (GOV-003 s4: write only inside the Task folder)."""
    if not TASK_RE.match(task_id or ""):
        raise PathViolation("task id has invalid format")
    ctx = Ctx(root, cfg)
    work = ctx.root / "05_Sandbox" / task_id / "work"
    ctx.guard.mkdir(work)
    ctx.guard.write_text(ctx.root / "05_Sandbox" / task_id / "SANDBOX.txt",
                         f"Sandbox for {task_id}. Write only under work/. Never run unreviewed files.\n")
    audit(ctx, "SANDBOX_CREATED", task_id)
    return work


def sandbox_resolve(root, task_id, rel):
    """Resolve a path that must stay inside the Task's sandbox work folder."""
    if not TASK_RE.match(task_id or ""):
        raise PathViolation("task id has invalid format")
    return safe_join(Path(root).resolve() / "05_Sandbox" / task_id / "work", rel)
