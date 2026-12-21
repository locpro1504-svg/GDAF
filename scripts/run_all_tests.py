#!/usr/bin/env python3
"""Run every automated check of the GDAF toolset with one command (Windows, Linux, macOS; no PowerShell needed).

    python scripts/run_all_tests.py             all unit suites + contract check
    python scripts/run_all_tests.py --lint      also ruff with the same rules P5 applies (E4,E7,E9,F)
    python scripts/run_all_tests.py --coverage  also statement coverage per package (pip install coverage)

Exit code 0 only when everything that ran passed. Each suite runs in its own process, as in real use.
The P6 game template test (docs/P6_Pilot/game_template) is NOT run here: it is the acceptance spec for
scripts/inventory.gd, which lives in the game project, not in this repository.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "02_AI_Framework"
SUITES = [  # (label, cwd, unittest start dir, package to measure for --coverage)
    ("P3 bridge", FW / "AI_Connectors" / "Claude", "tests", "gdaf_bridge"),
    ("P4 review/sandbox", FW / "Review_Sandbox", "tests", "gdaf_p4"),
    ("P5 verification", FW / "Verification", "tests", "gdaf_p5"),
    ("P5/P6 contract", ROOT / "00_Governance" / "P5_P6_Contract", ".", None),
]
RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)


def run(cmd, cwd, env_extra=None):
    import os
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", **(env_extra or {}))
    t = time.time()
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr, time.time() - t


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lint", action="store_true", help="run ruff (E4,E7,E9,F), the rules P5 uses")
    ap.add_argument("--coverage", action="store_true", help="report statement coverage per package")
    ap.add_argument("-v", "--verbose", action="store_true", help="print the output of failing steps in full")
    a = ap.parse_args(argv)
    results, total = [], 0

    for label, cwd, start, pkg in SUITES:
        cmd = [sys.executable, "-B", "-m", "unittest", "discover", "-s", start, "-p", "test*.py"]
        if a.coverage and pkg:
            cmd = [sys.executable, "-m", "coverage", "run", "--data-file", str(ROOT / f".cov_{pkg}"),
                   f"--source={pkg}", "-m", "unittest", "discover", "-s", start, "-p", "test*.py"]
        code, out, secs = run(cmd, cwd)
        m = RAN.findall(out)
        n = int(m[-1]) if m else 0
        total += n
        ok = code == 0 and n > 0
        results.append((label, ok, f"{n} tests, {secs:.1f}s"))
        if not ok:
            print(f"\n----- {label} output -----\n{out if a.verbose else out[-3000:]}")

    code, out, _ = run([sys.executable, "validate_contract.py", "check-contract"], ROOT / "00_Governance" / "P5_P6_Contract")
    results.append(("contract.json schema", code == 0, out.strip().splitlines()[-1] if out.strip() else ""))

    if a.lint:
        code, out, _ = run([sys.executable, "-m", "ruff", "check", "--isolated", "--no-cache", "--select", "E4,E7,E9,F",
                            "--exclude", ".git", "."], ROOT)
        if code == 0:
            results.append(("lint (ruff E4,E7,E9,F)", True, "clean"))
        else:
            results.append(("lint (ruff E4,E7,E9,F)", False, "problems" if "No module named" not in out else "ruff not installed (pip install ruff)"))
            print("\n----- lint output -----\n" + out[-3000:])

    if a.coverage:
        print("\nCoverage (statements):")
        for label, cwd, _s, pkg in SUITES:
            if pkg:
                _c, out, _t = run([sys.executable, "-m", "coverage", "report", "--data-file", str(ROOT / f".cov_{pkg}")], cwd)
                print(f"  {label}: " + (out.strip().splitlines() or ["n/a"])[-1])
                (ROOT / f".cov_{pkg}").unlink(missing_ok=True)

    print("\n=== GDAF test summary ===")
    for label, ok, note in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {label}: {note}")
    good = all(ok for _l, ok, _n in results)
    print(f"[RESULT] {'ALL PASSED' if good else 'FAILED'} ({total} unit tests)")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
