from __future__ import annotations

import argparse
import sys

from . import pipeline
from .pathsafe import PathViolation, normalize_rel
from .states import TransitionError, check_transition

EXIT = {"PASS": 0, "FAILED": 1, "BLOCKED": 2}


def _show(res):
    for f in res["findings"]:
        loc = f" {f['path']}" if f.get("path") else ""
        print(f"[{f['level']}] {f['code']}{loc}: {f['msg']}")
    print(f"[RESULT] {res['stage']}: {res['status']}")
    if res.get("dest"):
        print(f"Folder: {res['dest']}")
    if res.get("proposed_state"):
        print(f"Proposed task state (P2/human to apply): {res['proposed_state']}")
    print("Technical result is not human approval.")
    return EXIT[res["status"]]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gdaf_p4")
    ap.add_argument("--root", default=r"C:\GDAF")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("import")
    s.add_argument("--task", required=True)
    s.add_argument("--baseline")
    s.add_argument("--approval")
    s = sub.add_parser("validate")
    s.add_argument("--task", required=True)
    s.add_argument("--baseline")
    s = sub.add_parser("init-sandbox")
    s.add_argument("--task", required=True)
    s = sub.add_parser("check-transition")
    s.add_argument("--from", dest="frm", required=True)
    s.add_argument("--to", required=True)
    s.add_argument("--actor", required=True)
    s.add_argument("--prev")
    s = sub.add_parser("check-path")
    s.add_argument("path")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "import":
            return _show(pipeline.import_package(a.root, a.task, a.baseline, a.approval))
        if a.cmd == "validate":
            return _show(pipeline.validate_package(a.root, a.task, a.baseline))
        if a.cmd == "init-sandbox":
            print(pipeline.init_sandbox(a.root, a.task))
            return 0
        if a.cmd == "check-transition":
            check_transition(a.frm, a.to, a.actor, a.prev)
            print("[PASS] transition allowed")
            return 0
        if a.cmd == "check-path":
            print(normalize_rel(a.path))
            return 0
    except (PathViolation, TransitionError) as ex:
        print(f"[FAIL] {ex}")
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
