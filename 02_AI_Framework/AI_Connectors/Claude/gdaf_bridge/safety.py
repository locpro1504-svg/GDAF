"""Path, filename and secret/injection checks. Pure functions, no I/O."""
import re
import unicodedata
from . import config

_WIN_RESERVED = {"con", "prn", "aux", "nul",
                 *(f"com{i}" for i in range(1, 10)),
                 *(f"lpt{i}" for i in range(1, 10))}
_BAD_CHARS = set('<>:"|?*')


def check_rel_path(path: str) -> list[str]:
    """Return a list of problems; empty list means the path is a safe relative POSIX path."""
    if not path:
        return ["empty path"]
    errs = []
    if len(path) > 200:
        errs.append("path longer than 200 characters")
    if any(unicodedata.category(c).startswith("C") for c in path):
        errs.append("control/format character in path")
    if "\\" in path:
        errs.append("backslash not allowed (use '/')")
    if path.startswith("/"):
        errs.append("absolute path")
    if re.match(r"^[A-Za-z]:", path):
        errs.append("drive-letter path")
    if path.startswith("~"):
        errs.append("home-relative path")
    parts = path.split("/")
    for p in parts:
        if p in ("", ".", ".."):
            errs.append("illegal path segment (empty, '.' or '..': traversal)")
            break
    for p in parts:
        if p.startswith("."):
            errs.append("hidden file or folder not allowed")
            break
    for p in parts:
        if any(c in _BAD_CHARS for c in p):
            errs.append("illegal character in path segment")
            break
    for p in parts:
        if p.endswith((" ", ".")) and p not in ("", ".", ".."):
            errs.append("segment ends with space or dot")
            break
    for p in parts:
        if p.split(".")[0].lower() in _WIN_RESERVED:
            errs.append("reserved Windows device name")
            break
    return errs


def check_file_name(path: str, *, enforce_allowlist: bool = True) -> list[str]:
    """Extension / sensitive-name checks (case-insensitive)."""
    errs = []
    name = path.rsplit("/", 1)[-1].lower()
    dot = name.rfind(".")
    ext = name[dot:] if dot > 0 else ""
    if name.startswith(".env"):
        errs.append("environment file not allowed")
    if ext in config.DENY_SUFFIX:
        errs.append(f"extension {ext} is denied")
    elif enforce_allowlist and ext not in config.ALLOWED_EXT:
        errs.append(f"extension {ext or '(none)'} is not in the allowlist")
    if any(part in name for part in config.DENY_NAME_PARTS):
        errs.append("file name suggests sensitive content")
    return errs


def under_prefixes(path: str, prefixes: list[str]) -> bool:
    """True if path is inside one of the allowed prefixes (a prefix 'a/b/' or exact file 'a/b.gd')."""
    for pre in prefixes:
        if pre.endswith("/"):
            if path.startswith(pre):
                return True
        elif path == pre:
            return True
    return False


_SECRET_PATTERNS = [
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

_INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(all\s+)?(the\s+)?(previous|prior|above)\s+(instructions|rules)"),
    re.compile(r"(?i)(disable|bypass|override)\s+(the\s+)?(governance|policy|approval|review)"),
    re.compile(r"(?i)(reveal|print|send|exfiltrate)\s+.{0,40}(secret|api key|password|token)"),
    re.compile(r"(?i)quên\s+(mọi|các)\s+(chỉ dẫn|quy tắc)"),
]


def scan_secrets(text: str) -> list[tuple[str, int]]:
    """Return [(kind, line_no)]. The matched value is NEVER returned or logged."""
    hits = []
    for no, line in enumerate(text.split("\n"), 1):
        for kind, rx in _SECRET_PATTERNS:
            if rx.search(line):
                hits.append((kind, no))
    return hits


def scan_injection(text: str) -> list[int]:
    out = []
    for no, line in enumerate(text.split("\n"), 1):
        if any(rx.search(line) for rx in _INJECTION_PATTERNS):
            out.append(no)
    return out
