"""Allowlist / deny rules and secret patterns. Defaults mirror P3 (gdaf_bridge.config/safety):
P4 must never be more permissive than P3, because it re-checks what P3 already accepted."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .pathsafe import PathViolation, normalize_rel

DEFAULT_CONFIG = {
    "text_extensions": [".gd", ".gdshader", ".tscn", ".tres", ".cfg", ".json", ".md", ".txt", ".csv", ".py"],
    "deny_suffix": [".pem", ".key", ".pfx", ".p12", ".kdbx", ".exe", ".dll", ".bat", ".cmd", ".ps1", ".sh",
                    ".msi", ".com", ".scr", ".vbs", ".js", ".sqlite", ".sqlite3", ".db"],
    "deny_name_parts": ["secret", "credential", "token", "password", "id_rsa", "id_ed25519"],
    "forbidden_approver_pattern": r"\b(ai|claude|chatgpt|gpt|llm|gemini|copilot|ollama|qwen|orchestrator|agent|bot|assistant|gdaf-tool|system)\b",
    "protected_roots": ["00_Governance", "01_Project_Knowledge", "02_AI_Framework", "03_Task_Manager",
                        "04_Workspace/Incoming", "04_Workspace/Prepared", "06_Test_Evidence", "08_Release",
                        "scripts", "docs"],
    "max_files": 50,
    "max_file_bytes": 256 * 1024,
    "max_total_bytes": 2 * 1024 * 1024,
    "max_diff_lines": 5000,
}

_SECRET_RULES = [
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("API key (sk- style)", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("Bearer token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{20,}")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("credential assignment",
     re.compile(r"(?i)\b(api[_-]?key|secret|password|passwd|token|access[_-]?key)\b\s*[:=]\s*[\"']?[A-Za-z0-9/+_\-]{16,}")),
]


def load_config(path=None) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    p = Path(path) if path else Path(__file__).resolve().parent.parent / "p4_config.json"
    if p.is_file():
        cfg.update(json.loads(p.read_text(encoding="utf-8-sig")))
    return cfg


def name_problems(rel: str, cfg: dict) -> list:
    errs = []
    parts = rel.split("/")
    if any(p.startswith(".") for p in parts):
        errs.append("hidden file or folder not allowed")
    name = parts[-1].lower()
    dot = name.rfind(".")
    ext = name[dot:] if dot > 0 else ""
    if name.startswith(".env"):
        errs.append("environment file not allowed")
    if ext in cfg["deny_suffix"]:
        errs.append(f"extension {ext} is denied")
    elif ext not in cfg["text_extensions"]:
        errs.append(f"extension {ext or '(none)'} is not in the allowlist")
    if any(part in name for part in cfg["deny_name_parts"]):
        errs.append("file name suggests sensitive content")
    return errs


def normalize_scopes(items):
    """Return (scopes, errors). Entries are directory prefixes or exact files."""
    out, errs = [], []
    if not isinstance(items, list) or not items:
        return out, []
    for s in items:
        try:
            out.append(normalize_rel(str(s).rstrip("/\\")))
        except PathViolation as ex:
            errs.append(f"invalid scope entry: {ex}")
    return out, errs


def in_scope(target: str, scopes) -> bool:
    t = target.lower()
    return any(t == s.lower() or t.startswith(s.lower() + "/") for s in scopes)


def secret_hits(text: str):
    """Return [(kind, line_number)]. The matched value is never returned."""
    hits = []
    for no, line in enumerate(text.split("\n"), 1):
        for kind, rx in _SECRET_RULES:
            if rx.search(line):
                hits.append((kind, no))
    return hits


def approver_ok(name, cfg) -> bool:
    if not isinstance(name, str) or not name.strip():
        return False
    return not re.search(cfg["forbidden_approver_pattern"], name, re.IGNORECASE)
