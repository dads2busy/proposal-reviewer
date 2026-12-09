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



class TestPatternCase(unittest.TestCase):
    def test_pattern_with_capitals_matches(self):
        # A drafted config wrote "New Science Engine"; the text is lowercased
        # before the scan, so a case-sensitive search could never find it.
        kw = [{"pattern": "New Science Engine", "category": "c", "label": "TA2"}]
        _, _, missing = keyword_scan("The New Science Engine proposes", kw)
        self.assertEqual(missing, [])

    def test_missing_row_shows_the_pattern_beside_its_label(self):
        kw = [{"pattern": "task description document", "category": "a",
               "label": "TDD"}]
        table, _, missing = keyword_scan("nothing here", kw)
        self.assertEqual(missing, [("TDD (task description document)", "a")])
        self.assertIn("TDD (task description document)", table)


class TestPhraseFromPattern(unittest.TestCase):
    """A keyword without a label is shown by a phrase made from its pattern."""

    def missing(self, pattern):
        _, _, missing = keyword_scan("nothing here", [{"pattern": pattern, "category": "c"}])
        return missing[0][0]

    def test_alternatives_read_as_or(self):
        # A DOE draft showed "DOE/NNSA National LaboratoryScientific Use" for
        # "DOE/NNSA National Laboratory|Scientific User Facility".
        self.assertEqual(self.missing("Letter of Commitment|letters of support"),
                         "Letter of Commitment or letters of support")

    def test_long_phrase_is_cut_at_a_word(self):
        phrase = self.missing("DOE/NNSA National Laboratory|Scientific User Facility"
                              "|Institute of Higher Education")
        self.assertTrue(phrase.endswith("…"))
        self.assertLessEqual(len(phrase), 61)
        self.assertTrue(phrase.startswith("DOE/NNSA National Laboratory or Scientific"))
        self.assertNotIn("Facilit…", phrase)

    def test_other_regex_characters_are_dropped(self):
        self.assertEqual(self.missing("connect.?a.?thon"), "connectathon")
        self.assertEqual(self.missing("(cycle|lead) time"), "cycle or lead time")

    def test_short_phrase_is_unchanged(self):
        self.assertEqual(self.missing("Buy America"), "Buy America")

    def test_label_matching_the_phrase_is_kept_alone(self):
        _, _, missing = keyword_scan("x", [{"pattern": "SPDX|software bill", "category": "c",
                                            "label": "SPDX"}])
        self.assertEqual(missing[0][0], "SPDX")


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



class TestStopMarkerAndParents(unittest.TestCase):
    DOC = ("[9. References Cited](#refs)\n\n# 1. Aims\nAims text.\n\n"
           "# 7. Team\n## 7.1 People\nWho.\n## 7.2 Plan\nHow.\n\n"
           "# 9. References Cited\nSmith 2020.\n")

    def test_marker_cuts_at_the_heading_not_the_contents_link(self):
        from proposal_reviewer import cut_at_stop_marker
        out = cut_at_stop_marker(self.DOC, "References Cited")
        self.assertIn("Aims text.", out)
        self.assertNotIn("Smith 2020", out)
        self.assertTrue(out.rstrip().endswith("How."))

    def test_marker_without_a_heading_cuts_at_first_mention(self):
        from proposal_reviewer import cut_at_stop_marker
        self.assertEqual(cut_at_stop_marker("a\nReferences\nb", "References"), "a\n")

    def test_empty_parent_reads_its_subsections(self):
        from proposal_reviewer import parse_sections, get_body
        secs = parse_sections(self.DOC)
        body, title = get_body(secs, self.DOC, "7")
        self.assertIn("Who.", body)
        self.assertIn("How.", body)
        self.assertIn("Team", title)

    def test_parent_with_its_own_text_reads_only_that(self):
        from proposal_reviewer import parse_sections, get_body
        doc = "# 7. Team\nIntro.\n## 7.1 People\nWho.\n"
        body, _ = get_body(parse_sections(doc), doc, "7")
        self.assertEqual(body, "Intro.")

    def test_dry_run_notes_the_cut_and_counts_children_as_read(self):
        import tempfile
        from draft_config import run_dry_run
        cfg = {"stop_marker": "References Cited",
               "criteria": [{"section": "1", "name": "A", "max": 5, "look_for": "x"},
                            {"section": "7", "name": "T", "max": 5, "look_for": "x"}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.md"
            p.write_text(self.DOC)
            report, _ = run_dry_run(cfg, p)
        self.assertIn("Stop marker 'References Cited' keeps the first", report)
        self.assertNotIn("Sections no criterion reads", report)
        self.assertNotIn(" NO ", report)

    def test_dry_run_warns_when_the_marker_leaves_nothing(self):
        import tempfile
        from draft_config import run_dry_run
        cfg = {"stop_marker": "Aims",
               "criteria": [{"section": "1", "name": "A", "max": 5, "look_for": "x"}]}
        doc = "Preface mentions Aims.\n1.1 Aims\nText.\n"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.txt"
            p.write_text(doc)
            report, _ = run_dry_run(cfg, p)
        self.assertIn("No sections are left before it", report)


if __name__ == "__main__":
    unittest.main()
