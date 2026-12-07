import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from proposal_reviewer import keyword_scan

KW = [{"pattern": "cycle time", "category": "Metrics", "label": "cycle time"},
      {"pattern": "connect.?a.?thon", "category": "Events", "label": "connect-a-thon"}]


class TestKeywordScan(unittest.TestCase):
    def test_phrase_split_across_a_line_break_is_found(self):
        # pandoc wraps .docx text at about 72 columns, so a required phrase
        # often straddles a line break in the extracted text.
        _, pct, missing = keyword_scan("a 10x cut in experimental cycle\ntime", KW[:1])
        self.assertEqual(missing, [])
        self.assertEqual(pct, 100.0)

    def test_phrase_split_by_indentation_and_tabs_is_found(self):
        _, _, missing = keyword_scan("cycle \n\t   time", KW[:1])
        self.assertEqual(missing, [])

    def test_absent_phrase_is_reported_missing(self):
        _, pct, missing = keyword_scan("no such phrase here", KW)
        self.assertEqual(missing, [("cycle time", "Metrics"), ("connect-a-thon", "Events")])
        self.assertEqual(pct, 0.0)

    def test_case_is_ignored(self):
        _, _, missing = keyword_scan("A Phase III Connect-A-Thon", KW[1:])
        self.assertEqual(missing, [])



class TestKeywordsSeeAppendices(unittest.TestCase):
    """The stop marker trims scored text only; an attachment after it still counts."""
    DOC = ("# 1. Narrative\nWe study cycle time.\n\n# Appendix 1\nBiosketch\n\n"
           "# Appendix 4\nData Management and Sharing Plan\n")
    CFG = {"stop_marker": "# Appendix 1",
           "criteria": [{"section": "1", "name": "N", "max": 5, "look_for": "x"}],
           "keywords": [{"pattern": "data management and sharing plan",
                         "category": "Attachments"}]}

    def test_cut_keeps_only_the_scored_text(self):
        from proposal_reviewer import cut_at_stop_marker
        cut = cut_at_stop_marker(self.DOC, "# Appendix 1")
        self.assertNotIn("Data Management", cut)
        self.assertEqual(cut_at_stop_marker(self.DOC, None), self.DOC)

    def test_dry_run_scans_the_whole_document(self):
        import tempfile
        from draft_config import run_dry_run
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.md"
            p.write_text(self.DOC)
            report, scored = run_dry_run(self.CFG, p)
        self.assertIn("Keyword coverage: 100%", report)
        self.assertNotIn("Data Management", scored)


class TestDryRunUnreadSections(unittest.TestCase):
    def test_sections_no_criterion_reads_are_listed(self):
        import tempfile
        from draft_config import run_dry_run
        doc = "# 1 Aims\nText.\n\n# 2 Plan\nMore.\n\n# 3 Team\nPeople.\n"
        cfg = {"criteria": [{"section": "1", "name": "A", "max": 5, "look_for": "x"},
                            {"section": "3", "name": "T", "max": 5, "look_for": "x"}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.md"
            p.write_text(doc)
            report, _ = run_dry_run(cfg, p)
        self.assertIn("Sections no criterion reads: ['2']", report)


if __name__ == "__main__":
    unittest.main()
