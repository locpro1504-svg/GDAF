"""Result importer: pasted Claude output -> parse -> validate -> quarantine -> (human) G3 promote."""
import hashlib
import json
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import config, p2link, safety
from .audit import AuditLog


class ResultFormatError(Exception):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class ParsedResult:
    task_id: str = ""
    provider: str = ""
    summary: str = ""
    files: list = field(default_factory=list)   # [(path, content)]


@dataclass
class IntakeResult:
    status: str                  # VALIDATED | REJECTED
    import_id: str
    directory: Path
    errors: list
    warnings: list
    package_sha256: str = ""


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def parse_result(text: str) -> ParsedResult:
    errors: list[str] = []
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    nb = [i for i, ln in enumerate(lines) if ln.strip()]
    if not nb:
        raise ResultFormatError(["empty result"])
    if len(nb) > 1 and lines[nb[0]].strip().startswith("```") and lines[nb[-1]].strip() == "```":
        lines = lines[nb[0] + 1:nb[-1]]          # tolerate a chat code fence around the whole answer
        nb = [i for i, ln in enumerate(lines) if ln.strip()]
        if not nb:
            raise ResultFormatError(["empty result"])
    i = nb[0]
    if lines[i].strip() != config.RESULT_HEADER:
        raise ResultFormatError([f"first line must be exactly '{config.RESULT_HEADER}'"])
    i += 1
    res = ParsedResult()
    n = len(lines)
    while i < n and not config.FILE_START_RE.match(lines[i]):
        ln = lines[i]
        if ln.strip():
            m = re.match(r"^(task_id|provider|summary):[ \t]?(.*)$", ln)
            if m:
                setattr(res, m.group(1), m.group(2).strip())
            else:
                errors.append(f"unexpected text in header at line {i + 1}")
        i += 1
    while i < n:
        m = config.FILE_START_RE.match(lines[i])
        if not m:
            if lines[i].strip():
                errors.append(f"unexpected text outside file blocks at line {i + 1}")
            i += 1
            continue
        path = m.group(1).strip()
        start = i + 1
        j = start
        while j < n and lines[j].rstrip() != config.FILE_END:
            j += 1
        if j >= n:
            errors.append(f"file block {path!r} is not terminated")
            break
        body = lines[start:j]
        content = "\n".join(body) + ("\n" if body else "")
        res.files.append((path, content))
        i = j + 1
    if not res.task_id:
        errors.append("missing task_id header")
    if not res.files and not errors:
        errors.append("no file blocks found")
    if errors:
        raise ResultFormatError(errors)
    return res


def validate(parsed: ParsedResult, task: dict) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    if parsed.task_id != task["task_id"]:
        errs.append(f"task_id mismatch: result has {parsed.task_id!r}, expected {task['task_id']!r}")
    if len(parsed.files) > config.MAX_FILES:
        errs.append(f"more than {config.MAX_FILES} files")
    seen, total = set(), 0
    prefixes = task.get("allowed_paths", [])
    for path, content in parsed.files:
        tag = f"{path[:80]!r}"
        pe = safety.check_rel_path(path)
        errs += [f"{tag}: {e}" for e in pe]
        if pe:
            continue
        errs += [f"{tag}: {e}" for e in safety.check_file_name(path)]
        if not safety.under_prefixes(path, prefixes):
            errs.append(f"{tag}: outside allowed_paths of the task")
        key = path.lower()
        if key in seen:
            errs.append(f"{tag}: duplicate path (case-insensitive)")
        seen.add(key)
        b = content.encode("utf-8")
        total += len(b)
        if len(b) > config.MAX_FILE_BYTES:
            errs.append(f"{tag}: larger than {config.MAX_FILE_BYTES} bytes")
        if "\x00" in content:
            errs.append(f"{tag}: binary content (NUL byte)")
        for kind, ln in safety.scan_secrets(content):
            errs.append(f"{tag}: possible secret ({kind}) at line {ln}")
        for ln in safety.scan_injection(content):
            warns.append(f"{tag}: instruction-like text at line {ln} (review manually)")
        if not content:
            warns.append(f"{tag}: empty file")
    if total > config.MAX_TOTAL_BYTES:
        errs.append(f"total size larger than {config.MAX_TOTAL_BYTES} bytes")
    for kind, _line in safety.scan_secrets(parsed.summary):
        errs.append(f"summary: possible secret ({kind})")
    return errs, warns


