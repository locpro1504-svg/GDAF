from __future__ import annotations

import argparse
import sys

from . import validate
from .pathsafe import PathViolation, normalize_rel

EXIT = {"PASS": 0, "FAILED": 1, "BLOCKED": 2}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gdaf_p4")
    ap.add_argument("--root", default=r"C:\GDAF")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("validate", help="validate a package that P3 promoted into 04_Workspace/Review")
    s.add_argument("--task", required=True)
    s.add_argument("--import-id", required=True)
    s.add_argument("--baseline", help="approved baseline folder (default: P2 task.json context.project_root)")
    s.add_argument("--scope", action="append", help="allowed path or folder (repeatable; default: task.json scope_in)")
    s = sub.add_parser("init-sandbox")
    s.add_argument("--task", required=True)
    s = sub.add_parser("check-path")
    s.add_argument("path")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "validate":
            res = validate.validate_package(a.root, a.task, a.import_id, a.baseline, a.scope)
            for f in res["findings"]:
                loc = f" {f['path']}" if f.get("path") else ""
                print(f"[{f['level']}] {f['code']}{loc}: {f['msg']}")
            print(f"[RESULT] validate: {res['status']}")
            if res.get("dest"):
                print(f"Folder: {res['dest']}")
            for line in res["next"]:
                print(f"  next: {line}")
            print("Technical result is not human approval.")
            return EXIT[res["status"]]
        if a.cmd == "init-sandbox":
            print(validate.init_sandbox(a.root, a.task))
            return 0
        if a.cmd == "check-path":
            print(normalize_rel(a.path))
            return 0
    except PathViolation as ex:
        print(f"[FAIL] {ex}")
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
