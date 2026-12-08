import unittest

import yaml

import trace_check as tc

TEXT = ("Criterion 1: Significance (up to 25 points). Reviewers will assess whether the "
        "proposed work addresses an important problem for the agency mission. "
        "Approach carries 25 points in total.")
SRC = "Reviewers will assess whether the proposed work addresses an important problem for the agency mission"


def crit(name="Significance", **kw):
    d = {"name": name, "section": "1", "max": 25, "look_for": "x",
         "source": "Significance (up to 25 points). " + SRC, "points_basis": "published"}
    d.update(kw)
    return d


class TraceTests(unittest.TestCase):
    def test_exact_quote_found(self):
        self.assertTrue(tc.quote_found(SRC, tc.normalize(TEXT)))

    def test_quote_not_in_text_is_error(self):
        r = tc.check_trace({"criteria": [crit(source="Reviewers will not assess whether the work "
                                                    "addresses any problem for the agency mission today")]}, TEXT)
        self.assertTrue(r.errors)
        self.assertEqual(r.unverified, ["Significance"])

    def test_ligature_nbsp_hyphenation_page_header(self):
        text = "The pro-\nposal must de­scribe the ﬁnal plan.\nNSF p. 7\nfor dissemination"
        q = "The proposal must describe the final plan for dissemination"
        self.assertTrue(tc.quote_found(q, tc.normalize(text)))
        self.assertTrue(tc.quote_found("a b", tc.normalize("a b")))

    def test_scattered_quote_rejected(self):
        words = "alpha bravo charlie delta echo foxtrot golf hotel".split()
        text = " ".join(w + " x y z" for w in words)
        self.assertFalse(tc.quote_found(" ".join(words), tc.normalize(text)))

    def test_dropped_negation_rejected(self):
        text = "reviewers will not assess the plan for data sharing and long term access"
        q = "reviewers will assess the plan for data sharing and long term access"
        self.assertFalse(tc.quote_found(q, tc.normalize(text)))

    def test_whole_word_substring(self):
        self.assertFalse(tc.quote_found("within thirty day", tc.normalize("within thirty days")))

    def test_number_not_part_of_larger_number(self):
        for t in ("up to 25,000 dollars", "up to 25.5 points"):
            self.assertFalse(tc._has_number(25, t))
        self.assertTrue(tc._has_number(25, "worth 25% of the score"))
        self.assertTrue(tc._has_number(25, "(25 points)."))

    def test_too_short_quote_is_error(self):
        r = tc.check_trace({"criteria": [crit(source="Intellectual Merit")]}, "Intellectual Merit")
        self.assertTrue(any("words" in e for e in r.errors))

    def test_too_long_quote_is_error(self):
        words = " ".join(f"w{i}" for i in range(61))
        r = tc.check_trace({"criteria": [crit(source=words)]}, words)
        self.assertTrue(any("words" in e for e in r.errors))

    def test_published_max_must_appear(self):
        self.assertEqual(tc.check_trace({"criteria": [crit()]}, TEXT).errors, [])
        r = tc.check_trace({"criteria": [crit(max=20)]}, TEXT)
        self.assertTrue(any("20" in e for e in r.errors))

    def test_percentage_counts_as_published(self):
        t = "Criterion 1 (50%) covers the plan that reviewers will assess for the whole agency mission here"
        c = crit(max=50, source=t)
        self.assertEqual(tc.check_trace({"criteria": [c]}, t).errors, [])

    def test_split_sums_to_parent_figure(self):
        src = "Approach carries 25 points in total and reviewers will weigh each part of the work plan"
        def pair(a, b):
            return {"criteria": [
                crit("A", max=a, source=src, points_basis="split", parent="Approach"),
                crit("B", max=b, source=src, points_basis="split", parent="Approach")]}
        self.assertEqual(tc.check_trace(pair(15, 10), src).errors, [])
        self.assertTrue(tc.check_trace(pair(15, 15), src).errors)

    def test_split_requires_parent(self):
        r = tc.check_trace({"criteria": [crit(points_basis="split")]}, TEXT)
        self.assertTrue(any("parent" in e for e in r.errors))

    def test_missing_points_basis_is_error(self):
        c = crit()
        del c["points_basis"]
        self.assertTrue(tc.check_trace({"criteria": [c]}, TEXT).errors)

    def test_mapping_only_override_needs_no_source(self):
        child = {"criteria_override": {"a": {"section": "2"}, "b": {"group": "G", "section": "3"}}}
        self.assertEqual(tc.check_trace(child, TEXT).errors, [])

    def test_content_override_needs_source(self):
        child = {"criteria_override": {"a": {"max": 25}}}
        self.assertTrue(tc.check_trace(child, TEXT).errors)
        child = {"criteria_override": {"a": {"max": 25, "source": SRC + " 25", "points_basis": "published"}}}
        self.assertEqual(tc.check_trace(child, TEXT + " 25").errors, [])

    def test_drop_needs_source_or_reason(self):
        child = {"criteria_drop": [{"id": "x"}]}
        self.assertTrue(tc.check_trace(child, TEXT).errors)
        child = {"criteria_drop": [{"id": "x", "drop_reason": "not scored"}]}
        self.assertEqual(tc.check_trace(child, TEXT).errors, [])
        child = {"criteria_drop": [{"id": "x", "source": SRC}]}
        self.assertEqual(tc.check_trace(child, TEXT).errors, [])
        child = {"criteria_drop": [{"id": "x", "source": "Reviewers will never assess anything at all about the mission"}]}
        self.assertTrue(tc.check_trace(child, TEXT).errors)

    def test_ours_listed(self):
        c = crit("Ours one", points_basis="ours", max=7)
        r = tc.check_trace({"criteria": [c]}, TEXT)
        self.assertEqual(r.ours, ["Ours one"])
        self.assertEqual(r.errors, [])