def package_sha256(task_id: str, files: list[dict]) -> str:
    body = task_id + "\n" + "\n".join(f"{f['path']}\t{f['sha256']}" for f in sorted(files, key=lambda x: x["path"]))
    return _sha(body.encode("utf-8"))


def _write_json(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _unique_dir(base: Path, name: str) -> Path:
    d, k = base / name, 1
    while d.exists():
        k += 1
        d = base / f"{name}-{k}"
    return d


def _move(src: Path, dst_parent: Path) -> Path:
    dst_parent.mkdir(parents=True, exist_ok=True)
    dst = _unique_dir(dst_parent, src.name)
    shutil.move(str(src), str(dst))
    return dst


def intake(root: Path, task: dict, raw: bytes, source: str = "paste") -> IntakeResult:
    root = Path(root).resolve()
    tid = task["task_id"]
    _check_ids(tid)
    if p2link.has_p2_task(root, tid):
        if "p2" not in task:
            raise ValueError(f"{tid} has a P2 record in {p2link.TASK_DIR}: use --task-id (P2 mode); "
                             "a standalone task file would bypass the P2 state checks")
        try:
            p2link.check_state(root, tid)
        except p2link.P2LinkError as e:
            raise ValueError("; ".join(e.problems))
    audit = AuditLog.for_task(root, tid)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_sha = _sha(raw)
    import_id = f"imp-{stamp}-{raw_sha[:8]}"
    if len(raw) > config.MAX_RESULT_BYTES:
        d = _unique_dir(root / config.DIR_REJECTED / tid, import_id)
        d.mkdir(parents=True)
        rep = {"status": "REJECTED", "errors": [f"result larger than {config.MAX_RESULT_BYTES} bytes (not stored)"], "warnings": []}
        _write_json(d / "validation_report.json", rep)
        audit.append("RESULT_REJECTED", tid, "gdaf_bridge", {"import_id": import_id, "raw_sha256": raw_sha, "reason_count": 1})
        return IntakeResult("REJECTED", import_id, d, rep["errors"], [])
    qdir = _unique_dir(root / config.DIR_INCOMING / tid, import_id)
    qdir.mkdir(parents=True)
    (qdir / "raw_result.txt").write_bytes(raw)
    errors, warnings, parsed = [], [], None
    text = None
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or raw[:4] in (b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff") or b"\x00" in raw[:4]:
        errors.append("result file is UTF-16/UTF-32 (e.g. PowerShell 5.1 '>' or Out-File): save it as UTF-8 and import again")
    else:
        try:
            text = raw.decode("utf-8-sig")          # accepts an optional UTF-8 BOM; raw bytes are kept untouched
        except UnicodeDecodeError:
            errors.append("result is not valid UTF-8: save the file as UTF-8 and import again")
    if text is not None:
        try:
            parsed = parse_result(text)
        except ResultFormatError as e:
            errors += e.errors
    if parsed is not None and not errors:
        e2, warnings = validate(parsed, task)
        errors += e2
    if errors:
        _write_json(qdir / "validation_report.json", {"status": "REJECTED", "errors": errors, "warnings": warnings})
        dst = _move(qdir, root / config.DIR_REJECTED / tid)
        audit.append("RESULT_REJECTED", tid, "gdaf_bridge",
                     {"import_id": import_id, "raw_sha256": raw_sha, "error_count": len(errors)})
        return IntakeResult("REJECTED", import_id, dst, errors, warnings)
    files_dir = qdir / "files"
    entries = []
    for path, content in parsed.files:
        target = (files_dir / path).resolve()
        if files_dir.resolve() not in target.parents:       # defense in depth
            raise RuntimeError("path escaped quarantine; aborting")
        target.parent.mkdir(parents=True, exist_ok=True)
        b = content.encode("utf-8")
        target.write_bytes(b)
        entries.append({"path": path, "size": len(b), "sha256": _sha(b)})
    pkg = package_sha256(tid, entries)
    manifest = {
        "schema": config.SCHEMA_VERSION, "task_id": tid, "import_id": import_id, "status": "VALIDATED",
        "source": source, "provider": parsed.provider, "summary": parsed.summary,
        "raw_sha256": raw_sha, "package_sha256": pkg, "files": entries, "warnings": warnings,
        "next": "Owner reviews files/, then runs promote with G3 approval (artifact-specific).",
    }
    _write_json(qdir / "manifest.json", manifest)
    _write_json(qdir / "validation_report.json", {"status": "VALIDATED", "errors": [], "warnings": warnings})
    audit.append("RESULT_VALIDATED", tid, "gdaf_bridge",
                 {"import_id": import_id, "raw_sha256": raw_sha, "package_sha256": pkg,
                  "files": len(entries), "warnings": len(warnings)})
    return IntakeResult("VALIDATED", import_id, qdir, [], warnings, pkg)


def _check_ids(task_id: str, import_id: str | None = None) -> None:
    """IDs come from the command line: allow only the exact formats we generate (no '..', '/', '\\')."""
    if not isinstance(task_id, str) or not config.TASK_ID_RE.fullmatch(task_id):
        raise ValueError("task_id must look like GDAF-YYYYMMDD-XXXX")
    if import_id is not None and (not isinstance(import_id, str) or not config.IMPORT_ID_RE.fullmatch(import_id)):
        raise ValueError("import_id must look like imp-YYYYMMDDTHHMMSSZ-xxxxxxxx")


def _require_p2_state(root: Path, task_id: str) -> None:
    """When the Task has a P2 record, a human decision on an import is only valid while P2 says HANDED_OFF."""
    try:
        p2link.check_state(root, task_id)
    except p2link.P2LinkError as e:
        raise ValueError("; ".join(e.problems))


def _load_incoming(root: Path, task_id: str, import_id: str):
    _check_ids(task_id, import_id)
    base = (Path(root).resolve() / config.DIR_INCOMING).resolve()
    d = base / task_id / import_id
    if base not in d.resolve().parents:                    # defense in depth
        raise ValueError("import folder is outside Incoming")
    mf = d / "manifest.json"
    if not mf.is_file():
        raise ValueError(f"no validated import {import_id} for {task_id} in Incoming")
    m = json.loads(mf.read_text(encoding="utf-8"))
    if m.get("status") != "VALIDATED":
        raise ValueError("import is not in VALIDATED status")
    return d, m


def _check_approver(approver: str) -> None:
    if not isinstance(approver, str) or not approver.strip():
        raise ValueError("approver name is required")
    if config.FORBIDDEN_APPROVER_RE.search(approver):
        raise ValueError("approver must be a human name; AI/agent identities cannot approve (no self-approval)")


def promote(root: Path, task_id: str, import_id: str, approver: str, confirm: str) -> Path:
    """G3 import approval. 'confirm' = first 12 hex chars of package_sha256, binding the approval to this artifact."""
    root = Path(root).resolve()
    _check_approver(approver)
    d, m = _load_incoming(root, task_id, import_id)
    _require_p2_state(root, task_id)
    if len(confirm) < 12 or not m["package_sha256"].startswith(confirm.lower()):
        raise ValueError("confirm hash does not match this package (G3 approval is artifact-specific)")
    files_dir = d / "files"
    on_disk = {p.relative_to(files_dir).as_posix() for p in files_dir.rglob("*") if p.is_file()}
    if on_disk != {f["path"] for f in m["files"]}:
        raise ValueError("files on disk differ from manifest (tampering?)")
    for f in m["files"]:
        if _sha((files_dir / f["path"]).read_bytes()) != f["sha256"]:
            raise ValueError(f"hash mismatch for {f['path']} (tampering?)")
    approval = {"gate": "G3 Import approval", "decision": "APPROVED", "approver": approver.strip(),
                "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "task_id": task_id, "import_id": import_id, "package_sha256": m["package_sha256"]}
    _write_json(d / "approval_G3.json", approval)
    dst = _move(d, root / config.DIR_REVIEW / task_id)
    AuditLog.for_task(root, task_id).append("IMPORT_APPROVED_G3", task_id, approver.strip(),
                          {"import_id": import_id, "package_sha256": m["package_sha256"]})
    return dst


def reject(root: Path, task_id: str, import_id: str, approver: str, reason: str) -> Path:
    root = Path(root).resolve()
    _check_approver(approver)
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("approver and reason are required")
    d, _ = _load_incoming(root, task_id, import_id)
    _require_p2_state(root, task_id)
    _write_json(d / "human_rejection.json", {"approver": approver.strip(), "reason": reason.strip(),
                "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    dst = _move(d, root / config.DIR_REJECTED / task_id)
    AuditLog.for_task(root, task_id).append("IMPORT_REJECTED_BY_HUMAN", task_id, approver.strip(), {"import_id": import_id})
    return dst
