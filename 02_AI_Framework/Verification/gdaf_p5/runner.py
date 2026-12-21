"""Tool discovery and process execution: scrubbed environment, timeout, process-tree kill.

This is NOT a security sandbox: executed code runs with the current user's rights."""
from __future__ import annotations

import os
import shutil
import signal
import site
import subprocess
import sys
from pathlib import Path

from gdaf_p4.policy import secret_hits

MAX_LOG = 1_000_000
_KEEP_ENV = ("PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "LANG", "LC_ALL",
             "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE")


def find_tools(root: Path, environ=None) -> dict:
    """Return {name: [command...] or None}. Order: env override, <root>/.venv, <root>/tools, PATH."""
    env = os.environ if environ is None else environ
    venv = [root / ".venv" / "Scripts", root / ".venv" / "bin"]

    def look(names, var):
        v = env.get(var)
        if v:
            return [v] if Path(v).is_file() else None
        for d in venv:
            for n in names:
                for p in (d / (n + ".exe"), d / n):
                    if p.is_file():
                        return [str(p)]
        for n in names:
            w = shutil.which(n, path=env.get("PATH"))
            if w:
                return [w]
        return None

    godot = None
    if not env.get("GDAF_GODOT") and (root / "tools").is_dir():
        found = sorted(p for p in (root / "tools").rglob("*") if p.is_file()
                       and p.name.lower().startswith("godot") and p.suffix.lower() in (".exe", ".x86_64"))
        # On Windows the *_console.exe build is the one that reliably writes to redirected output.
        found.sort(key=lambda p: "console" not in p.name.lower())
        godot = [str(found[0])] if found else None
    return {
        "gdlint": look(["gdlint"], "GDAF_GDLINT"),
        "gdformat": look(["gdformat"], "GDAF_GDFORMAT"),
        "godot": godot or look(["godot", "godot4", "Godot"], "GDAF_GODOT"),
        "ruff": look(["ruff"], "GDAF_RUFF"),
    }


def clean_env(home: Path) -> dict:
    """Minimal environment: no API keys or tokens are inherited; HOME/TEMP point into the sandbox."""
    env = {k: os.environ[k] for k in _KEEP_ENV if k in os.environ}
    # Tools installed with "pip install --user" live under APPDATA/HOME, which is redirected below.
    env["PYTHONUSERBASE"] = os.environ.get("PYTHONUSERBASE") or site.getuserbase()
    for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_DATA_HOME", "XDG_CONFIG_HOME",
              "XDG_CACHE_HOME", "TEMP", "TMP", "TMPDIR"):
        d = home / k.lower()
        d.mkdir(parents=True, exist_ok=True)
        env[k] = str(d)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _kill_tree(proc):
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    proc.kill()


def run(cmd, cwd: Path, home: Path, timeout: int):
    """Return (exit_code or None on timeout / launch failure, output text)."""
    env = clean_env(home)
    out = home / "output.tmp"
    with open(out, "wb") as fh:
        try:
            proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=fh,
                                    stderr=subprocess.STDOUT, start_new_session=sys.platform != "win32")
        except OSError as ex:
            return None, f"cannot start: {type(ex).__name__}: {ex.strerror}\n"
        note = ""
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            proc.wait()
            code, note = None, f"\n[P5] TIMEOUT after {timeout}s; process tree killed\n"
        except BaseException:
            _kill_tree(proc)
            raise
    with open(out, "rb") as fh:
        data = fh.read(MAX_LOG + 1)
    text = data[:MAX_LOG].decode("utf-8", "replace").replace("\r\n", "\n")
    if len(data) > MAX_LOG:
        text += "\n[P5] output truncated\n"
    return code, text + note


def redact(text: str) -> str:
    """Drop whole lines that look like they contain a credential before writing evidence."""
    bad = {line for _, line in secret_hits(text)}
    return "\n".join("[P5] line removed: possible secret" if i in bad else ln
                     for i, ln in enumerate(text.split("\n"), 1))