class DropOverrideTests(unittest.TestCase):
    def test_failing_override_and_drop_listed(self):
        child = {"criteria_override": {"a": {"max": 25, "source": "Nothing like this appears in the text at all",
                                             "points_basis": "published"},
                                       "b": {"section": "2"}},
                 "criteria_drop": [{"id": "x", "source": "A quote that is absent from the solicitation entirely"},
                                   {"id": "y"}, {"id": "z", "drop_reason": "r"}]}
        r = tc.check_trace(child, TEXT)
        self.assertEqual(r.unverified_overrides, ["a"])
        self.assertEqual(r.unverified_drops, ["x", "y", "z"])
        self.assertEqual(r.unverified, [])

    def test_mark_block_override(self):
        y = "extends: b.yaml\ncriteria_override:\n  a:\n    max: 3  # c\n  b: {max: 4}\n  c: {}\n"
        out = tc.mark_unverified(y, [], overrides=["a", "b", "c"])
        data = yaml.safe_load(out)
        for k in "abc":
            self.assertEqual(data["criteria_override"][k]["trace"], "unverified")
        self.assertEqual(data["criteria_override"]["b"]["max"], 4)
        self.assertIn("# c", out)

    def test_mark_drops_appends_and_keeps_comments(self):
        y = "extends: b.yaml  # base\ncriteria_drop:\n  - {id: x, source: s}\n"
        out = tc.mark_unverified(y, [], drops=["x"])
        self.assertIn("# base", out)
        self.assertEqual(yaml.safe_load(out)["unverified_drops"], ["x"])
        out = tc.mark_unverified(out, [], drops=["y"])
        self.assertEqual(yaml.safe_load(out)["unverified_drops"], ["x", "y"])

    def test_unmarkable_override_raises(self):
        with self.assertRaises(ValueError):
            tc.mark_unverified("criteria_override:\n  a: {max: 1}\n", [], overrides=["zz"])


class EveryDropNeedsAPerson(unittest.TestCase):
    def test_drop_with_a_found_quote_is_still_unverified(self):
        child = {"criteria_drop": [{"id": "x", "source": SRC}]}
        r = tc.check_trace(child, TEXT)
        self.assertEqual(r.errors, [])
        self.assertEqual(r.unverified_drops, ["x"])

    def test_drop_with_a_reason_is_unverified(self):
        child = {"criteria_drop": [{"id": "x", "drop_reason": "scored elsewhere"}]}
        r = tc.check_trace(child, TEXT)
        self.assertEqual(r.errors, [])
        self.assertEqual(r.unverified_drops, ["x"])


class MarkTests(unittest.TestCase):
    YAML = """name: T
criteria:
  # first
  - name: "Quoted: one"
    section: "1"  # keep
    max: 5
  - name: Plain two
    section: "2"
    max: 5
"""

    def test_mark_unverified_keeps_comments(self):
        out = tc.mark_unverified(self.YAML, ["Quoted: one"])
        self.assertIn("# first", out)
        self.assertIn("# keep", out)
        data = yaml.safe_load(out)
        self.assertEqual(data["criteria"][0]["trace"], "unverified")
        self.assertNotIn("trace", data["criteria"][1])

    def test_mark_unquoted_name(self):
        data = yaml.safe_load(tc.mark_unverified(self.YAML, ["Plain two"]))
        self.assertEqual(data["criteria"][1]["trace"], "unverified")

    def test_unknown_name_raises(self):
        with self.assertRaises(ValueError):
            tc.mark_unverified(self.YAML, ["Nope"])


