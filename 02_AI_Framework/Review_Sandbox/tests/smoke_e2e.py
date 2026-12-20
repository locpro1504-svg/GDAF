"""End-to-end smoke test through the real CLI (subprocess) in a temp folder. Exit 0 = all checks passed."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
from fixtures import IMP, TASK, Env, tree_hash  # noqa: E402

MOD = HERE.parents[1]
fails = 0
total = 0


def check(name, ok):
    global fails, total
    total += 1
    print(("[PASS] " if ok else "[FAIL] ") + name)
    if not ok:
        fails += 1


def run(env, *extra):
    cmd = [sys.executable, "-m", "gdaf_p4", "--root", str(env.root), "validate", "--task", TASK, "--import-id", IMP] + list(extra)
    p = subprocess.run(cmd, cwd=str(MOD), capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in (p.stdout + p.stderr).splitlines():
        print("    " + line)
    return p.returncode, p.stdout


def fresh():
    e = Env()
    return e


print("GDAF P4 smoke test (temp folder only)")
print("--- Case 1: package in P3 format, correct (expect PASS, exit 0)")
e = fresh()
pd = e.make()
before = tree_hash(e.base)
code, out = run(e, "--baseline", str(e.base), "--scope", "scripts")
check("exit code 0", code == 0)
check("report and diff written", (pd / "p4_report.md").is_file() and (pd / "p4_diff/scripts__inventory.gd.diff").is_file())
check("Set-GDAFTaskState hint printed", "Set-GDAFTaskState.ps1" in out and "VALIDATED" in out)
check("baseline untouched", before == tree_hash(e.base))
e.cleanup()

print("--- Case 2: no baseline (expect BLOCKED, exit 2, nothing moved)")
e = fresh()
pd = e.make()
code, _ = run(e, "--scope", "scripts")
check("exit code 2", code == 2)
check("package still in Review", pd.is_dir())
e.cleanup()

print("--- Case 3: file changed after G3 (expect FAILED, exit 1, moved to Rejected)")
e = fresh()
pd = e.make()
(pd / "files/scripts/item.gd").write_text("tampered\n")
code, _ = run(e, "--baseline", str(e.base), "--scope", "scripts")
check("exit code 1", code == 1)
check("package left Review", not pd.exists())
check("package is in Rejected", (e.root / "04_Workspace/Rejected" / TASK / IMP / "p4_report.json").is_file())
e.cleanup()

print("--- Case 4: secret-like value (expect FAILED, value not printed)")
e = fresh()
e.make(files={"scripts/cfg.gd": 'var api_key = "abcd1234efgh5678ijkl"\n'})
code, out = run(e, "--baseline", str(e.base), "--scope", "scripts")
check("exit code 1", code == 1)
check("secret value not printed", "abcd1234efgh5678" not in out)
e.cleanup()

print("--- Case 5: P2 state is not IMPORTED (expect BLOCKED)")
e = fresh()
e.make()
e.p2_task(state="HANDED_OFF")
code, _ = run(e)
check("exit code 2", code == 2)
e.cleanup()

print()
if fails:
    print(f"[RESULT] P4 smoke test: FAIL ({total} checks, {fails} failed)")
    sys.exit(1)
print(f"[RESULT] P4 smoke test: PASS ({total} checks, 0 failed)")
print("Technical PASS is not human approval.")
