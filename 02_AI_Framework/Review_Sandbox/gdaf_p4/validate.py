"""P4 validation of a P3 package already promoted into Review (IMPORTED -> VALIDATED proposal)."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .contract import (IMPORT_ID_RE, TASK_ID_RE, Finding, check_g3, clip, load_task, read_manifest, sha256_file)
from .pathsafe import PathViolation, WriteGuard, is_link_or_reparse, normalize_rel, safe_join
from .policy import in_scope, load_config, name_problems, normalize_scopes, secret_hits

ALLOWED_TOP = ("raw_result.txt", "files", "manifest.json", "validation_report.json", "approval_G3.json",
               "human_rejection.json", "p4_report.json", "p4_report.md", "p4_diff")
NOTE = "Technical result only. It is not a human decision (G4/G5/G6 belong to the Human Project Owner)."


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
        # Baseline is read-only. If it is an ancestor of the writable folders (project inside the GDAF
        # repo, P2 label "<gdaf-root>"), the allowed-roots rule already blocks every other location.
        if self.baseline and not any(self.baseline == a or self.baseline in a.parents for a in allowed):
            protected.append(self.baseline)
        self.guard = WriteGuard(allowed, protected)


@dataclass
class Result:
    findings: list = field(default_factory=list)
    manifest: dict | None = None
    entries: list = field(default_factory=list)
    diffs: dict = field(default_factory=dict)

    @property
    def status(self):
        if any(f.level == "FAIL" for f in self.findings):
            return "FAILED"
        if any(f.level == "BLOCKED" for f in self.findings):
            return "BLOCKED"
        return "PASS"


def audit(ctx, event, task_id, **kw):
    """07_Logs/p4_audit.jsonl, SHA-256 chained (tamper-evident). Metadata only, never content."""
    path = ctx.root / "07_Logs" / "p4_audit.jsonl"
    prev = "0" * 64
    if path.is_file():
        lines = [ln for ln in path.read_bytes().splitlines() if ln.strip()]
        if lines:
            prev = hashlib.sha256(lines[-1]).hexdigest()
    rec = {"ts": _now().isoformat(timespec="seconds"), "event": event, "task_id": task_id,
           "actor": "gdaf_p4", "tool_version": __version__, "prev": prev}
    rec.update(kw)
    ctx.guard.append_text(path, json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")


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


def _inspect(ctx, pkg, task_id, import_id, scopes, baseline, task):
    cfg = ctx.cfg
    R = Result()
    F = R.findings

    for child in sorted(pkg.iterdir()):
        if child.name not in ALLOWED_TOP:
            F.append(Finding("FAIL", "LAYOUT_UNEXPECTED", "unexpected top-level entry", clip(child.name)))
        elif is_link_or_reparse(child):
            F.append(Finding("FAIL", "LINK_FOUND", "top-level entry is a link", clip(child.name)))

    m, entries = read_manifest(pkg, task_id, import_id, F, cfg)
    R.manifest, R.entries = m, entries
    check_g3(pkg, task_id, import_id, m, F, cfg)

    files_dir = pkg / "files"
    fs = {}
    if not files_dir.is_dir() or is_link_or_reparse(files_dir):
        F.append(Finding("FAIL", "FILES_MISSING", "files/ folder missing or a link"))
    else:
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

    expected = {e["path"].lower(): e for e in entries}
    for key, rel in fs.items():
        if key not in expected:
            F.append(Finding("FAIL", "FILE_UNLISTED", "file present but not in manifest", rel))

    total = 0
    for e in entries:
        rel = e["path"]
        for problem in name_problems(rel, cfg):
            F.append(Finding("FAIL", "DENIED_PATH", problem, rel))
        if scopes is not None and not in_scope(rel, scopes):
            F.append(Finding("FAIL", "OUT_OF_SCOPE", "outside the declared scope", rel))
        key = rel.lower()
        if key not in fs:
            F.append(Finding("FAIL", "FILE_MISSING", "listed in manifest but absent from package", rel))
            continue
        if fs[key] != rel:
            F.append(Finding("FAIL", "CASE_MISMATCH", "manifest path case differs from file", rel))
            continue
        try:
            fp = safe_join(files_dir, rel)
            actual = fp.stat().st_size
        except (PathViolation, OSError) as ex:
            F.append(Finding("FAIL", "PATH_UNSAFE", str(ex), rel))
            continue
        total += actual
        if actual != e["size"]:
            F.append(Finding("FAIL", "SIZE_MISMATCH", "size differs from manifest", rel))
        if actual > cfg["max_file_bytes"]:
            F.append(Finding("FAIL", "TOO_LARGE", f"larger than {cfg['max_file_bytes']} bytes", rel))
            continue
        if sha256_file(fp) != e["sha256"]:
            F.append(Finding("FAIL", "HASH_MISMATCH", "SHA-256 differs from manifest", rel))
        data = fp.read_bytes()
        if b"\x00" in data:
            F.append(Finding("FAIL", "BINARY_IN_TEXT", "NUL byte inside file", rel))
        else:
            for kind, line in secret_hits(data.decode("utf-8", "replace").replace("\r\n", "\n")):
                F.append(Finding("FAIL", "SECRET_PATTERN", f"{kind} at line {line} (value not shown)", rel))
    if total > cfg["max_total_bytes"]:
        F.append(Finding("FAIL", "TOTAL_TOO_LARGE", f"total larger than {cfg['max_total_bytes']} bytes"))

    if scopes is None:
        F.append(Finding("BLOCKED", "SCOPE_UNKNOWN",
                         "no scope: pass --scope or put paths in P2 task.json scope_in"))
    if baseline is None or not Path(baseline).is_dir():
        F.append(Finding("BLOCKED", "BASELINE_MISSING",
                         "no baseline directory: pass --baseline or set P2 task context.project_root"))
    elif entries:
        _diffs(ctx, R, files_dir, Path(baseline))
    return R


def _diffs(ctx, R, files_dir, base):
    F = R.findings
    lim, dl = ctx.cfg["max_file_bytes"], ctx.cfg["max_diff_lines"]
    for e in R.entries:
        rel = e["path"]
        try:
            bp = safe_join(base, rel)
        except PathViolation as ex:
            F.append(Finding("FAIL", "BASELINE_PATH", str(ex), rel))
            continue
        old = ""
        if bp.is_file():
            old = _read_text(bp, lim)
            if old is None:
                F.append(Finding("FAIL", "BASELINE_BINARY", "baseline file is binary or too large; no text diff", rel))
                continue
        elif bp.exists():
            F.append(Finding("FAIL", "BASELINE_PATH", "baseline path exists but is not a file", rel))
            continue
        fp = files_dir / rel
        if not fp.is_file():
            continue  # already reported as FILE_MISSING
        new = _read_text(fp, lim)
        if new is None:
            continue  # already reported (NUL / size)
        a = "a/" + rel if bp.is_file() else "/dev/null"
        R.diffs[rel] = _make_diff(old, new, a, "b/" + rel, dl)


def _report(task_id, import_id, R, baseline):
    m = R.manifest or {}
    return {
        "task_id": task_id, "import_id": import_id, "status": R.status, "tool_version": __version__,
        "generated_utc": _now().isoformat(timespec="seconds"), "package_sha256": m.get("package_sha256"),
        "baseline": Path(baseline).name if baseline else None,
        "files": [{"path": e["path"], "size": e["size"], "sha256": e["sha256"],
                   "change": "modified" if (baseline and (Path(baseline) / e["path"]).is_file()) else "added"}
                  for e in R.entries],
        "findings": [f.as_dict() for f in R.findings], "note": NOTE,
    }


def _report_md(rep):
    L = [f"# P4 report - {rep['task_id']} / {rep['import_id']}", "", f"- Status: **{rep['status']}**",
         f"- Package SHA-256: {rep['package_sha256']}", f"- Baseline: {rep['baseline']}", "",
         "## Files", "", "| Change | Path | Size |", "|---|---|---|"]
    L += [f"| {f['change']} | {f['path']} | {f['size']} |" for f in rep["files"]]
    L += ["", "## Findings", ""]
    L += [f"- [{x['level']}] {x['code']} {x['path'] or ''}: {x['msg']}" for x in rep["findings"]] or ["- none"]
    L += ["", f"> {rep['note']}", ""]
    return "\n".join(L)


def _unique(parent: Path, name: str) -> Path:
    d, k = parent / name, 1
    while d.exists():
        k += 1
        d = parent / f"{name}-p4-{k}"
    return d


def next_steps(task_id, import_id, status, codes):
    ref = f"04_Workspace/Review/{task_id}/{import_id}/p4_report.json"
    if status == "PASS":
        return [f'.\\scripts\\Set-GDAFTaskState.ps1 -TaskId {task_id} -To VALIDATED -ValidationRef "{ref}"',
                f".\\scripts\\Set-GDAFTaskState.ps1 -TaskId {task_id} -To REVIEW_REQUIRED",
                "Then read p4_report.md and p4_diff\\ and decide G4/G5 yourself."]
    if status == "FAILED":
        return [f'.\\scripts\\Set-GDAFTaskState.ps1 -TaskId {task_id} -To FAILED_VALIDATION '
                f'-Reason "P4 validation failed: {",".join(sorted(codes))[:150]}"',
                "The package was moved to 04_Workspace/Rejected/. Ask Claude for a corrected result and import again."]
    return ["Resolve the BLOCKED items above, then run the same command again. Nothing was changed."]


def _out(R, task_id, import_id, dest=None):
    codes = {f.code for f in R.findings if f.level != "WARN"}
    return {"status": R.status, "findings": [f.as_dict() for f in R.findings], "dest": str(dest) if dest else None,
            "next": next_steps(task_id, import_id, R.status, codes)}


def _early(code, msg, level="FAIL"):
    R = Result(findings=[Finding(level, code, msg)])
    return {"status": R.status, "findings": [f.as_dict() for f in R.findings], "dest": None, "next": []}


def validate_package(root, task_id, import_id, baseline=None, scope=None, cfg=None):
    if not TASK_ID_RE.fullmatch(task_id or "") or not IMPORT_ID_RE.fullmatch(import_id or ""):
        return _early("ID_INVALID", "task id / import id have invalid format")
    cfg = cfg or load_config()
    rootp = Path(root).resolve()
    pkg = rootp / "04_Workspace" / "Review" / task_id / import_id
    if not pkg.is_dir() or is_link_or_reparse(pkg):
        return _early("PACKAGE_MISSING", "not found in Review: run P3 promote (G3) first", "BLOCKED")
    pre = Result()
    task = load_task(rootp, task_id, pre.findings)
    if baseline is None and task:
        pr = (task.get("context") or {}).get("project_root")
        if isinstance(pr, str) and pr.strip():
            baseline = str(rootp) if pr.strip() == "<gdaf-root>" else pr
    raw_scope = scope if scope else (task.get("scope_in") if task else None)
    if isinstance(raw_scope, str):
        raw_scope = [raw_scope]
    scopes, errs = normalize_scopes(raw_scope)
    for e in errs:
        pre.findings.append(Finding("FAIL", "SCOPE_INVALID", e))
    scopes = scopes or None
    ctx = Ctx(rootp, cfg, baseline)
    R = _inspect(ctx, pkg, task_id, import_id, scopes, baseline, task)
    R.findings = pre.findings + R.findings
    rep = _report(task_id, import_id, R, baseline)
    codes = sorted({f.code for f in R.findings if f.level != "WARN"})
    if R.status == "BLOCKED":
        audit(ctx, "P4_BLOCKED", task_id, import_id=import_id, codes=codes)
        return _out(R, task_id, import_id, pkg)
    if R.status == "FAILED":
        ctx.guard.write_text(pkg / "p4_report.json", json.dumps(rep, indent=2, ensure_ascii=False))
        dest = _unique(rootp / "04_Workspace" / "Rejected" / task_id, import_id)
        ctx.guard.move_tree(pkg, dest)
        audit(ctx, "P4_REJECTED", task_id, import_id=import_id, codes=codes, files=len(R.entries))
        return _out(R, task_id, import_id, dest)
    ctx.guard.write_text(pkg / "p4_report.json", json.dumps(rep, indent=2, ensure_ascii=False))
    ctx.guard.write_text(pkg / "p4_report.md", _report_md(rep))
    for rel, text in R.diffs.items():
        ctx.guard.write_text(pkg / "p4_diff" / (rel.replace("/", "__") + ".diff"), text)
    audit(ctx, "P4_VALIDATED", task_id, import_id=import_id, package_sha256=R.manifest["package_sha256"],
          files=len(R.entries))
    return _out(R, task_id, import_id, pkg)


def init_sandbox(root, task_id, cfg=None):
    """Create 05_Sandbox/<task>/work (P2 already creates 05_Sandbox/<task> at PREPARED)."""
    if not TASK_ID_RE.fullmatch(task_id or ""):
        raise PathViolation("task id has invalid format")
    ctx = Ctx(root, cfg)
    work = ctx.root / "05_Sandbox" / task_id / "work"
    ctx.guard.mkdir(work)
    audit(ctx, "P4_SANDBOX_READY", task_id)
    return work


def sandbox_resolve(root, task_id, rel):
    """Resolve a path that must stay inside the task's sandbox work folder."""
    if not TASK_ID_RE.fullmatch(task_id or ""):
        raise PathViolation("task id has invalid format")
    return safe_join(Path(root).resolve() / "05_Sandbox" / task_id / "work", rel)
