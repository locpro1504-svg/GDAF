"""Contract test against the real P3 bridge (gdaf_bridge). Skipped when P3 is not in this checkout."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
P3_DIR = HERE.parents[2] / "AI_Connectors" / "Claude"
sys.path.insert(0, str(HERE.parents[1]))
try:
    sys.path.insert(0, str(P3_DIR))
    from gdaf_bridge import importer as p3  # noqa: E402
    HAVE_P3 = True
except Exception:  # P3 not merged into this checkout
    HAVE_P3 = False

from gdaf_p4 import validate  # noqa: E402

TASK = "GDAF-20261220-0003"
RAW = ("GDAF-RESULT v1\ntask_id: " + TASK + "\nprovider: claude-free-manual\nsummary: test\n\n"
       "-----FILE: scripts/inventory.gd-----\nextends Node\nvar count = 2\n-----END FILE-----\n"
       "-----FILE: scripts/item.gd-----\nextends Node\n-----END FILE-----\n")


@unittest.skipUnless(HAVE_P3, "P3 (gdaf_bridge) not present in this checkout")
class TestWithRealP3(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "GDAF"
        for d in ["04_Workspace/Incoming", "04_Workspace/Review", "04_Workspace/Rejected", "07_Logs"]:
            (self.root / d).mkdir(parents=True)
        self.base = self.tmp / "project"
        (self.base / "scripts").mkdir(parents=True)
        (self.base / "scripts/inventory.gd").write_text("extends Node\nvar count = 1\n")
        self.task = {"task_id": TASK, "allowed_paths": ["scripts/"]}

    def promoted(self, raw=RAW):
        res = p3.intake(self.root, self.task, raw.encode("utf-8"))
        self.assertEqual(res.status, "VALIDATED", res.errors)
        dst = p3.promote(self.root, TASK, res.import_id, "Nguyen Van A", res.package_sha256[:12])
        return res.import_id, dst

    def test_p3_output_passes_p4(self):
        imp, dst = self.promoted()
        r = validate.validate_package(self.root, TASK, imp, baseline=self.base, scope=["scripts/"])
        self.assertEqual(r["status"], "PASS", r["findings"])
        self.assertTrue((dst / "p4_report.md").is_file())
        self.assertIn("-var count = 1", (dst / "p4_diff/scripts__inventory.gd.diff").read_text())

    def test_p4_catches_tampering_after_promote(self):
        imp, dst = self.promoted()
        (dst / "files/scripts/item.gd").write_text("extends Node\nvar evil = true\n")
        r = validate.validate_package(self.root, TASK, imp, baseline=self.base, scope=["scripts/"])
        self.assertEqual(r["status"], "FAILED")
        self.assertIn("HASH_MISMATCH", {f["code"] for f in r["findings"]})
        self.assertFalse(dst.exists())
        self.assertTrue((self.root / "04_Workspace/Rejected" / TASK / imp).is_dir())

    def test_p4_scope_stricter_than_p3_allowed_paths(self):
        imp, dst = self.promoted()
        r = validate.validate_package(self.root, TASK, imp, baseline=self.base, scope=["scripts/inventory.gd"])
        self.assertEqual(r["status"], "FAILED")
        self.assertIn("OUT_OF_SCOPE", {f["code"] for f in r["findings"]})


if __name__ == "__main__":
    unittest.main()
