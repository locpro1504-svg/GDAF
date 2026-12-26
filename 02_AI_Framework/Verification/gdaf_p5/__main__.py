from __future__ import annotations

import argparse
import sys

from .verify import EXIT, verify


def ask_human(task_id, sha):
    """Typed confirmation, refused when input is redirected (same idea as the P2 human steps)."""
    if not (sys.stdin and sys.stdin.isatty() and sys.stdout.isatty()):
        return False
    print("P5 is about to EXECUTE project code, including AI-generated code, with your user rights.")
    print("This is not a security sandbox. Read p4_diff\\ first.")
    print(f"Package SHA-256: {sha}")
    try:
        return input(f"Type the Task ID ({task_id}) to run it, anything else to skip: ").strip() == task_id
    except (EOFError, KeyboardInterrupt):
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gdaf_p5")
    ap.add_argument("--root", default=r"C:\GDAF")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("verify", help="run verification layers on a P4-validated package (state APPROVED_FOR_TEST, after G4 and G5)")
    s.add_argument("--task", required=True)
    s.add_argument("--import-id", required=True)
    s.add_argument("--timeout", type=int, default=300, help="seconds per child process")
    a = ap.parse_args(argv)
    res = verify(a.root, a.task, a.import_id, confirm=ask_human, timeout=a.timeout)
    for f in res["findings"]:
        print(f"[{f['level']}] {f['code']}: {f['msg']}")
    for x in res["layers"]:
        label = {"PASS": "PASS", "FAIL": "FAIL", "SKIPPED": "SKIP"}[x["status"]]
        print(f"[{label}] {x['name']}" + (f": {x['reason']}" if x["reason"] else ""))
    print(f"[RESULT] verify: {res['overall']}")
    print("Technical result is not human approval.")
    return EXIT[res["overall"]]


if __name__ == "__main__":
    sys.exit(main())
