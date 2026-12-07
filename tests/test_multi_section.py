import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config_loader
import proposal_reviewer as pr


class TestCriterionSections(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(pr.criterion_sections({"section": "1.2"}), [("1.2", 1.0)])
        self.assertEqual(pr.criterion_sections({"section": "*"}), [("*", 1.0)])
        self.assertEqual(pr.criterion_sections({"sections": ["4.1", "4.2"]}),
                         [("4.1", 1.0), ("4.2", 1.0)])
        self.assertEqual(pr.criterion_sections({"sections": {"4.1": 2, "5": 1}}),
                         [("4.1", 2.0), ("5", 1.0)])

    def test_resolve_group_uses_first_section(self):
        c = {"sections": ["4.1", "5"]}
        self.assertEqual(pr.resolve_group(c, {"4": "Approach"}), "Approach")


class TestSectionErrors(unittest.TestCase):
    def test_rules(self):
        E = config_loader.section_errors
        self.assertTrue(E({"section": "1", "sections": ["2"]}, "C"))
        self.assertTrue(E({"sections": ["*", "2"], "group": "G"}, "C"))
        self.assertTrue(E({"sections": ["1", "2"]}, "C"))            # no group
        self.assertTrue(E({"sections": ["1", "1"], "group": "G"}, "C"))
        for w in (0, -1, "x", True):
            self.assertTrue(E({"sections": {"1": w, "2": 1}, "group": "G"}, "C"))
        self.assertEqual(E({"sections": ["1"]}, "C"), [])
        self.assertEqual(E({"sections": ["1", "2"], "group": "G"}, "C"), [])
        self.assertIn("C", E({"sections": ["1", "1"], "group": "G"}, "C")[0])


if __name__ == "__main__":
    unittest.main()
