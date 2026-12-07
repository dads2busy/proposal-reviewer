import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml

import config_loader as cl

REPO = Path(__file__).resolve().parent.parent

BASE = """\
name: Base
total_points: 10
rfa_context: BASE
keywords:
  - {pattern: "x", category: c}
heading_patterns:
  - {pattern: '^A', id: "1"}
required_elements: ["letters"]
criteria:
  - {id: a, section: "1", name: A, max: 3, look_for: la}
  - {id: b, section: "2", name: B, max: 3, look_for: lb}
  - {id: c, section: "3", name: C, max: 4, look_for: lc}
"""


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.configs = self.root / "configs"
        (self.configs / "agencies").mkdir(parents=True)
        p = mock.patch.object(cl, "CONFIGS_DIR", self.configs)
        p.start()
        self.addCleanup(p.stop)
        self.write(self.configs / "agencies" / "base.yaml", BASE)

    def write(self, path, text):
        Path(path).write_text(text)
        return path

    def child(self, text, where=None):
        where = where or self.root
        return self.write(Path(where) / "child.yaml",
                          "extends: agencies/base.yaml\n" + text)

    def test_no_extends_is_plain_load(self):
        p = self.write(self.root / "plain.yaml", BASE)
        self.assertEqual(cl.load_config(p), yaml.safe_load(BASE))

    def test_child_scalar_wins(self):
        cfg = cl.load_config(self.child("name: Child\n"))
        self.assertEqual(cfg["name"], "Child")
        self.assertEqual(cfg["total_points"], 10)
        self.assertEqual(cfg["extends"], "agencies/base.yaml")

    def test_rfa_context_concatenates(self):
        cfg = cl.load_config(self.child("rfa_context: CHILD\n"))
        self.assertEqual(cfg["rfa_context"], "BASE\n\nCHILD")

    def test_criteria_drop_override_append(self):
        cfg = cl.load_config(self.child(
            "criteria_drop:\n  - {id: b, drop_reason: not scored}\n"
            "criteria_override:\n  c: {max: 9}\n"
            "criteria:\n  - {id: d, section: '4', name: D, max: 1, look_for: ld}\n"))
        self.assertEqual([c["name"] for c in cfg["criteria"]], ["A", "C", "D"])
        c = cfg["criteria"][1]
        self.assertEqual(c["max"], 9)
        self.assertEqual(c["look_for"], "lc")
        for k in ("criteria_drop", "criteria_override", "heading_patterns_replace"):
            self.assertNotIn(k, cfg)

    def test_override_sections_replaces_base_star(self):
        base = {"name": "B", "criteria": [
            {"id": "b.x", "section": "*", "group": "G", "name": "X", "max": 5,
             "look_for": "l"}]}
        merged = cl.merge_configs(base, {
            "name": "C", "criteria_override": {"b.x": {"sections": ["2", "3"]}}})
        c = next(c for c in merged["criteria"] if c["id"] == "b.x")
        self.assertNotIn("section", c)
        self.assertEqual(c["sections"], ["2", "3"])

    def test_override_section_replaces_base_sections(self):
        base = {"name": "B", "criteria": [
            {"id": "b.x", "sections": ["2", "3"], "group": "G", "name": "X",
             "max": 5, "look_for": "l"}]}
        merged = cl.merge_configs(base, {
            "name": "C", "criteria_override": {"b.x": {"section": "4"}}})
        c = next(c for c in merged["criteria"] if c["id"] == "b.x")
        self.assertNotIn("sections", c)
        self.assertEqual(c["section"], "4")

    def test_load_config_rejects_bad_sections(self):
        p = self.write(self.root / "bad.yaml",
                       "name: Bad\ncriteria:\n"
                       "  - {id: z, name: Zed, sections: ['1', '1'], group: G, "
                       "max: 3, look_for: l}\n")
        with self.assertRaises(cl.ConfigError) as cm:
            cl.load_config(p)
        self.assertIn("Zed", str(cm.exception))

    def test_unverified_reports_override_and_drop(self):
        from trace_check import mark_unverified
        text = ("extends: agencies/base.yaml\n"
                "criteria_drop:\n  - {id: b, source: s}\n"
                "criteria_override:\n  c:\n    max: 9\n")
        text = mark_unverified(text, [], overrides=["c"], drops=["b"])
        cfg = cl.load_config(self.child(text.split("\n", 1)[1]))
        self.assertEqual(cl.unverified_criteria(cfg), ["C", "dropped: b"])

    def test_unverified_reports_context_statements(self):
        from trace_check import mark_unverified
        text = ("extends: agencies/base.yaml\nrfa_context: X.\n")
        text = mark_unverified(text, [], contexts=["statement 2"])
        cfg = cl.load_config(self.child(text.split("\n", 1)[1]))
        self.assertEqual(cl.unverified_criteria(cfg), ["rfa_context: statement 2"])

    def test_unknown_override_id_lists_valid_ids(self):
        with self.assertRaises(cl.ConfigError) as cm:
            cl.load_config(self.child("criteria_override:\n  zz: {max: 1}\n"))
        self.assertIn("a, b, c", str(cm.exception))

    def test_unknown_drop_id_is_error(self):
        with self.assertRaises(cl.ConfigError) as cm:
            cl.load_config(self.child("criteria_drop:\n  - {id: zz, source: s}\n"))
        self.assertIn("a, b, c", str(cm.exception))

    def test_lists_append_and_heading_replace(self):
        cfg = cl.load_config(self.child(
            "keywords:\n  - {pattern: y, category: c}\n"
            "heading_patterns:\n  - {pattern: '^B', id: '2'}\n"
            "required_elements: [budget]\n"))
        self.assertEqual([k["pattern"] for k in cfg["keywords"]], ["x", "y"])
        self.assertEqual(len(cfg["heading_patterns"]), 2)
        self.assertEqual(cfg["required_elements"], ["letters", "budget"])
        cfg = cl.load_config(self.child(
            "heading_patterns_replace: true\n"
            "heading_patterns:\n  - {pattern: '^B', id: '2'}\n"))
        self.assertEqual(cfg["heading_patterns"], [{"pattern": "^B", "id": "2"}])
        self.assertNotIn("heading_patterns_replace", cfg)

    def test_base_may_not_extend(self):
        self.write(self.configs / "agencies" / "base.yaml",
                   "extends: other.yaml\n" + BASE)
        with self.assertRaises(cl.ConfigError):
            cl.load_config(self.child(""))

    def test_missing_base_is_error(self):
        p = self.write(self.root / "c.yaml", "extends: agencies/nope.yaml\n")
        with self.assertRaises(cl.ConfigError):
            cl.load_config(p)

    def test_base_criterion_without_id_is_error(self):
        self.write(self.configs / "agencies" / "base.yaml",
                   "criteria:\n  - {section: '1', name: A, max: 1}\n")
        with self.assertRaises(cl.ConfigError):
            cl.load_config(self.child(""))

    def test_duplicate_base_ids_is_error(self):
        self.write(self.configs / "agencies" / "base.yaml",
                   "criteria:\n  - {id: a, name: A}\n  - {id: a, name: B}\n")
        with self.assertRaises(cl.ConfigError):
            cl.load_config(self.child(""))

    def test_extends_resolves_against_configs_dir_not_cwd(self):
        other = self.root / "elsewhere"
        other.mkdir()
        p = self.child("name: Child\n", where=other)
        old = os.getcwd()
        os.chdir(self.root / "configs")
        self.addCleanup(os.chdir, old)
        self.assertEqual(cl.load_config(p)["name"], "Child")

    def test_example_configs_load_unchanged(self):
        for f in sorted((REPO / "configs").glob("*.yaml")):
            with self.subTest(config=f.name):
                self.assertEqual(cl.load_raw(f), yaml.safe_load(f.read_text()))
                with mock.patch.object(cl, "CONFIGS_DIR", REPO / "configs"):
                    self.assertEqual(cl.load_config(f), yaml.safe_load(f.read_text()))


