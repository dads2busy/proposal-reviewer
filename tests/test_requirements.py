import unittest

import requirements as rq

CFG = {
    "criteria": [
        {"id": "arpah.merit", "name": "Overall merit",
         "look_for": "Major technical risks identified, with clearly defined and "
                     "feasible mitigation."},
        {"name": "Open-source licensing",
         "look_for": "Use of commercial-friendly open-source licenses (MIT, BSD, "
                     "Apache 2.0) for software."},
    ],
    "keywords": [{"pattern": "connect-a-thon", "label": "Connect-a-thon participation"}],
}
ITEMS = [("R1", "Identify major technical risks"),
         ("R2", "Prefer commercial-friendly open-source licenses"),
         ("R3", "Take part in the connect-a-thon"),
         ("R4", "Use 11-point font")]


def rows_for(entries, items=ITEMS):
    rows, stray = rq.account(items, entries, CFG)
    return {r["id"]: r for r in rows}, stray


class TestParseList(unittest.TestCase):
    def test_numbers_are_ours_in_order(self):
        text = (" 1. First item\n\n2. Second item\n2. Repeated number\n"
                "## Section\n7) Seventh\n")
        self.assertEqual(rq.parse_list(text),
                         [("R1", "First item"), ("R2", "Second item"),
                          ("R3", "Repeated number"), ("R4", "Seventh")])

    def test_wrapped_line_joins_its_item_and_preamble_is_dropped(self):
        text = "Here is the list:\n1. Address all four\n   technical areas\n2. **Two**\n"
        self.assertEqual(rq.parse_list(text),
                         [("R1", "Address all four technical areas"), ("R2", "**Two**")])

    def test_bold_and_bulleted_numbers(self):
        self.assertEqual(rq.parse_list("**1.** One\n- 2. Two\n"),
                         [("R1", "One"), ("R2", "Two")])

    def test_empty(self):
        self.assertEqual(rq.parse_list(""), [])
        self.assertEqual(rq.parse_list(None), [])


class TestAccount(unittest.TestCase):
    def test_a1_criterion_words_found(self):
        r, _ = rows_for([{"item": "R1", "scored_by": "arpah.merit",
                          "words": "major technical risks identified"}])
        self.assertEqual(r["R1"]["status"], "scored")

    def test_a1_criterion_by_name(self):
        r, _ = rows_for([{"item": "R2", "scored_by": "Open-source licensing",
                          "words": "commercial-friendly open-source licenses"}])
        self.assertEqual(r["R2"]["status"], "scored")
        self.assertEqual(r["R2"]["by"], "Open-source licensing")

    def test_a2_words_not_in_look_for(self):
        r, _ = rows_for([{"item": "R1", "scored_by": "arpah.merit",
                          "words": "alternative approaches considered"}])
        self.assertEqual(r["R1"]["status"], "check")
        self.assertIn("not in arpah.merit", r["R1"]["why"])

    def test_a3_unknown_criterion(self):
        r, _ = rows_for([{"item": "R1", "scored_by": "arpah.risk",
                          "words": "major technical risks"}])
        self.assertEqual(r["R1"]["status"], "check")
        self.assertIn("no criterion or keyword", r["R1"]["why"])

    def test_a4_keyword(self):
        for ref in ("keyword: Connect-a-thon participation", "keyword: connect-a-thon"):
            r, _ = rows_for([{"item": "R3", "scored_by": ref, "words": "connect-a-thon"}])
            self.assertEqual(r["R3"]["status"], "scored", ref)
            self.assertEqual(r["R3"]["by"], "keyword: Connect-a-thon participation")

    def test_a4_keyword_words_not_in_it(self):
        r, _ = rows_for([{"item": "R3", "scored_by": "keyword: connect-a-thon",
                          "words": "bake-off"}])
        self.assertEqual(r["R3"]["status"], "check")

    def test_a4_unknown_keyword(self):
        r, _ = rows_for([{"item": "R3", "scored_by": "keyword: hackathon",
                          "words": "hackathon"}])
        self.assertEqual(r["R3"]["status"], "check")

    def test_a5_not_scored(self):
        r, _ = rows_for([{"item": "R4", "not_scored": "submission format"}])
        self.assertEqual(r["R4"]["status"], "not scored")
        self.assertEqual(r["R4"]["why"], "submission format")

    def test_a6_missing(self):
        r, _ = rows_for([{"item": "R4", "not_scored": "format"}])
        self.assertEqual(r["R1"]["status"], "not accounted")
        self.assertEqual(rq.missing(list(r.values())), ["R1", "R2", "R3"])

    def test_a7_stray_item(self):
        _, stray = rows_for([{"item": "R9", "not_scored": "x"}])
        self.assertEqual(stray, ["R9"])

    def test_a7_bare_number_is_read_as_its_item(self):
        r, stray = rows_for([{"item": 4, "not_scored": "format"}])
        self.assertEqual(r["R4"]["status"], "not scored")
        self.assertEqual(stray, [])

    def test_a8_both_or_neither(self):
        r, _ = rows_for([{"item": "R1", "scored_by": "arpah.merit",
                          "words": "major technical risks", "not_scored": "x"},
                         {"item": "R2"}])
        self.assertEqual(r["R1"]["status"], "check")
        self.assertEqual(r["R2"]["status"], "check")

    def test_a9_first_entry_wins(self):
        r, _ = rows_for([{"item": "R4", "not_scored": "format"},
                         {"item": "R4", "scored_by": "arpah.merit",
                          "words": "major technical risks"}])
        self.assertEqual(r["R4"]["status"], "not scored")

    def test_a10_too_few_words(self):
        r, _ = rows_for([{"item": "R1", "scored_by": "arpah.merit", "words": "risks"}])
        self.assertEqual(r["R1"]["status"], "check")
        self.assertIn("fewer than", r["R1"]["why"])

    def test_words_match_on_whole_words_only(self):
        r, _ = rows_for([{"item": "R1", "scored_by": "arpah.merit",
                          "words": "jor technical"}])
        self.assertEqual(r["R1"]["status"], "check")