class TestMarkIndentlessList(unittest.TestCase):
    def test_marks_criteria_in_an_unindented_list(self):
        import trace_check as tc
        text = "criteria:\n- name: A\n  max: 3\n- name: B\n  max: 4\n"
        out = tc.mark_unverified(text, ["B"])
        self.assertEqual(yaml.safe_load(out)["criteria"][1]["trace"], "unverified")


class FurnitureTests(unittest.TestCase):
    HEAD = "NSF 26-512  Program Solicitation"

    def _pages(self, n=3):
        body = ["The review panel will consider the quality of the plan for",
                "dissemination of results to the research community and the public."]
        pages = []
        for i in range(1, n + 1):
            lines = [self.HEAD, f"Page {i}", "filler text number %d for this page" % i]
            if i == 1:
                lines.append(body[0])
            if i == 2:
                lines.append(body[1])
            lines.append(f"{i} of {n}")
            pages.append("\n".join(lines))
        return "\f".join(pages)

    def test_running_header_stripped(self):
        text = self._pages(3)
        q = ("The review panel will consider the quality of the plan for dissemination "
             "of results to the research community and the public.")
        self.assertTrue(tc.quote_found(q, tc.normalize(tc.strip_page_furniture(text))))
        c = crit(source=q, points_basis="ours")
        del c["max"]
        child = {"criteria": [c]}
        self.assertEqual(tc.check_trace(child, text).errors, [])

    def test_criterion_headings_not_stripped(self):
        text = "\f".join(f"Criterion {i} ({p} points)\n{w} the proposed work in detail"
                         for i, p, w in ((1, 40, "Assess"), (2, 30, "Judge"), (3, 20, "Rate")))
        q = "Criterion 1 (40 points) Assess the proposed work in detail"
        self.assertIn("Criterion 2 (30 points)", tc.strip_page_furniture(text))
        self.assertTrue(tc.quote_found(q, tc.normalize(tc.strip_page_furniture(text))))

    def test_repeated_negation_line_kept(self):
        text = "\f".join(f"Review plans {a}.\nDo not duplicate.\nthen decide {b}."
                         for a, b in (("first", "alpha"), ("second", "beta"), ("third", "gamma")))
        stripped = tc.strip_page_furniture(text)
        self.assertIn("Do not duplicate.", stripped)
        self.assertFalse(tc.quote_found("Review plans first. then decide alpha.",
                                        tc.normalize(stripped)))

    def test_furniture_needs_three_pages(self):
        text = self._pages(2)
        self.assertIn(self.HEAD, tc.strip_page_furniture(text))

    def test_page_number_lines_removed_without_form_feed(self):
        out = tc.strip_page_furniture("alpha beta\n7\nPage 8\n- 9 -\n10 of 40\ngamma")
        self.assertEqual(out.split(), ["alpha", "beta", "gamma"])

    def test_neither_is_a_negation(self):
        text = "each criterion is necessary but neither, by itself, is sufficient for review"
        q = "each criterion is necessary but by itself, is sufficient for review"
        self.assertFalse(tc.quote_found(q, tc.normalize(text)))



SOL = ("The program supports early career scientists who propose basic research in the "
       "areas the Office of Science funds. The Basic Energy Sciences program will not "
       "support applications with a primary goal of engineering development or device "
       "optimization.")
GOOD_SRC = ("The program supports early career scientists who propose basic research in "
            "the areas the Office of Science funds.")
BES_SRC = ("The Basic Energy Sciences program will not support applications with a "
           "primary goal of engineering development")


