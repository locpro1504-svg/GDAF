"""P2 (PowerShell), P3 and P4 must agree on who may approve. P4 must never be more permissive than P3/P2."""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2] / "AI_Connectors" / "Claude"))
from gdaf_bridge import config as p3  # noqa: E402

from gdaf_p4.policy import DEFAULT_CONFIG, approver_ok  # noqa: E402

CORE = HERE.parents[3] / "scripts" / "lib" / "GDAF.Core.ps1"
NAMES = ["Claude", "ChatGPT", "GPT-4", "Gemini", "Copilot", "Ollama", "Qwen", "orchestrator", "AI Agent",
         "Bot", "assistant", "LLM", "GDAF-Tool", "System"]


class Parity(unittest.TestCase):
    def test_p3_and_p4_refuse_the_same_names(self):
        for n in NAMES:
            self.assertTrue(p3.FORBIDDEN_APPROVER_RE.search(n), n)
            self.assertFalse(approver_ok(n, DEFAULT_CONFIG), n)

    def test_humans_pass_both(self):
        for n in ("Nguyen Van A", "Loc Pro", "Tran Thi B"):
            self.assertFalse(p3.FORBIDDEN_APPROVER_RE.search(n), n)
            self.assertTrue(approver_ok(n, DEFAULT_CONFIG), n)

    @unittest.skipUnless(CORE.is_file(), "GDAF.Core.ps1 not in this checkout")
    def test_p2_powershell_list_is_covered_by_p3_and_p4(self):
        text = CORE.read_text(encoding="utf-8-sig")
        m = re.search(r"-match '\(\?i\)\\b\(([^)]*)\)\\b'", text)
        self.assertTrue(m, "Assert-GdafHumanName pattern not found")
        for w in m.group(1).split("|"):
            self.assertTrue(p3.FORBIDDEN_APPROVER_RE.search(w), f"P3 misses {w}")
            self.assertFalse(approver_ok(w, DEFAULT_CONFIG), f"P4 misses {w}")

    @unittest.skipUnless(CORE.is_file(), "GDAF.Core.ps1 not in this checkout")
    def test_the_three_lists_are_identical(self):
        text = CORE.read_text(encoding="utf-8-sig")
        p2 = set(re.search(r"-match '\(\?i\)\\b\(([^)]*)\)\\b'", text).group(1).split("|"))
        grab = re.compile(r"\\b\(([^)]*)\)\\b")
        p3_set = set(grab.search(p3.FORBIDDEN_APPROVER_RE.pattern).group(1).split("|"))
        p4_set = set(grab.search(DEFAULT_CONFIG["forbidden_approver_pattern"]).group(1).split("|"))
        self.assertEqual(p2, p3_set)
        self.assertEqual(p3_set, p4_set)


if __name__ == "__main__":
    unittest.main()
