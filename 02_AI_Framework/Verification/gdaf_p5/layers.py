"""The three verification layers. Each returns a Layer with status PASS, FAIL or SKIPPED."""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import runner

NOT_CONFIRMED = "code execution was not confirmed by a human at an interactive terminal (WF-004 G5)"
_RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)
_SKIP = re.compile(r"^OK \(.*?skipped=(\d+)", re.M)
_GODOT_ERR = re.compile(r"^\s*(SCRIPT ERROR|Parse Error|ERROR: Failed to load)", re.M)


@dataclass
class Layer:
    name: str
    status: str
    reason: str = ""
    tool_version: str = ""
    log: list = field(default_factory=list)


@dataclass
class Job:
    project: Path          # sandbox copy: baseline + package overlay
    home: Path             # scratch HOME/TEMP for child processes
    changed: list          # package paths (POSIX, relative)
    tools: dict
    timeout: int
    confirm: object        # () -> bool, asks the human at most once

    def run(self, cmd, log, cwd=None):
        code, text = runner.run(cmd, cwd or self.project, self.home, self.timeout)
        shown = [Path(cmd[0]).name] + [str(c) for c in cmd[1:]]
        log.append(f"$ {' '.join(shown)}\n{text}\n[exit {code}]\n")
        return code, text

    def version(self, cmd):
        code, text = runner.run(cmd + ["--version"], self.home, self.home, 30)
        lines = text.strip().splitlines()
        return lines[0][:80] if code == 0 and lines else "unknown"


def _test_dirs(project: Path):
    return sorted({p.parent for p in project.rglob("test*.py") if p.is_file()})


def python_unittest(job: Job) -> Layer:
    L = Layer("python_unittest", "SKIPPED", tool_version="Python %d.%d.%d" % sys.version_info[:3])
    py = [p for p in job.changed if p.lower().endswith(".py")]
    failed = []
    for rel in py:  # syntax check without executing anything
        try:
            compile((job.project / rel).read_bytes(), rel, "exec")
        except (SyntaxError, ValueError) as ex:
            failed.append(f"syntax error in {rel}")
            L.log.append(f"{rel}: {type(ex).__name__}: {ex}\n")
    ruff = job.tools.get("ruff")
    if ruff and py:
        code, _ = job.run(ruff + ["check", "--no-cache", "--isolated", "--select", "E4,E7,E9,F", "--"] + py, L.log)
        L.tool_version += "; " + job.version(ruff)
        if code != 0:
            failed.append("ruff reported problems")
    dirs = _test_dirs(job.project)
    if failed:
        L.status, L.reason = "FAIL", "; ".join(failed)
        return L
    if not dirs:
        L.reason = "no Python test files (test*.py) in the project"
        return L
    if not job.confirm():
        L.reason = NOT_CONFIRMED
        return L
    ran = skipped = 0
    for d in dirs:
        rel = d.relative_to(job.project).as_posix()
        code, text = job.run([sys.executable, "-B", "-m", "unittest", "discover", "-v", "-s", rel], L.log)
        m = _RAN.findall(text)
        n = int(m[-1]) if m else 0
        s = _SKIP.findall(text)
        ran += n
        skipped += int(s[-1]) if s else 0
        # Python 3.12+ exits 5 when nothing was collected; that is "no tests", not a failure.
        if not (code == 0 or (code == 5 and m and n == 0)):
            failed.append(f"unittest failed in {rel} (exit {code})")
    if failed:
        L.status, L.reason = "FAIL", "; ".join(failed)
    elif ran - skipped <= 0:
        L.reason = "no Python test was actually executed"
    else:
        L.status = "PASS"
    return L


def gdscript_lint(job: Job) -> Layer:
    L = Layer("gdscript_lint", "SKIPPED")
    gd = [p for p in job.changed if p.lower().endswith(".gd")]
    if not gd:
        L.reason = "no .gd file in the package"
        return L
    failed, versions = [], []
    for name, extra in (("gdlint", []), ("gdformat", ["--check"])):
        tool = job.tools.get(name)
        if not tool:
            continue
        version = job.version(tool)
        if version == "unknown":  # the tool itself is broken: that says nothing about the code
            L.reason = f"{name} cannot run (check '{name} --version')"
            return L
        versions.append(version)
        code, _ = job.run(tool + extra + gd, L.log)
        if code != 0:
            failed.append(f"{name} exit {code}")
    L.tool_version = "; ".join(versions)
    if failed:
        L.status, L.reason = "FAIL", "; ".join(failed)
    elif not job.tools.get("gdlint"):
        L.reason = "gdlint is not installed (pip install gdtoolkit)"
    else:
        L.status = "PASS"
    return L


def godot_headless(job: Job) -> Layer:
    L = Layer("godot_headless", "SKIPPED")
    godot = job.tools.get("godot")
    if not godot:
        L.reason = "Godot not found (set GDAF_GODOT, add it to PATH, or put it in <root>/tools)"
        return L
    projects = sorted((p.parent for p in job.project.rglob("project.godot")), key=lambda p: len(p.parts))
    if not projects:
        L.reason = "no project.godot in the project"
        return L
    top = projects[0]
    tests = sorted(p for p in (top / "tests").rglob("test_*.gd") if p.is_file())
    if not tests:
        L.reason = "no Godot test script (tests/test_*.gd, extends SceneTree) in the project"
        return L
    if not job.confirm():
        L.reason = NOT_CONFIRMED
        return L
    version = job.version(godot)
    if version == "unknown":
        L.reason = "Godot cannot run (check '--version'; the console build needs the main .exe beside it)"
        return L
    L.tool_version = "Godot " + version
    failed = []

    def step(label, args):
        code, text = job.run(godot + ["--headless", "--path", str(top)] + args, L.log, cwd=top)
        # Godot can exit 0 although a script failed to parse or raised, so the output is checked too.
        if code != 0 or _GODOT_ERR.search(text):
            failed.append(f"{label} (exit {code})")

    step("import", ["--import"])
    if not failed:
        for t in tests:
            rel = t.relative_to(top).as_posix()
            step(rel, ["--script", "res://" + rel])
    if failed:
        L.status, L.reason = "FAIL", "; ".join(failed)
    else:
        L.status = "PASS"
    return L


ALL = (python_unittest, gdscript_lint, godot_headless)
NAMES = [f.__name__ for f in ALL]