class TestQuoteForms(unittest.TestCase):
    # Two passages on different pages, and a compound broken across a line.
    SOL = ("Proposals should identify the individual responsible for day-to-day "
           "project management and reporting across the whole program. "
           "Several unrelated sentences sit between the two passages here, about "
           "budgets, deadlines and the format of the cover page for the volume. "
           "This individual should have experience managing large multi-team "
           "efforts and a suitable level of effort (worth 12 points). "
           "TA4 will return high-\nquality data and metadata to every team that asks.")
    P1 = ("Proposals should identify the individual responsible for day-to-day "
          "project management and reporting")
    P2 = ("This individual should have experience managing large multi-team "
          "efforts and a suitable level of effort")

    def check(self, src, **kw):
        c = crit(name="PM", source=src, points_basis="ours", max=12)
        c.update(kw)
        return tc.check_trace({"criteria": [c]}, self.SOL)

    def test_compound_broken_at_a_line_is_found(self):
        r = self.check("TA4 will return high-quality data and metadata to every team")
        self.assertEqual(r.errors, [])

    def test_word_broken_at_a_line_is_still_found(self):
        self.assertTrue(tc.quote_found(
            "The proposal must describe the final plan",
            tc.normalize("The pro-\nposal must describe the final plan")))

    def test_list_of_verbatim_quotes_passes(self):
        self.assertEqual(self.check([self.P1, self.P2]).errors, [])

    def test_list_names_the_quote_not_found(self):
        r = self.check([self.P1, "This individual must hold a doctorate in "
                                 "computer science from any university"])
        self.assertEqual(r.unverified, ["PM"])
        self.assertEqual(len(r.errors), 1)
        self.assertIn("source quote 2 of 2 not found in the solicitation", r.errors[0])

    def test_each_quote_in_a_list_is_length_checked(self):
        r = self.check([self.P1, "too short"])
        self.assertIn("source quote 2 of 2 is 2 words", r.errors[0])

    def test_more_than_three_quotes_is_an_error(self):
        r = self.check([self.P1] * 4)
        self.assertIn("at most 3 quotes", r.errors[0])

    def test_joined_passages_get_a_hint(self):
        r = self.check(self.P1 + ". " + self.P2 + ".")
        self.assertEqual(len(r.errors), 1)
        self.assertIn("source quote not found in the solicitation", r.errors[0])
        self.assertIn("give them as a list", r.errors[0])

    def test_published_points_may_sit_in_any_quote(self):
        r = self.check([self.P1, self.P2 + " (worth 12 points)"],
                       points_basis="published")
        self.assertEqual(r.errors, [])

    def test_context_source_may_be_a_list(self):
        child = {"rfa_context": "The program wants a named project manager.",
                 "rfa_context_sources": [
                     {"says": "The program wants a named project manager.",
                      "source": [self.P1, self.P2]}]}
        r = tc.check_trace(child, self.SOL)
        self.assertEqual(r.errors, [])
        self.assertEqual(r.unverified_context, [])


class TestKeywordTrace(unittest.TestCase):
    SOL = ("Proposers must extend the twin to a second disease area by Phase III "
           "and release software under a commercial-friendly license. The team "
           "must name a Software Architect and hold a connect-a-\nthon.")

    def errs(self, *patterns):
        child = {"keywords": [{"pattern": p, "category": "c"} for p in patterns]}
        return tc.check_trace(child, self.SOL).errors

    def test_phrases_from_the_solicitation_pass(self):
        self.assertEqual(self.errs("second disease area", "commercial-friendly licen",
                                   "software architect", "connect.?a.?thon"), [])

    def test_invented_label_fails(self):
        errors = self.errs("ta2 orchestration")
        self.assertEqual(len(errors), 1)
        self.assertIn("'ta2 orchestration': not found in the solicitation", errors[0])

    def test_bad_regex_is_reported(self):
        self.assertIn("not a valid regex", self.errs("second (disease")[0])


