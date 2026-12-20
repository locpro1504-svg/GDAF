"""Prompt exporter: Task + context files -> a prompt package the human sends to Claude manually."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from string import Template

from . import config, safety
from .audit import AuditLog

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "Prompt_Template.md"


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
    if not config.TASK_ID_RE.match(str(tid)):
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


def collect_context(root: Path, files: list[str]) -> list[dict]:
    root = Path(root).resolve()
    problems, out, total = [], [], 0
    seen = set()
    for f in files:
        p = Path(f)
        raw = p if p.is_absolute() else root / p
        if raw.is_symlink():
            problems.append(f"{f}: symlink not allowed"); continue
        rp = raw.resolve()
        try:
            rel = rp.relative_to(root).as_posix()
        except ValueError:
            problems.append(f"{f}: outside GDAF root"); continue
        if not rp.is_file():
            problems.append(f"{rel}: not a regular file"); continue
        if rel in seen:
            continue
        seen.add(rel)
        errs = safety.check_rel_path(rel) + safety.check_file_name(rel)
        if rel.startswith((".git/", "04_Workspace/", "05_Sandbox/", "07_Logs/", ".venv/")):
            errs.append("area is excluded from context")
        if errs:
            problems.append(f"{rel}: {errs[0]}"); continue
        data = rp.read_bytes()
        if len(data) > config.MAX_CONTEXT_FILE_BYTES:
            problems.append(f"{rel}: larger than {config.MAX_CONTEXT_FILE_BYTES} bytes"); continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            problems.append(f"{rel}: not UTF-8 text"); continue
        if "\x00" in text:
            problems.append(f"{rel}: binary content"); continue
        if config.CTX_END in text:
            problems.append(f"{rel}: contains the context end marker"); continue
        for kind, line in safety.scan_secrets(text):
            problems.append(f"{rel}: possible secret ({kind}) at line {line}")
        total += len(data)
        out.append({"path": rel, "text": text, "size": len(data), "sha256": _sha256(data)})
    if total > config.MAX_CONTEXT_TOTAL_BYTES:
        problems.append(f"total context larger than {config.MAX_CONTEXT_TOTAL_BYTES} bytes")
    if problems:
        raise ExportError(problems)
    return out


def export_prompt(root: Path, task_file: Path, context_files: list[str]) -> dict:
    root = Path(root).resolve()
    task = load_task(task_file)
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
    AuditLog(root).append("PROMPT_EXPORTED", task["task_id"], "gdaf_bridge",
                          {"version": n, "prompt_sha256": manifest["prompt_sha256"], "context_files": len(ctx)})
    return {"dir": out_dir, "prompt": out_dir / "prompt.md", "manifest": manifest}
