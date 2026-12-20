"""Command line: export | import | promote | reject | verify-audit."""
import argparse
import json
import os
import sys
from pathlib import Path

from . import exporter, importer
from .audit import AuditLog


def _find_root(arg: str | None) -> Path:
    if arg:
        r = Path(arg).resolve()
    elif os.environ.get("GDAF_ROOT"):
        r = Path(os.environ["GDAF_ROOT"]).resolve()
    else:
        r = Path(__file__).resolve()
        while r.parent != r and not (r / "00_Governance").is_dir():
            r = r.parent
    if not (r / "00_Governance").is_dir():
        raise SystemExit(f"GDAF root not found (no 00_Governance in {r}). Use --root.")
    return r


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gdaf_bridge", description="GDAF Claude Manual Bridge (P3 minimal)")
    ap.add_argument("--root", help="GDAF root folder (default: auto-detect or $GDAF_ROOT)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="build a prompt package to send to Claude manually")
    e.add_argument("--task", required=True)
    e.add_argument("--context", nargs="*", default=[])
    i = sub.add_parser("import", help="intake a pasted Claude result into quarantine and validate it")
    i.add_argument("--task", required=True)
    i.add_argument("--file", required=True, help="file with the pasted result, or - for stdin")
    p = sub.add_parser("promote", help="G3: move a validated import to Review (human decision)")
    p.add_argument("--task-id", required=True); p.add_argument("--import-id", required=True)
    p.add_argument("--approver", required=True); p.add_argument("--confirm", required=True)
    r = sub.add_parser("reject", help="human rejects a validated import")
    r.add_argument("--task-id", required=True); r.add_argument("--import-id", required=True)
    r.add_argument("--approver", required=True); r.add_argument("--reason", required=True)
    sub.add_parser("verify-audit", help="check the audit hash chain")
    a = ap.parse_args(argv)
    try:
        root = _find_root(a.root)
        if a.cmd == "export":
            res = exporter.export_prompt(root, Path(a.task), a.context)
            print(f"[OK] Prompt package: {res['dir']}")
            print("Next: Owner records G2, then YOU open Claude, paste prompt.md and copy the answer back.")
            return 0
        if a.cmd == "import":
            task = exporter.load_task(Path(a.task))
            raw = sys.stdin.buffer.read() if a.file == "-" else Path(a.file).read_bytes()
            res = importer.intake(root, task, raw, source="stdin" if a.file == "-" else "file")
            for w in res.warnings:
                print(f"[WARN] {w}")
            if res.status == "VALIDATED":
                print(f"[VALIDATED] import_id={res.import_id}\n  location: {res.directory}\n  confirm (first 12 of package hash): {res.package_sha256[:12]}")
                print("Next: review files/, then 'promote' with your approval (G3).")
                return 0
            for er in res.errors:
                print(f"[REJECT] {er}")
            print(f"Quarantined in: {res.directory}")
            return 1
        if a.cmd == "promote":
            dst = importer.promote(root, a.task_id, a.import_id, a.approver, a.confirm)
            print(f"[APPROVED G3] moved to {dst}")
            return 0
        if a.cmd == "reject":
            dst = importer.reject(root, a.task_id, a.import_id, a.approver, a.reason)
            print(f"[REJECTED] moved to {dst}")
            return 0
        if a.cmd == "verify-audit":
            ok, msg = AuditLog(root).verify()
            print(("[PASS] " if ok else "[FAIL] ") + msg)
            return 0 if ok else 1
    except (exporter.ExportError, ValueError) as ex:
        for pr in getattr(ex, "problems", [str(ex)]):
            print(f"[ERROR] {pr}")
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