class TestMalformedEntries(LoaderTest):
    def test_bare_string_drop_names_expected_shape(self):
        with self.assertRaises(cl.ConfigError) as cm:
            cl.load_config(self.child("criteria_drop:\n  - b\n"))
        msg = str(cm.exception)
        self.assertIn("{id: ..., source: ...}", msg)
        self.assertIn("drop_reason", msg)
        self.assertNotIn("None", msg)

    def test_non_mapping_override_names_the_id(self):
        for val in ("5", "[1, 2]", "text"):
            with self.subTest(val=val), self.assertRaises(cl.ConfigError) as cm:
                cl.load_config(self.child(f"criteria_override:\n  b: {val}\n"))
            self.assertIn("'b'", str(cm.exception))

    def test_empty_override_is_allowed(self):
        cl.load_config(self.child("criteria_override:\n  b:\n"))



class TestRequiredElementsDedup(unittest.TestCase):
    def test_child_repeating_a_base_element_is_kept_once(self):
        base = {"name": "B", "required_elements": ["Data Management and Sharing Plan"]}
        child = {"name": "C", "required_elements": [
            "data management and sharing plan", "Letters of Collaboration"]}
        merged = cl.merge_configs(base, child)
        self.assertEqual(merged["required_elements"],
                         ["Data Management and Sharing Plan",
                          "Letters of Collaboration"])


if __name__ == "__main__":
    unittest.main()
