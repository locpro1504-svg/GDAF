import copy
import unittest
from pathlib import Path

import validate_contract as v

HERE = Path(__file__).resolve().parent


class T(unittest.TestCase):
    def setUp(self):
        self.c = v.load_json(HERE / "contract.json")
        self.rep = v.load_json(HERE / "p5_report.example.json")

    def test_contract_ok(self):
        self.assertEqual(v.check_contract(self.c), [])

    def test_example_report_ok(self):
        self.assertEqual(v.check_report(self.rep, self.c), [])

    def test_same_task_id_rejected(self):
        c = copy.deepcopy(self.c)
        c["tasks"]["P6"]["task_id"] = c["tasks"]["P5"]["task_id"]
        self.assertTrue(v.check_contract(c))

    def test_overlap_rejected(self):
        c = copy.deepcopy(self.c)
        c["tasks"]["P6"]["may_write"].append("02_AI_Framework/Verification/x/")
        self.assertTrue(v.check_contract(c))

    def test_may_write_vs_forbidden_rejected(self):
        c = copy.deepcopy(self.c)
        c["tasks"]["P5"]["may_write"].append("README.md")
        self.assertTrue(v.check_contract(c))

    def test_ai_may_not_approve(self):
        c = copy.deepcopy(self.c)
        c["rules"]["ai_may_approve"] = True
        self.assertTrue(v.check_contract(c))

    def test_skipped_without_reason(self):
        r = copy.deepcopy(self.rep)
        r["layers"][1]["reason_if_skipped"] = " "
        self.assertTrue(v.check_report(r, self.c))

    def test_pass_with_skipped_or_fail(self):
        r = copy.deepcopy(self.rep)
        r["overall"] = "PASS"
        self.assertTrue(v.check_report(r, self.c))
        r["layers"] = [r["layers"][0]]
        self.assertEqual(v.check_report(r, self.c), [])

    def test_bad_status_and_overall(self):
        r = copy.deepcopy(self.rep)
        r["layers"][0]["status"] = "OK"
        r["overall"] = "DONE"
        self.assertEqual(len(v.check_report(r, self.c)), 2)

    def test_diff_rules(self):
        files = ["02_AI_Framework/Verification/gdaf_p5/__main__.py", "README.md",
                 "00_Governance/P1.4_Code_Change_Control/x.md", "docs/P6_Pilot/a.md",
                 "scripts/Test-P5-Verify.ps1", "scripts/lib/GDAF.Core.ps1"]
        err = v.check_diff(files, self.c, "P5")
        text = "\n".join(err)
        self.assertIn("FORBIDDEN file changed: README.md", text)
        self.assertIn("FORBIDDEN file changed: 00_Governance/P1.4", text)
        self.assertIn("FORBIDDEN file changed: scripts/lib/GDAF.Core.ps1", text)
        self.assertIn("OUTSIDE may_write of P5: docs/P6_Pilot/a.md", text)
        self.assertEqual(len(err), 4)

    def test_backslash_paths(self):
        self.assertTrue(v.matches("docs\\P6_Pilot\\a.md", "docs/P6_Pilot/"))


if __name__ == "__main__":
    unittest.main()
