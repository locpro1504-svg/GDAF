"""GDAF P5/P6 contract validator (Python stdlib only).

Usage (run from the repository root):
  python validate_contract.py check-contract
  python validate_contract.py check-report <p5_report.json>
  python validate_contract.py check-diff --task P5 [--base main]

Exit codes: 0 OK, 1 violations found, 2 cannot run (missing file, bad JSON, git error).
Technical PASS is not human approval.
"""
import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT = HERE / "contract.json"
TASK_ID = re.compile(r"^GDAF-\d{8}-\d{4}$")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def matches(path, pattern):
    path = path.replace("\\", "/")
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if "*" in pattern:
        return fnmatch.fnmatchcase(path, pattern)
    return path == pattern


def _prefix(pattern):
    return pattern.split("*")[0]


def _overlap(a, b):
    pa, pb = _prefix(a), _prefix(b)
    return pa.startswith(pb) or pb.startswith(pa)


def check_contract(c):
    err = []
    for k in ("schema_version", "contract_id", "base", "tasks", "forbidden_for_all",
              "p5_interface", "report_schema", "rules", "merge_order"):
        if k not in c:
            err.append("missing key: " + k)
    if err:
        return err
    if c["schema_version"] != 1:
        err.append("schema_version must be 1")
    tasks = c["tasks"]
    for name in ("P5", "P6"):
        t = tasks.get(name)
        if not isinstance(t, dict):
            err.append("tasks.%s missing" % name)
            continue
        if not TASK_ID.match(str(t.get("task_id", ""))):
            err.append("tasks.%s.task_id has bad format" % name)
        if not t.get("branch"):
            err.append("tasks.%s.branch missing" % name)
        mw = t.get("may_write")
        if not isinstance(mw, list) or not mw:
            err.append("tasks.%s.may_write must be a non-empty list" % name)
    if err:
        return err
    if tasks["P5"]["task_id"] == tasks["P6"]["task_id"]:
        err.append("P5 and P6 must have different task_id")
    if tasks["P5"]["branch"] == tasks["P6"]["branch"]:
        err.append("P5 and P6 must have different branch")
    for a in tasks["P5"]["may_write"]:
        for b in tasks["P6"]["may_write"]:
            if _overlap(a, b):
                err.append("may_write overlap between P5 and P6: %s <-> %s" % (a, b))
    for name in ("P5", "P6"):
        for a in tasks[name]["may_write"]:
            for f in c["forbidden_for_all"]:
                if _overlap(a, f):
                    err.append("%s may_write '%s' overlaps forbidden '%s'" % (name, a, f))
    if c["merge_order"] != ["P5", "P6"]:
        err.append("merge_order must be [P5, P6]")
    r = c["rules"]
    if r.get("ai_may_approve") is not False or r.get("ai_may_push_or_merge") is not False:
        err.append("rules.ai_may_approve and ai_may_push_or_merge must be false")
    codes = c["p5_interface"].get("exit_codes", {})
    if codes != {"0": "PASS", "1": "FAILED", "2": "BLOCKED"}:
        err.append("p5_interface.exit_codes must be 0 PASS / 1 FAILED / 2 BLOCKED")
    return err


def check_report(rep, c):
    err = []
    rs = c["report_schema"]
    iface = c["p5_interface"]
    for k in rs["required"]:
        if k not in rep:
            err.append("report missing key: " + k)
    if err:
        return err
    if rep["schema_version"] != 1:
        err.append("report schema_version must be 1")
    if not TASK_ID.match(str(rep["task_id"])):
        err.append("report task_id has bad format")
    if rep["overall"] not in rs["overall_values"]:
        err.append("overall must be one of %s" % rs["overall_values"])
    layers = rep["layers"]
    if not isinstance(layers, list) or not layers:
        err.append("layers must be a non-empty list")
        return err
    statuses = []
    for i, ly in enumerate(layers):
        if not isinstance(ly, dict):
            err.append("layers[%d] must be an object" % i)
            continue
        for k in rs["layer_required"]:
            if k not in ly:
                err.append("layers[%d] missing key: %s" % (i, k))
        st = ly.get("status")
        if st not in iface["layer_status"]:
            err.append("layers[%d].status invalid: %r" % (i, st))
        statuses.append(st)
        if st == "SKIPPED" and iface["skipped_requires_reason"] and not str(ly.get("reason_if_skipped", "")).strip():
            err.append("layers[%d] is SKIPPED without reason_if_skipped" % i)
    if rep["overall"] == "PASS":
        if "FAIL" in statuses:
            err.append("overall PASS but a layer is FAIL")
        if iface["overall_pass_requires_no_skipped"] and "SKIPPED" in statuses:
            err.append("overall PASS but a layer is SKIPPED")
    return err


def changed_files(root, base):
    out = subprocess.run(["git", "diff", "--name-only", base + "...HEAD"], cwd=str(root),
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "git diff failed")
    return [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]


def check_diff(files, c, task):
    err = []
    allowed = c["tasks"][task]["may_write"]
    for f in files:
        for pat in c["forbidden_for_all"]:
            if matches(f, pat):
                err.append("FORBIDDEN file changed: %s (rule %s)" % (f, pat))
                break
        else:
            if not any(matches(f, p) for p in allowed):
                err.append("OUTSIDE may_write of %s: %s" % (task, f))
    return err


def _report(title, errors):
    if errors:
        print("[FAIL] %s" % title)
        for e in errors:
            print("  - " + e)
        return 1
    print("[OK] %s" % title)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check-contract")
    p = sub.add_parser("check-report")
    p.add_argument("file")
    p = sub.add_parser("check-diff")
    p.add_argument("--task", required=True, choices=["P5", "P6"])
    p.add_argument("--base", default="main")
    p.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    try:
        c = load_json(CONTRACT)
        if a.cmd == "check-contract":
            return _report("contract.json", check_contract(c))
        pre = check_contract(c)
        if pre:
            return _report("contract.json", pre)
        if a.cmd == "check-report":
            return _report("report " + a.file, check_report(load_json(a.file), c))
        files = changed_files(a.root, a.base)
        print("Changed files vs %s: %d" % (a.base, len(files)))
        return _report("diff of %s" % a.task, check_diff(files, c, a.task))
    except (OSError, ValueError, RuntimeError) as e:
        print("[ERROR] %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
