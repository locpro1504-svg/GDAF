"""Static contract checks for scripts/inventory.gd. Behaviour is tested by test_inventory.gd (Godot)."""
import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "inventory.gd"


class InventoryContract(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SOURCE.is_file(), "scripts/inventory.gd is missing")
        self.code = SOURCE.read_text(encoding="utf-8")

    def test_is_pure_logic(self):
        self.assertRegex(self.code, re.compile(r"^extends RefCounted\b", re.M))
        for banned in ("get_tree(", "get_node(", "preload(", "OS.", "FileAccess", "HTTPRequest"):
            self.assertNotIn(banned, self.code)

    def test_public_api(self):
        for name in ("add_item", "remove_item", "count_of", "used_slots", "get_slots"):
            self.assertRegex(self.code, re.compile(r"^func %s\(" % name, re.M))


if __name__ == "__main__":
    unittest.main()
