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


if __name__ == "__main__":
    unittest.main()