class TestAuditReply(unittest.TestCase):
    def test_parse_fenced_list(self):
        reply = "Here:\n```yaml\n- item: R1\n  not_scored: x\n```\nDone."
        self.assertEqual(rq.parse_audit(reply), [{"item": "R1", "not_scored": "x"}])

    def test_unquoted_keyword_reference(self):
        # From a real reply (NSF 24-597, 2026-12-08): unquoted, a second ": " is
        # not valid YAML, and the whole reply was lost.
        reply = ("```yaml\n- item: R1\n  scored_by: keyword: NRT prefix in title\n"
                 "  words: \"NRT prefix in title\"\n- item: R2\n"
                 "  not_scored: \"missing from the configuration\"\n```")
        self.assertEqual(rq.parse_audit(reply), [
            {"item": "R1", "scored_by": "keyword: NRT prefix in title",
             "words": "NRT prefix in title"},
            {"item": "R2", "not_scored": "missing from the configuration"}])

    def test_quoting_keeps_apostrophes_and_leaves_quoted_values(self):
        reply = ("```yaml\n- item: R1\n  scored_by: keyword: PI's plan\n"
                 "  words: 'PI''s plan'\n```")
        self.assertEqual(rq.parse_audit(reply)[0]["scored_by"], "keyword: PI's plan")
        self.assertEqual(rq.parse_audit(reply)[0]["words"], "PI's plan")

    def test_unreadable(self):
        self.assertIsNone(rq.parse_audit("no list here"))
        self.assertIsNone(rq.parse_audit("```yaml\nkey: value\n```"))
        self.assertIsNone(rq.parse_audit("```yaml\n- [unclosed\n```"))

    def test_merge_rows_fills_only_missing(self):
        rows, _ = rq.account(ITEMS, [{"item": "R4", "not_scored": "format"}], CFG)
        more, _ = rq.account(ITEMS, [{"item": "R1", "scored_by": "arpah.merit",
                                      "words": "major technical risks"},
                                     {"item": "R4", "not_scored": "changed"}], CFG)
        merged = {r["id"]: r for r in rq.merge_rows(rows, more)}
        self.assertEqual(merged["R1"]["status"], "scored")
        self.assertEqual(merged["R4"]["why"], "format")
        self.assertEqual(merged["R2"]["status"], "not accounted")

    def test_prompt_carries_items_and_config(self):
        p = rq.audit_prompt(ITEMS, CFG)
        self.assertIn("R2. Prefer commercial-friendly open-source licenses", p)
        self.assertIn("arpah.merit", p)
        self.assertIn("connect-a-thon", p)


class TestNotes(unittest.TestCase):
    def test_every_item_appears_once_by_status(self):
        rows, _ = rq.account(ITEMS, [
            {"item": "R1", "scored_by": "arpah.merit", "words": "major technical risks"},
            {"item": "R2", "scored_by": "arpah.merit", "words": "open source"},
            {"item": "R4", "not_scored": "submission format"}], CFG)
        s = rq.notes_section(rows)
        self.assertIn("Scored: 1. Not scored: 1. To check: 1. Not accounted for: 1.", s)
        for rid, _ in ITEMS:
            self.assertEqual(s.count(f"{rid}. ") + s.count(f"| {rid} |"), 1, rid)
        self.assertLess(s.index("### Not accounted for"), s.index("### To check"))
        self.assertLess(s.index("### To check"), s.index("### Not scored"))

    def test_failed_list(self):
        s = rq.notes_section([], failed="the model returned 2 items")
        self.assertIn("could not be made: the model returned 2 items", s)

    def test_pipes_in_text_do_not_break_the_table(self):
        rows, _ = rq.account([("R1", "A | B")], [{"item": "R1", "scored_by":
                             "arpah.merit", "words": "major technical risks"}], CFG)
        self.assertIn("| R1 | A / B |", rq.notes_section(rows))
