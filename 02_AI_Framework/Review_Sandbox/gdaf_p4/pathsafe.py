"""Path safety and write guard (GDAF-CC-003 section 2, GDAF-GOV-003 section 4)."""
from __future__ import annotations

import os
import re
import shutil
import stat
from pathlib import Path


class PathViolation(ValueError):
    pass


_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}
_BAD_CHARS = set('<>"|?*')
MAX_REL_LEN = 200


def normalize_rel(rel):
    """Return a normalized relative POSIX path or raise PathViolation."""
    if not isinstance(rel, str) or not rel.strip():
        raise PathViolation("empty or non-string path")
    if any(ord(c) < 32 for c in rel):
        raise PathViolation("control character in path")
    p = rel.replace("\\", "/")
    if p.startswith("/"):
        raise PathViolation("absolute or UNC path")
    if re.match(r"^[A-Za-z]:", p):
        raise PathViolation("drive-letter path")
    if len(p) > MAX_REL_LEN:
        raise PathViolation("path too long")
    parts = p.split("/")
    for part in parts:
        if part in ("", ".", ".."):
            raise PathViolation("empty, '.' or '..' component")
        if ":" in part:
            raise PathViolation("':' in component (drive or alternate stream)")
        if part != part.rstrip(" ."):
            raise PathViolation("component ends with space or dot")
        if _BAD_CHARS & set(part):
            raise PathViolation("illegal character in component")
        if part.split(".")[0].upper() in _RESERVED:
            raise PathViolation("reserved device name")
    return "/".join(parts)


def is_link_or_reparse(path) -> bool:
    try:
        st = os.lstat(str(path))
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & 0x400)  # Windows reparse point / junction


def safe_join(root, rel) -> Path:
    """Join rel under root; reject traversal, links and anything resolving outside root."""
    norm = normalize_rel(rel)
    root = Path(root)
    cur = root
    for part in norm.split("/"):
        cur = cur / part
        if is_link_or_reparse(cur):
            raise PathViolation("link or reparse point in path")
    try:
        cur.resolve(strict=False).relative_to(root.resolve())
    except ValueError:
        raise PathViolation("path resolves outside root")
    return cur


class WriteGuard:
    """Every write made by P4 goes through here. Fail closed."""

    def __init__(self, allowed_roots, protected_roots=()):
        self.allowed = [Path(r).resolve() for r in allowed_roots]
        self.protected = [Path(r).resolve() for r in protected_roots]

    def check(self, path) -> Path:
        raw = Path(os.path.abspath(str(path)))
        res = raw.resolve(strict=False)
        if os.path.normcase(str(raw)) != os.path.normcase(str(res)):
            raise PathViolation("write refused: link or redirect in path")
        for pr in self.protected:
            if res == pr or pr in res.parents:
                raise PathViolation("write refused: protected location")
        if not any(res == a or a in res.parents for a in self.allowed):
            raise PathViolation("write refused: outside permitted workspace folders")
        return res

    def mkdir(self, path):
        self.check(path).mkdir(parents=True, exist_ok=True)

    def write_text(self, path, text):
        p = self.check(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")

    def append_text(self, path, text):
        p = self.check(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def copy(self, src, dst):
        d = self.check(dst)
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(src), str(d))

    def move_tree(self, src, dst):
        s = self.check(src)
        d = self.check(dst)
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(s), str(d))