class TestContextTrace(unittest.TestCase):
    def child(self, ctx, entries):
        return {"extends": "agencies/doe-science.yaml", "rfa_context": ctx,
                "rfa_context_sources": entries}

    def test_each_statement_with_a_found_quote_passes(self):
        res = tc.check_trace(self.child(
            "It funds early career scientists doing basic research. Basic Energy "
            "Sciences does not fund engineering development.",
            [{"says": "It funds early career scientists doing basic research.",
              "source": GOOD_SRC},
             {"says": "Basic Energy Sciences does not fund engineering development.",
              "source": BES_SRC}]), SOL)
        self.assertEqual(res.errors, [])
        self.assertEqual(res.unverified_context, [])
        self.assertEqual(len(res.context_sources), 2)

    def test_invented_quote_is_unverified(self):
        res = tc.check_trace(self.child(
            "It does not fund curriculum products.",
            [{"says": "It does not fund curriculum products.",
              "source": "The program does not fund curriculum products without a "
                        "rigorous research design"}]), SOL)
        self.assertEqual(res.unverified_context, ["statement 1"])
        self.assertIn("not found in the solicitation", res.errors[0])

    def test_statement_without_an_entry_is_unverified(self):
        res = tc.check_trace(self.child(
            "It funds early career scientists doing basic research. It also excludes "
            "applied research and device work across every program office.",
            [{"says": "It funds early career scientists doing basic research.",
              "source": GOOD_SRC}]), SOL)
        self.assertIn("text without a source", res.unverified_context)

    def test_says_must_come_from_rfa_context(self):
        res = tc.check_trace(self.child(
            "It funds early career scientists.",
            [{"says": "Something else entirely.", "source": GOOD_SRC}]), SOL)
        self.assertIn("statement 1", res.unverified_context)

    def test_missing_sources_is_unverified(self):
        res = tc.check_trace({"rfa_context": "It funds early career scientists."}, SOL)
        self.assertEqual(res.unverified_context, ["all statements"])

    def test_no_context_needs_no_sources(self):
        self.assertEqual(tc.check_trace({"name": "x"}, SOL).errors, [])

    def test_marking_records_failed_statements(self):
        text = ("extends: agencies/doe-science.yaml\nrfa_context: X.\n"
                "rfa_context_sources:\n  - {says: X., source: y}\n")
        out = tc.mark_unverified(text, [], contexts=["statement 1",
                                                     "text without a source"])
        data = yaml.safe_load(out)
        self.assertEqual(data["unverified_context"],
                         ["statement 1", "text without a source"])


if __name__ == "__main__":
    unittest.main()


TABLE = """\
The following tables present the program milestones and metrics.

Table 1: Program Milestones
                 Phase I                        Phase II                        Phase III

 System-Level    Domain-Driven Design           Cross-team interface            Transition plan delivered; at
                 workshop completed;            speciﬁcation updated            least one sustained
                 shared interface               based on Phase I learnings;     partnership or adoption
                 speciﬁcation published.        all teams conﬁrm                path established. Cross-
                 Initial walking skeleton       interoperability test plan.     team interoperability
                 demonstration within each      Closed-loop operation with      demonstrated end-to-end;
                 team (TA2 proposes             measurable improvement in       external researchers (not on
                 experiment → TA3               TA1 predictive performance      performer teams) use IGoR

The program will hold reviews twice a year. Teams should plan for travel and for
the preparation of materials that the reviewers ask for in advance of each review.
"""


class TestTableColumns(unittest.TestCase):
    """A table that pdftotext -layout lays out in side-by-side columns: a cell's
    text is interleaved line by line with its neighbours'."""

    def check(self, quote):
        child = {"criteria": [crit(source=quote, points_basis="ours")]}
        return tc.check_trace(child, TABLE)

    def test_quote_from_a_cell_is_found(self):
        r = self.check("Transition plan delivered; at least one sustained partnership "
                       "or adoption path established.")
        self.assertEqual(r.unverified, [])

    def test_quote_from_a_middle_cell_is_found(self):
        r = self.check("Cross-team interface specification updated based on Phase I "
                       "learnings; all teams confirm interoperability test plan.")
        self.assertEqual(r.unverified, [])

    def test_words_mixed_from_two_columns_are_not_found(self):
        r = self.check("Transition plan delivered; at least one sustained workshop "
                       "completed; shared interface specification published.")
        self.assertEqual(r.unverified, ["Significance"])

    def test_altered_cell_quote_is_not_found(self):
        r = self.check("Transition plan delivered; at least two sustained partnerships "
                       "or adoption paths established.")
        self.assertEqual(r.unverified, ["Significance"])

    def test_prose_is_read_as_before(self):
        self.assertEqual(tc.read_columns("The program will hold reviews twice a year.\n"
                                         "Teams should plan for travel."),
                         "The program will hold reviews twice a year.\n"
                         "Teams should plan for travel.")
        r = self.check("Teams should plan for travel and for the preparation of materials "
                       "that the reviewers ask for")
        self.assertEqual(r.unverified, [])

    def test_two_line_block_is_left_alone(self):
        text = "Alpha beta    gamma delta\nEpsilon zeta  eta theta"
        self.assertEqual(tc.read_columns(text), text)

    def test_keyword_in_a_cell_is_found(self):
        child = {"criteria": [crit()],
                 "keywords": [{"pattern": "adoption path established", "label": "x"}]}
        r = tc.check_trace(child, TEXT + "\n\n" + TABLE)
        self.assertFalse(any("adoption path" in e for e in r.errors), r.errors)
