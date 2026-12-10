"""merge_proposal.py: one file for the engine from a narrative and its attachments."""
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from proposal_reviewer import cut_at_stop_marker, parse_sections

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "merge_proposal.py"

NARRATIVE = ("# 1. Aims\nWe aim.\n\n# 2. Approach\nWe do.\n\n"
             "# 3. Team\nWe are.\n\n# 9. References\nSmith 2020.\n")
BUDGET = "Personnel costs are 40 percent.\n"
DMP = "# 1. Intro\nData are shared.\n\n1.2 Scope\nAll survey files.\n"


def xlsx(path, rows):
    """A minimal workbook: row 1 shared strings, then inline strings and numbers."""
    shared = ["Item", "Cost | USD"]
    cells = []
    for r, row in enumerate(rows, 1):
        out = []
        for c, (kind, v) in enumerate(row):
            ref = f"{'ABC'[c]}{r}"
            if kind == "s":
                out.append(f'<c r="{ref}" t="s"><v>{v}</v></c>')
            elif kind == "inline":
                out.append(f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>')
            else:
                out.append(f'<c r="{ref}"><v>{v}</v></c>')
        cells.append(f'<row r="{r}">{"".join(out)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml",
                   f'<workbook {ns} {rel}><sheets><sheet name="Budget" sheetId="1" '
                   'r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                   'relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml" '
                   'Type="x"/></Relationships>')
        z.writestr("xl/sharedStrings.xml",
                   f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in shared) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml",
                   f'<worksheet {ns}><sheetData>{"".join(cells)}</sheetData></worksheet>')


class MergeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, name, text):
        p = self.dir / name
        p.write_text(text)
        return p

    def run_merge(self, *files, config=None, out="merged.md"):
        cmd = [sys.executable, str(SCRIPT), *map(str, files), "--out", str(self.dir / out)]
        if config:
            cmd += ["--config", str(config)]
        return subprocess.run(cmd, capture_output=True, text=True)

    def merged(self):
        return (self.dir / "merged.md").read_text()


class TestNumbering(MergeTest):
    def test_attachments_continue_the_numbering(self):
        n = self.write("narr.md", NARRATIVE.replace("# 9. References\nSmith 2020.\n", ""))
        b = self.write("Budget_Justification.md", BUDGET)
        d = self.write("data-management-plan.txt", "Data are shared.\n")
        r = self.run_merge(n, b, d)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.merged()
        self.assertIn("# 4. Budget Justification\n", text)
        self.assertIn("# 5. data management plan\n", text)
        sections = parse_sections(text)
        self.assertIn("Personnel costs", sections["4"]["body"])
        self.assertEqual(sections["5"]["body"], "Data are shared.")
        self.assertIn("section 4", r.stdout)

    def test_narrative_without_numbered_headings_starts_at_one(self):
        n = self.write("narr.md", "# Aims\nWe aim.\n")
        b = self.write("budget.md", BUDGET)
        r = self.run_merge(n, b)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# 1. budget\n", self.merged())


