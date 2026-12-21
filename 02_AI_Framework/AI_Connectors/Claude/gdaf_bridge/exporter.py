"""Prompt exporter: Task + context files -> a prompt package the human sends to Claude manually."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from string import Template

from . import config, p2link, safety
from .audit import AuditLog

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "Prompt_Template.md"
RESULT_FORMAT_PATH = Path(__file__).resolve().parent.parent / "Result_Format.md"
FORMAT_HEADING = "## Định dạng kết quả bắt buộc"          # section of the P2 template that P3 replaces
P2_PLACEHOLDERS = {"TASK_ID", "CHANGE_ID", "AGENT", "OBJECTIVE", "SCOPE_IN", "SCOPE_OUT",
                   "ACCEPTANCE_CRITERIA", "MANIFEST_ID", "CONTEXT_HASH", "CONTEXT_FILES"}


class ExportError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def load_task(path: Path) -> dict:
    """Minimal task record needed by P3. P2 Task schema will supersede this."""
    try:
        t = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ExportError([f"cannot read task file: {e}"])
    p = []
    tid = t.get("task_id", "")
    if not config.TASK_ID_RE.fullmatch(str(tid)):
        p.append("task_id must look like GDAF-YYYYMMDD-XXXX")
    for k in ("title", "objective"):
        if not str(t.get(k, "")).strip():
            p.append(f"missing {k}")
    for k in ("scope_in", "acceptance_criteria", "allowed_paths"):
        v = t.get(k)
        if not isinstance(v, list) or not v or not all(isinstance(x, str) and x.strip() for x in v):
            p.append(f"{k} must be a non-empty list of strings")
    if not isinstance(t.get("scope_out", []), list):
        p.append("scope_out must be a list")
    if t.get("data_class") not in config.DATA_CLASSES_SENDABLE:
        p.append("data_class must be PUBLIC or PROJECT (CONFIDENTIAL/SECRET are not sent to external providers)")
    if t.get("permission_level") not in config.PERMISSION_LEVELS:
        p.append("permission_level must be P1, P2 or P3 (AI never exceeds P3)")
    for ap in t.get("allowed_paths", []) if isinstance(t.get("allowed_paths"), list) else []:
        base = ap[:-1] if ap.endswith("/") else ap
        probs = safety.check_rel_path(base)
        if probs:
            p.append(f"allowed_paths entry {ap!r}: {probs[0]}")
    if p:
        raise ExportError(p)
    return t


def _bullets(items) -> str:
    return "\n".join(f"- {x}" for x in items) if items else "- (không có)"


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def collect_context(root: Path, files: list[str], base: Path | None = None,
                    expected: dict | None = None) -> list[dict]:
    """Read context files. base = folder the paths are relative to (default: root).
    expected = {path: (sha256, size)} from a P2 manifest: a file that changed since the manifest is refused.
    GDAF runtime areas are excluded only when base is the GDAF root itself."""
    root = Path(root).resolve()
    base = Path(base).resolve() if base else root
    problems, out, total = [], [], 0
    seen = set()
    for f in files:
        p = Path(f)
        raw = p if p.is_absolute() else base / p
        if raw.is_symlink():
            problems.append(f"{f}: symlink not allowed")
            continue
        rp = raw.resolve()
        try:
            rel = rp.relative_to(base).as_posix()
        except ValueError:
            problems.append(f"{f}: outside the project root" if base != root else f"{f}: outside GDAF root")
            continue
        if not rp.is_file():
            problems.append(f"{rel}: not a regular file")
            continue
        if rel in seen:
            continue
        seen.add(rel)
        errs = safety.check_rel_path(rel) + safety.check_file_name(rel)
        if base == root and rel.startswith((".git/", "04_Workspace/", "05_Sandbox/", "07_Logs/", ".venv/")):
            errs.append("area is excluded from context")
        if errs:
            problems.append(f"{rel}: {errs[0]}")
            continue
        data = rp.read_bytes()
        if len(data) > config.MAX_CONTEXT_FILE_BYTES:
            problems.append(f"{rel}: larger than {config.MAX_CONTEXT_FILE_BYTES} bytes")
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            problems.append(f"{rel}: not UTF-8 text")
            continue
        if "\x00" in text:
            problems.append(f"{rel}: binary content")
            continue
        if config.CTX_END in text:
            problems.append(f"{rel}: contains the context end marker")
            continue
        for kind, line in safety.scan_secrets(text):
            problems.append(f"{rel}: possible secret ({kind}) at line {line}")
        if expected is not None:
            want = expected.get(rel)
            if want is None:
                problems.append(f"{rel}: not listed in the P2 manifest")
                continue
            if (_sha256(data), len(data)) != (want[0], want[1]):
                problems.append(f"{rel}: changed since the P2 manifest was built (rebuild it with New-GDAFManifest.ps1; "
                                "G2 must be recorded again)")
                continue
        total += len(data)
        out.append({"path": rel, "text": text, "size": len(data), "sha256": _sha256(data)})
    if total > config.MAX_CONTEXT_TOTAL_BYTES:
        problems.append(f"total context larger than {config.MAX_CONTEXT_TOTAL_BYTES} bytes")
    if problems:
        raise ExportError(problems)
    return out


def export_prompt(root: Path, task_file: Path, context_files: list[str]) -> dict:
    """Standalone mode (task file written by hand). Refused when the Task already has a P2 record,
    otherwise it would bypass the P2 state, G2 and manifest checks."""
    root = Path(root).resolve()
    task = load_task(task_file)
    if p2link.has_p2_task(root, task["task_id"]):
        raise ExportError([f"{task['task_id']} has a P2 record in {p2link.TASK_DIR}: use --task-id (P2 mode); "
                           "the standalone --task file would bypass the P2 state and G2 checks"])
    ctx = collect_context(root, context_files)
    blocks = []
    for c in ctx:
        blocks.append(config.CTX_START.format(path=c["path"]) + "\n" + c["text"].rstrip("\n") + "\n" + config.CTX_END)
    context_block = "\n\n".join(blocks) if blocks else "(không có file ngữ cảnh)"
    prompt = Template(TEMPLATE_PATH.read_text(encoding="utf-8")).substitute(
        task_id=task["task_id"], title=task["title"], objective=task["objective"],
        scope_in=_bullets(task["scope_in"]), scope_out=_bullets(task.get("scope_out", [])),
        acceptance=_bullets(task["acceptance_criteria"]), allowed_paths=_bullets(task["allowed_paths"]),
        context_block=context_block)
    base = root / config.DIR_PREPARED / task["task_id"]
    n = 1
    while (base / f"v{n:03d}").exists():
        n += 1
    out_dir = base / f"v{n:03d}"
    out_dir.mkdir(parents=True)
    pbytes = prompt.encode("utf-8")
    (out_dir / "prompt.md").write_bytes(pbytes)
    manifest = {
        "schema": config.SCHEMA_VERSION, "task_id": task["task_id"], "version": n,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_class": task["data_class"], "provider": "claude-free-manual",
        "prompt_sha256": _sha256(pbytes), "prompt_bytes": len(pbytes),
        "context_files": [{k: c[k] for k in ("path", "size", "sha256")} for c in ctx],
        "notes": "G2 (execution authorization) must be recorded by the Owner before the prompt is sent.",
    }
    (out_dir / "context_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AuditLog.for_task(root, task["task_id"]).append("PROMPT_EXPORTED", task["task_id"], "gdaf_bridge",
                          {"version": n, "prompt_sha256": manifest["prompt_sha256"], "context_files": len(ctx)})
    return {"dir": out_dir, "prompt": out_dir / "prompt.md", "manifest": manifest}


# ---------------------------------------------------------------------------------------------- P2 mode
def _p2_template_body(root: Path) -> tuple[str, str]:
    """Body of the P2 prompt template (the text between the two '=====' lines) and the SHA-256 of the file."""
    tp = Path(root) / p2link.TEMPLATE_REL
    try:
        raw = tp.read_bytes()
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise ExportError([f"cannot read the P2 prompt template {p2link.TEMPLATE_REL}: {e}"])
    lines = text.replace("\r\n", "\n").split("\n")
    marks = [i for i, ln in enumerate(lines) if ln.strip() == "====="]
    if len(marks) != 2:
        raise ExportError(["P2 prompt template must contain exactly two '=====' lines around the prompt body"])
    return "\n".join(lines[marks[0] + 1:marks[1]]).strip("\n"), _sha256(raw)


def render_p2_prompt(root: Path, ctxinfo: "p2link.P2Context", ctx: list[dict]) -> tuple[str, str]:
    """Fill the P2 template (GDAF-TPL-002) and replace its result-format section with P3's GDAF-RESULT v1 block.
    Single-pass substitution: inserted values (including file contents) are never re-scanned for placeholders."""
    body, tpl_sha = _p2_template_body(root)
    names = set(re.findall(r"\{\{([A-Za-z0-9_]+)\}\}", body))
    unknown = sorted(names - P2_PLACEHOLDERS)
    if unknown:
        raise ExportError([f"P2 template has unknown placeholders: {', '.join(unknown)} (P3 must be updated with the template)"])
    for need in ("TASK_ID", "CONTEXT_FILES"):
        if need not in names:
            raise ExportError([f"P2 template lacks the {{{{{need}}}}} placeholder"])
    cut = body.find(FORMAT_HEADING)
    if cut < 0:
        raise ExportError([f"P2 template lacks the section {FORMAT_HEADING!r} that P3 replaces with GDAF-RESULT v1"])
    fmt = Template(RESULT_FORMAT_PATH.read_text(encoding="utf-8")).substitute(
        task_id=ctxinfo.task["task_id"], allowed_paths=_bullets(ctxinfo.task["allowed_paths"]))
    body = body[:cut].rstrip("\n") + "\n\n" + fmt.strip("\n")
    blocks = [config.CTX_START.format(path=c["path"]) + "\n" + c["text"].rstrip("\n") + "\n" + config.CTX_END for c in ctx]
    t = ctxinfo.task
    values = {
        "TASK_ID": t["task_id"], "CHANGE_ID": t["p2"]["change_id"] or "-", "AGENT": t["p2"]["agent"],
        "OBJECTIVE": t["objective"], "SCOPE_IN": _bullets(t["scope_in"]), "SCOPE_OUT": _bullets(t["scope_out"]),
        "ACCEPTANCE_CRITERIA": _bullets(t["acceptance_criteria"]), "MANIFEST_ID": ctxinfo.manifest_id,
        "CONTEXT_HASH": ctxinfo.context_hash, "CONTEXT_FILES": "\n\n".join(blocks) if blocks else "(không có file ngữ cảnh)",
    }
    prompt = re.sub(r"\{\{([A-Za-z0-9_]+)\}\}", lambda m: values[m.group(1)], body)
    return prompt + "\n", tpl_sha


def export_prompt_p2(root: Path, task_id: str) -> dict:
    """P2 mode: Task data, scope and context come from 03_Task_Manager (read-only). Needs state HANDED_OFF."""
    root = Path(root).resolve()
    try:
        info = p2link.load(root, task_id)
    except p2link.P2LinkError as e:
        raise ExportError(e.problems)
    ctx = collect_context(root, [f["path"] for f in info.files], base=info.project_root,
                          expected={f["path"]: (f["sha256"], f["size"]) for f in info.files})
    prompt, tpl_sha = render_p2_prompt(root, info, ctx)
    base = root / config.DIR_PREPARED / task_id
    n = 1
    while (base / f"v{n:03d}").exists():
        n += 1
    out_dir = base / f"v{n:03d}"
    out_dir.mkdir(parents=True)
    pbytes = prompt.encode("utf-8")
    (out_dir / "prompt.md").write_bytes(pbytes)
    manifest = {
        "schema": config.SCHEMA_VERSION, "task_id": task_id, "version": n,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_class": info.task["data_class"], "provider": "claude-free-manual",
        "prompt_sha256": _sha256(pbytes), "prompt_bytes": len(pbytes),
        "context_files": [{k: c[k] for k in ("path", "size", "sha256")} for c in ctx],
        "p2": {"manifest_id": info.manifest_id, "context_hash": info.context_hash, "state": info.task["p2"]["state"],
               "template": p2link.TEMPLATE_REL, "template_sha256": tpl_sha},
        "notes": "G2 was verified in the P2 record (state HANDED_OFF). You send the prompt yourself.",
    }
    (out_dir / "context_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    AuditLog.for_task(root, task_id).append(
        "PROMPT_EXPORTED", task_id, "gdaf_bridge",
        {"version": n, "prompt_sha256": manifest["prompt_sha256"], "context_files": len(ctx),
         "p2_manifest": info.manifest_id, "p2_context_hash12": info.context_hash[:12]})
    return {"dir": out_dir, "prompt": out_dir / "prompt.md", "manifest": manifest, "warnings": info.warnings}
