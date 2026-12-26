"""Preconditions, sandbox preparation, layer execution, evidence and audit.

P5 never changes P2 task state, never records a gate and never writes into the baseline."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from gdaf_p4.contract import IMPORT_ID_RE, TASK_ID_RE, check_g3, read_json, read_manifest, sha256_file
from gdaf_p4.pathsafe import PathViolation, WriteGuard, is_link_or_reparse, safe_join
from gdaf_p4.policy import load_config

from . import __version__, layers, runner

EXIT = {"PASS": 0, "FAILED": 1, "BLOCKED": 2}
NOTE = "Technical result only. It is not a human decision (G6 belongs to the Human Project Owner)."
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", ".godot", "__pycache__"}
GDAF_RUNTIME = {"03_Task_Manager", "04_Workspace", "05_Sandbox", "06_Test_Evidence", "07_Logs", "08_Release", "tools"}
MAX_BASE_FILES, MAX_BASE_BYTES = 20000, 500 * 1024 * 1024


class Stop(Exception):
    def __init__(self, level, code, msg):
        super().__init__(msg)
        self.level, self.code, self.msg = level, code, msg


def _now():
    return datetime.now(timezone.utc)


def _audit(guard, root, event, task_id, **kw):
    """07_Logs/p5_audit.jsonl, SHA-256 chained like P4. Metadata only."""
    path = root / "07_Logs" / "p5_audit.jsonl"
    prev = "0" * 64
    if path.is_file():
        lines = [ln for ln in path.read_bytes().splitlines() if ln.strip()]
        if lines:
            prev = hashlib.sha256(lines[-1]).hexdigest()
    rec = {"ts": _now().isoformat(timespec="seconds"), "event": event, "task_id": task_id,
           "actor": "gdaf_p5", "tool_version": __version__, "prev": prev, **kw}
    guard.append_text(path, json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")


def _load_task(root, task_id):
    p = root / "03_Task_Manager" / task_id / "task.json"
    if not p.is_file():
        raise Stop("BLOCKED", "P2_TASK_MISSING", "no P2 task.json for this task")
    try:
        t = read_json(p)
        assert isinstance(t, dict)
    except (UnicodeDecodeError, ValueError, AssertionError):
        raise Stop("BLOCKED", "TASK_INVALID", "task.json is not a valid JSON object")
    if t.get("id") != task_id:
        raise Stop("BLOCKED", "TASK_MISMATCH", "task.json id differs from requested task")
    return t


def _check_task(t):
    if t.get("closed") is True:
        raise Stop("BLOCKED", "TASK_CLOSED", "task is closed")
    if (t.get("pause") or {}).get("active"):
        raise Stop("BLOCKED", "TASK_PAUSED", "task is paused")
    if t.get("state") != "APPROVED_FOR_TEST":
        raise Stop("BLOCKED", "TASK_STATE", f"P2 state is {t.get('state')!r}; P5 requires APPROVED_FOR_TEST")
    # WF-004: tests run only after G4 and G5. The latest decision of each must be the one P2 used.
    approvals = t.get("approvals")
    approvals = approvals if isinstance(approvals, list) else []
    for gate in ("G4", "G5"):
        last = next((a for a in reversed(approvals) if isinstance(a, dict) and a.get("gate") == gate), {})
        if last.get("decision") != "APPROVED" or last.get("outcome") != "USED":
            raise Stop("BLOCKED", "TEST_NOT_APPROVED", f"no {gate} approval used by P2 for this task")


def _check_package(pkg, task_id, import_id, cfg):
    """Re-verify the P4-validated package. Returns (package_sha256, entries)."""
    if not pkg.is_dir() or is_link_or_reparse(pkg):
        raise Stop("BLOCKED", "PACKAGE_MISSING", "package not found in 04_Workspace/Review")
    F = []
    m, entries = read_manifest(pkg, task_id, import_id, F, cfg)
    check_g3(pkg, task_id, import_id, m, F, cfg)
    if F:
        raise Stop("FAILED", F[0].code, F[0].msg)
    rp = pkg / "p4_report.json"
    if not rp.is_file() or is_link_or_reparse(rp):
        raise Stop("BLOCKED", "P4_REPORT_MISSING", "run P4 validate first")
    try:
        rep = read_json(rp)
        ok = rep.get("status") == "PASS" and rep.get("task_id") == task_id and rep.get("import_id") == import_id
    except (UnicodeDecodeError, ValueError, AttributeError):
        ok = False
    if not ok:
        raise Stop("BLOCKED", "P4_NOT_PASS", "p4_report.json is not a PASS for this task and import")
    if rep.get("package_sha256") != m["package_sha256"]:
        raise Stop("FAILED", "P4_ARTIFACT_MISMATCH", "P4 validated a different package hash")
    _verify_files(pkg / "files", entries)
    return m["package_sha256"], entries


def _verify_files(files_dir, entries):
    listed = {e["path"] for e in entries}
    present = set()
    for dp, dns, fns in os.walk(files_dir, followlinks=False):
        for n in dns + fns:
            if is_link_or_reparse(Path(dp) / n):
                raise Stop("FAILED", "LINK_FOUND", "link inside package")
        present.update((Path(dp) / n).relative_to(files_dir).as_posix() for n in fns)
    if present != listed:
        raise Stop("FAILED", "FILE_SET_MISMATCH", "package files differ from the manifest")
    for e in entries:
        if sha256_file(safe_join(files_dir, e["path"])) != e["sha256"]:
            raise Stop("FAILED", "HASH_MISMATCH", "a package file changed after validation")


def _baseline(root, task, override):
    value = override or ((task.get("context") or {}).get("project_root"))
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise Stop("BLOCKED", "BASELINE_MISSING", "task context.project_root is not set")
    base = root if str(value).strip() == "<gdaf-root>" else Path(value).resolve()
    if not base.is_dir():
        raise Stop("BLOCKED", "BASELINE_MISSING", "baseline directory does not exist")
    return base


def _baseline_files(base, root):
    """Regular files of the baseline; links, caches, VCS, env files and GDAF runtime folders are left out."""
    total = count = 0
    for dp, dns, fns in os.walk(base, followlinks=False):
        here = Path(dp)
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not is_link_or_reparse(here / d)
                        and not (here == root and d in GDAF_RUNTIME))
        for n in sorted(fns):
            p = here / n
            if is_link_or_reparse(p) or not p.is_file() or n.lower().startswith(".env"):
                continue
            count += 1
            total += p.stat().st_size
            if count > MAX_BASE_FILES or total > MAX_BASE_BYTES:
                raise Stop("BLOCKED", "BASELINE_TOO_LARGE", "baseline exceeds the P5 copy limit")
            yield p


def _fingerprint(base, root):
    h = hashlib.sha256()
    for p in _baseline_files(base, root):
        h.update(f"{p.relative_to(base).as_posix()}\0{sha256_file(p)}\n".encode("utf-8"))
    return h.hexdigest()


def _prepare(guard, work, base, root, files_dir, entries):
    project = work / "project"
    guard.mkdir(project)
    for p in _baseline_files(base, root):
        guard.copy(p, project / p.relative_to(base))
    for e in entries:
        guard.copy(safe_join(files_dir, e["path"]), safe_join(project, e["path"]))
    return project


def _layer_dict(L, ref):
    return {"name": L.name, "status": L.status, "reason_if_skipped": L.reason if L.status == "SKIPPED" else "",
            "reason": L.reason, "tool_version": L.tool_version, "log_ref": ref}


def overall_of(results):
    states = {L.status for L in results}
    if "FAIL" in states:
        return "FAILED"
    return "PASS" if states == {"PASS"} else "BLOCKED"


def _markdown(rep):
    out = [f"# P5 report - {rep['task_id']} / {rep['import_id']}", "", f"- Overall: **{rep['overall']}**",
           f"- Created (UTC): {rep['created_utc']}", f"- Package SHA-256: {rep['package_sha256']}", "",
           "| Layer | Status | Tool | Reason | Log |", "|---|---|---|---|---|"]
    for x in rep["layers"]:
        cells = [x["name"], x["status"], x["tool_version"], x["reason"], x["log_ref"]]
        out.append("| " + " | ".join(str(c).replace("|", "/") for c in cells) + " |")
    out += [""] + [f"- [{f['level']}] {f['code']}: {f['msg']}" for f in rep["findings"]]
    return "\n".join(out + ["", f"> {NOTE}", ""])


def _archive(guard, ev):
    """Keep earlier evidence: move the previous run into history/ instead of overwriting it."""
    old = [p for p in ev.iterdir() if p.is_file() and (p.name.startswith("p5_report.") or p.suffix == ".log")
           and p.stem.split(".")[0] in ["p5_report", *layers.NAMES]] if ev.is_dir() else []
    if not old:
        return
    n = 1
    while (ev / "history" / f"{n:04d}").exists():
        n += 1
    for p in old:
        guard.move_tree(p, ev / "history" / f"{n:04d}" / p.name)


def _write_evidence(guard, root, task_id, import_id, results, sha, findings, overall):
    ev = root / "06_Test_Evidence" / task_id
    _archive(guard, ev)
    entries = []
    for L in results:
        ref = ""
        if L.log:
            guard.write_text(ev / f"{L.name}.log", runner.redact("\n".join(L.log)))
            ref = f"06_Test_Evidence/{task_id}/{L.name}.log"
        entries.append(_layer_dict(L, ref))
    rep = {"schema_version": 1, "task_id": task_id, "import_id": import_id, "overall": overall,
           "layers": entries, "created_utc": _now().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "tool_version": __version__, "package_sha256": sha, "findings": findings, "note": NOTE}
    text = json.dumps(rep, indent=2, ensure_ascii=False) + "\n"
    guard.write_text(ev / "p5_report.json", text)
    guard.write_text(ev / "p5_report.md", _markdown(rep))
    return rep, hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify(root, task_id, import_id, confirm=None, tools=None, timeout=300, baseline=None):
    """confirm(task_id, package_sha256) -> bool is asked before any project code is executed."""
    if not TASK_ID_RE.fullmatch(task_id or "") or not IMPORT_ID_RE.fullmatch(import_id or ""):
        return {"overall": "BLOCKED", "findings": [_finding("BLOCKED", "ID_INVALID", "invalid task/import id")],
                "layers": []}
    root = Path(root).resolve()
    if not root.is_dir():
        return {"overall": "BLOCKED", "findings": [_finding("BLOCKED", "ROOT_MISSING", "root not found")],
                "layers": []}
    ev = root / "06_Test_Evidence" / task_id
    sandbox = root / "05_Sandbox" / task_id / "p5"
    guard = WriteGuard([ev, root / "07_Logs", sandbox])
    findings, results, sha, task = [], [], None, None
    work = sandbox / _now().strftime("run-%Y%m%dT%H%M%S%fZ")
    try:
        task = _load_task(root, task_id)
        _check_task(task)
        pkg = root / "04_Workspace" / "Review" / task_id / import_id
        sha, entries = _check_package(pkg, task_id, import_id, load_config())
        base = _baseline(root, task, baseline)
        before = _fingerprint(base, root)
        project = _prepare(guard, work, base, root, pkg / "files", entries)
        guard.mkdir(work / "home")
        answer = []

        def ask():
            if not answer:
                answer.append(bool(confirm and confirm(task_id, sha)))
            return answer[0]

        job = layers.Job(project, work / "home", [e["path"] for e in entries],
                         runner.find_tools(root) if tools is None else tools, timeout, ask)
        for fn in layers.ALL:
            try:
                results.append(fn(job))
            except OSError as ex:
                results.append(layers.Layer(fn.__name__, "FAIL", f"layer crashed: {type(ex).__name__}"))
        # Executed code has the user's rights: detect if it touched what it must not.
        _verify_files(pkg / "files", entries)
        if _fingerprint(base, root) != before:
            raise Stop("FAILED", "BASELINE_CHANGED", "the baseline changed while P5 was running")
        overall = overall_of(results)
    except (Stop, PathViolation, OSError) as ex:
        level = getattr(ex, "level", "BLOCKED")
        code = getattr(ex, "code", "PATH_VIOLATION" if isinstance(ex, PathViolation) else "IO_ERROR")
        msg = getattr(ex, "msg", type(ex).__name__)
        findings.append(_finding("FAIL" if level == "FAILED" else level, code, msg))
        overall = level
        if not results:
            results = [layers.Layer(n, "SKIPPED", f"not run: {code}") for n in layers.NAMES]
    finally:
        if work.is_dir() and not is_link_or_reparse(work):
            shutil.rmtree(guard.check(work), ignore_errors=True)

    if task is None:  # unknown task: log it, but do not create evidence folders for it
        _audit(guard, root, "P5_BLOCKED", task_id, import_id=import_id, codes=[f["code"] for f in findings])
        return {"overall": overall, "findings": findings, "layers": []}
    rep, digest = _write_evidence(guard, root, task_id, import_id, results, sha, findings, overall)
    _audit(guard, root, "P5_" + overall, task_id, import_id=import_id, package_sha256=sha, report_sha256=digest,
           codes=[f["code"] for f in findings], layers={L.name: L.status for L in results})
    return rep


def _finding(level, code, msg):
    return {"level": level, "code": code, "msg": msg}