class TestAttachmentHeadings(MergeTest):
    def test_headings_inside_an_attachment_fold_into_its_section(self):
        n = self.write("narr.md", NARRATIVE.replace("# 9. References\nSmith 2020.\n", ""))
        d = self.write("dmp.md", DMP)
        r = self.run_merge(n, d)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.merged()
        self.assertIn("**1. Intro**", text)
        self.assertIn("**1.2 Scope**", text)
        sections = parse_sections(text)
        self.assertNotIn("1.2", sections)
        self.assertIn("All survey files.", sections["4"]["body"])
        self.assertEqual(sections["1"]["body"], "We aim.")

    def test_pandoc_heading_attributes_are_dropped(self):
        n = self.write("narr.md", "# 1. Aims\nWe aim.\n")
        d = self.write("dmp.md", "# Intro {#intro .unnumbered}\nData.\n")
        r = self.run_merge(n, d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("**Intro**\nData.", self.merged())


class TestPlacement(MergeTest):
    def test_attachments_go_before_the_stop_marker(self):
        n = self.write("narr.md", NARRATIVE)
        b = self.write("budget.md", BUDGET)
        cfg = self.write("c.yaml", 'name: T\nstop_marker: "# 9. References"\ncriteria: []\n')
        r = self.run_merge(n, b, config=cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.merged()
        self.assertLess(text.index("# 10. budget"), text.index("# 9. References"))
        self.assertIn("Personnel costs", cut_at_stop_marker(text, "# 9. References"))

    def test_without_config_attachments_are_appended(self):
        n = self.write("narr.md", NARRATIVE)
        b = self.write("budget.md", BUDGET)
        r = self.run_merge(n, b)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.merged()
        self.assertGreater(text.index("# 10. budget"), text.index("# 9. References"))

    def test_heading_pattern_matching_an_attachment_line_warns(self):
        n = self.write("narr.md", "# 1. Aims\nWe aim.\n")
        b = self.write("budget.md", "Intro.\nTA1. Costs for this area.\nMore.\n")
        cfg = self.write("c.yaml", "name: T\nheading_patterns:\n"
                         "  - {pattern: 'TA1\\.\\s[A-Z]', id: '4.1'}\ncriteria: []\n")
        r = self.run_merge(n, b, config=cfg)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("budget.md", r.stderr)
        self.assertIn("warning", r.stderr.lower())


class TestMarkerInAttachment(MergeTest):
    """The engine cuts at a `#` heading holding stop_marker, else at its first
    mention; an attachment that mentions it must not move the cut."""

    def cfg(self):
        return self.write("c.yaml", 'name: T\nstop_marker: "References"\ncriteria: []\n')

    def test_plain_text_narrative(self):
        n = self.write("narr.txt", "1.1 Background\nWe aim.\n\nReferences\nSmith 2020.\n")
        d = self.write("dmp.txt", "Data plan body.\nWe follow References standards.\n")
        b = self.write("budget.txt", BUDGET)
        r = self.run_merge(n, d, b, config=self.cfg())
        self.assertEqual(r.returncode, 0, r.stderr)
        scored = parse_sections(cut_at_stop_marker(self.merged(), "References"))
        self.assertIn("We follow References standards.", scored["2"]["body"])
        self.assertIn("Personnel costs", scored["3"]["body"])
        self.assertNotIn("Smith 2020", cut_at_stop_marker(self.merged(), "References"))

    def test_indented_heading_in_attachment(self):
        n = self.write("narr.md", "# 1. Aims\nWe aim.\n\n# References\nSmith 2020.\n")
        d = self.write("dmp.md", "Data.\n  # References for data\nMore data.\n")
        b = self.write("budget.md", BUDGET)
        r = self.run_merge(n, d, b, config=self.cfg())
        self.assertEqual(r.returncode, 0, r.stderr)
        scored = parse_sections(cut_at_stop_marker(self.merged(), "References"))
        self.assertIn("More data.", scored["2"]["body"])
        self.assertIn("Personnel costs", scored["3"]["body"])


class TestNoConfigWarning(MergeTest):
    def test_merging_without_a_config_warns(self):
        n = self.write("narr.md", NARRATIVE)
        b = self.write("budget.md", BUDGET)
        r = self.run_merge(n, b)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--config", r.stderr)


class TestXlsx(MergeTest):
    def test_sheet_becomes_a_markdown_table(self):
        n = self.write("narr.md", "# 1. Aims\nWe aim.\n")
        x = self.dir / "budget.xlsx"
        xlsx(x, [[("s", 0), ("s", 1)], [("inline", "Travel"), ("n", 1200.5)]])
        r = self.run_merge(n, x)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = self.merged()
        self.assertIn("**Sheet: Budget**", text)
        self.assertIn("| Item | Cost \\| USD |", text)
        self.assertIn("| Travel | 1200.5 |", text)


class TestRefusals(MergeTest):
    def assert_refused(self, r, words):
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(words, r.stderr)
        self.assertFalse((self.dir / "merged.md").exists())

    def test_unsupported_suffix(self):
        n = self.write("narr.md", NARRATIVE)
        self.assert_refused(self.run_merge(n, self.write("a.pptx", "x")), "a.pptx")

    def test_missing_file(self):
        n = self.write("narr.md", NARRATIVE)
        self.assert_refused(self.run_merge(n, self.dir / "nope.md"), "nope.md")

    def test_out_equal_to_an_input(self):
        n = self.write("narr.md", NARRATIVE)
        b = self.write("budget.md", BUDGET)
        r = self.run_merge(n, b, out="budget.md")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("budget.md", r.stderr)
        self.assertEqual(b.read_text(), BUDGET)

    def test_out_naming_an_input_in_other_case(self):
        n = self.write("narr.md", NARRATIVE)
        b = self.write("budget.md", BUDGET)
        if not (self.dir / "NARR.md").exists():
            self.skipTest("case-sensitive filesystem")
        r = self.run_merge(n, b, out="NARR.md")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(n.read_text(), NARRATIVE)

    def test_one_file_is_refused(self):
        n = self.write("narr.md", NARRATIVE)
        self.assert_refused(self.run_merge(n), "at least two")


if __name__ == "__main__":
    unittest.main()
