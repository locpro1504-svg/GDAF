"""Allowlist / deny list / secret patterns (GDAF-GOV-003 s4, GOV-004 s2, CC-003 s2)."""
from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

from .pathsafe import PathViolation, normalize_rel

DEFAULT_CONFIG = {
    "approvers": ["Human Project Owner"],
    "forbidden_approver_pattern": r"\b(claude|chatgpt|gpt|llm|ai|bot|agent|orchestrator|assistant)\b",
    "text_extensions": [".gd", ".gdshader", ".gdshaderinc", ".tscn", ".tres", ".cfg", ".ini", ".json", ".md",
                        ".txt", ".csv", ".py", ".ps1", ".toml", ".yml", ".yaml", ".xml", ".cs", ".import", ".uid"],
    "binary_extensions_allowed": [],
    "deny_name_patterns": [".env", ".env.*", "*.pem", "*.key", "*.pfx", "*.p12", "id_rsa*", "id_ed25519*",
                           "*.kdbx", "*credentials*", "*secret*", "*token*", "cookies", "login data",
                           ".gitmodules", ".gitconfig"],
    "deny_dir_names": [".git", ".venv", "node_modules", "local storage", "session storage"],
    "protected_roots": ["00_Governance", "01_Project_Knowledge", "02_AI_Framework", "03_Task_Manager",
                        "04_Workspace/Incoming", "06_Test_Evidence", "06_Game_Project", "08_Release"],
    "max_file_bytes": 2000000,
    "max_files": 200,
    "max_diff_lines": 5000,
}

_SECRET_RULES = [
    ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("AWS_ACCESS_KEY", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("GITHUB_TOKEN", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("API_KEY_LIKE", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("ASSIGNED_SECRET", re.compile(r"(?i)(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']")),
]


def load_config(path=None) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    p = Path(path) if path else Path(__file__).resolve().parent.parent / "p4_config.json"
    if p.is_file():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    return cfg


def ext_of(rel: str) -> str:
    return Path(rel).suffix.lower()


def deny_reason(rel: str, cfg: dict):
    parts = rel.split("/")
    for part in parts[:-1]:
        if part.lower() in cfg["deny_dir_names"]:
            return f"denied directory '{part}'"
    for part in parts:
        low = part.lower()
        if low in cfg["deny_dir_names"]:
            return f"denied name '{part}'"
        for pat in cfg["deny_name_patterns"]:
            if fnmatch.fnmatchcase(low, pat.lower()):
                return f"denied name pattern '{pat}'"
    return None


def normalize_scopes(items):
    """Return (scopes, errors). Scope entries are directory prefixes or exact files."""
    out, errs = [], []
    if not isinstance(items, list) or not items:
        return out, ["scope list missing or empty"]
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
    """Return [(rule, line_number)]. Never returns the matched value."""
    hits = []
    for no, line in enumerate(text.splitlines(), 1):
        for name, rx in _SECRET_RULES:
            if rx.search(line):
                hits.append((name, no))
    return hits


def approver_ok(name, cfg) -> bool:
    if not isinstance(name, str) or not name.strip():
        return False
    if re.search(cfg["forbidden_approver_pattern"], name, re.IGNORECASE):
        return False
    return name in cfg["approvers"]
