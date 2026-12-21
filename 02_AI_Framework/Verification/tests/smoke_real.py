"""Run P5 with the REAL gdlint/gdformat/Godot on small trusted sample projects (temporary folder).

Usage: python tests/smoke_real.py [--root <GDAF root, used to find tools/>]
The sample code below is fixed and part of this file, so execution is confirmed automatically."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_p5 as T  # noqa: E402
from gdaf_p5 import runner, verify as V  # noqa: E402

INV = ("class_name Inventory\nextends RefCounted\n\nvar items := {}\n\n\n"
       "func add(id: String, n: int) -> void:\n\titems[id] = items.get(id, 0) + n\n")
TEST = ("extends SceneTree\n\n\nfunc _init() -> void:\n\tvar inv := Inventory.new()\n\tinv.add(\"a\", 2)\n"
        "\tif inv.items[\"a\"] != 2:\n\t\tquit(1)\n\t\treturn\n\tquit(0)\n")
CASES = [("correct code", INV, "PASS"), ("wrong logic", INV.replace("+ n", "+ n + 1"), "FAILED"),
         ("parse error", INV + "func (:\n", "FAILED")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[3]))
    tools = runner.find_tools(Path(ap.parse_args().root))
    for name in ("gdlint", "gdformat", "godot"):
        print(f"[INFO] {name}: {tools[name][0] if tools[name] else 'NOT FOUND'}")
    bad = 0
    for label, code, expected in CASES:
        t = T.Base()
        t.setUp()
        try:
            (t.base / "project.godot").write_text('config_version=5\n\n[application]\nconfig/name="smoke"\n')
            t.make({"src/inventory.gd": code, "tests/test_inventory.gd": TEST, "tests/test_ok.py": T.OK_TEST})
            rep = V.verify(t.root, T.TASK, T.IMP, confirm=T.yes, tools=tools, timeout=120)
            ok = rep["overall"] == expected
            bad += not ok
            print(f"[{'PASS' if ok else 'FAIL'}] {label}: expected {expected}, got {rep['overall']}")
            for x in rep["layers"]:
                print(f"       {x['name']}: {x['status']} {x['reason']} {x['tool_version']}")
                if not ok and x["log_ref"]:
                    print((t.root / x["log_ref"]).read_text(encoding="utf-8")[-1500:])
        finally:
            t.doCleanups()
    print(f"[RESULT] smoke: {'PASS' if not bad else 'FAIL'} ({len(CASES)} cases, {bad} unexpected)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
