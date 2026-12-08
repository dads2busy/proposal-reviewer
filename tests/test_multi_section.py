import json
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


def _scores_by_text(table, seen=None):
    """A fake chat_fn whose score depends on which marker text the prompt holds.
    `table` maps a marker to an awarded value, or to None for unparseable output."""
    def fake(model, system, user, timeout=900, **kw):
        if seen is not None:
            seen.append(user)
        for marker, awarded in table.items():
            if marker in user:
                if awarded is None:
                    return "not json"
                return json.dumps({"awarded": awarded, "max": 10,
                                   "strengths": [f"good {marker}"],
                                   "gaps": [f"weak {marker}"],
                                   "justification": f"j {marker}"})
        raise AssertionError("no marker in prompt")
    return fake


SECTIONS = {
    "1": {"title": "1 Aims", "body": "AAA aims text"},
    "2": {"title": "2 Plan", "body": "BBB plan text"},
    "4.1": {"title": "4.1 X", "body": "x"},
    "4.2": {"title": "4.2 Y", "body": "y"},
}

# Section 2 is large enough that 1 and 2 cannot share a batch at the default cap.
SPLIT = dict(SECTIONS, **{"2": {"title": "2 Plan", "body": "BBB" + "p" * 20000}})


def _crit(**kw):
    c = {"name": "C", "max": 10, "look_for": "lf", "group": "G"}
    c.update(kw)
    return c


def _review(crit, table, seen=None, sections=SECTIONS):
    results, report = pr.review_with_model(
        "m", {"criteria": [crit]}, sections, "full", chat_fn=_scores_by_text(table, seen))
    return results[0], report


class TestScoringAcrossSections(unittest.TestCase):
    def test_single_section_prompt_unchanged(self):
        seen = []
        res, _ = _review(_crit(section="1"), {"AAA": 7}, seen)
        expected = ("CRITERION: C  (max 10 points)\n"
                    "WHAT REVIEWERS LOOK FOR: lf\n"
                    "\nPROPOSAL SECTION \u2014 1 Aims:\nAAA aims text")
        self.assertEqual(seen, [expected])
        self.assertNotIn("assessed across", seen[0])
        self.assertEqual(res["awarded"], 7)
        self.assertEqual(res["strengths"], ["good AAA"])
        self.assertEqual(res["gaps"], ["weak AAA"])
        self.assertEqual(res["justification"], "j AAA")

    def test_single_section_list_prompt_unchanged(self):
        a, b = [], []
        _review(_crit(section="1"), {"AAA": 7}, a)
        _review(_crit(sections=["1"]), {"AAA": 7}, b)
        self.assertEqual(a, b)

    def test_weighted_mean_and_rounding(self):
        res, _ = _review(_crit(sections={"1": 2, "2": 1}), {"AAA": 10, "BBB": 5},
                         sections=SPLIT)
        self.assertEqual(res["awarded"], 8)          # 25/3 = 8.33
        res, _ = _review(_crit(sections=["1", "2"]), {"AAA": 7, "BBB": 8}, sections=SPLIT)
        self.assertEqual(res["awarded"], 8)          # 7.5 rounds half up

    def test_decimal_weights_round_half_up(self):
        crit = _crit(max=10)
        for w in (0.1, 0.2, 0.3, 1.1):
            parts = [{"awarded": 2, "ids": ["a"], "weight": w, "missing": False},
                     {"awarded": 5, "ids": ["b"], "weight": w, "missing": False}]
            self.assertEqual(pr.combine_parts(crit, parts)["awarded"], 4, w)

    def test_missing_section_keeps_weight(self):
        seen = []
        res, report = _review(_crit(sections=["1", "9"]), {"AAA": 10}, seen)
        self.assertEqual(res["awarded"], 5)
        self.assertEqual(len(seen), 1)
        self.assertTrue(any("Section 9 not found in proposal." in g for g in res["gaps"]))
        self.assertIn("- \u00a79: 0/10 (not found)", report)

    def test_all_missing_counts_as_missing(self):
        seen = []
        res, _ = _review(_crit(sections=["8", "9"]), {"AAA": 10}, seen)
        self.assertEqual(res["awarded"], 0)
        self.assertEqual(seen, [])
        self.assertTrue(pr.is_missing_result(res))
        res, _ = _review(_crit(section="9"), {"AAA": 10}, seen)
        self.assertEqual(seen, [])
        self.assertEqual(res["gaps"], ["Section 9 not found in proposal."])
        self.assertTrue(pr.is_missing_result(res))

    def test_unparsed_part_drops_out(self):
        res, report = _review(_crit(sections=["1", "2"]), {"AAA": 6, "BBB": None},
                              sections=SPLIT)
        self.assertEqual(res["awarded"], 6)
        self.assertIn("1 of 2 sections unparsed", res["justification"])
        self.assertIn("- \u00a72: -/10 (unparsed, not counted)", report)
        res, _ = _review(_crit(sections=["1", "2"]), {"AAA": None, "BBB": None},
                         sections=SPLIT)
        self.assertEqual(res["awarded"], 0)
        self.assertTrue(res["justification"].startswith("UNPARSED MODEL OUTPUT"))

    def test_ask_model_flags_unparsed(self):
        res = pr.ask_model("m", "s", _crit(), "T", "AAA",
                           chat_fn=_scores_by_text({"AAA": None}))
        self.assertTrue(res.get("unparsed"))
        res = pr.ask_model("m", "s", _crit(), "T", "AAA",
                           chat_fn=_scores_by_text({"AAA": 3}))
        self.assertNotIn("unparsed", res)

    def test_packed_sections_make_one_call(self):
        seen = []
        res, _ = _review(_crit(sections=["1", "2"]), {"AAA": 6}, seen)
        self.assertEqual(len(seen), 1)
        self.assertIn("1 Aims\nAAA aims text\n\n2 Plan\nBBB plan text", seen[0])
        self.assertNotIn("assessed across", seen[0])
        self.assertEqual(res["awarded"], 6)

    def test_batching(self):
        secs = {"A": {"title": "A", "body": "a" * 38},     # 40 chars with title line
                "B": {"title": "B", "body": "b" * 38},
                "C": {"title": "C", "body": "c" * 148},
                "D": {"title": "D", "body": "d" * 28}}
        crit = _crit(sections={"A": 1, "B": 2, "C": 1, "D": 3})
        batches = pr.section_batches(crit, secs, "full", 100)
        self.assertEqual([b["ids"] for b in batches], [["A", "B"], ["C"], ["D"]])
        self.assertEqual([b["weight"] for b in batches], [3.0, 1.0, 3.0])
        self.assertTrue(all(b["found"] for b in batches))
        self.assertEqual(batches[0]["body"], "A\n" + "a" * 38 + "\n\nB\n" + "b" * 38)

    def test_batching_missing_is_alone(self):
        batches = pr.section_batches(_crit(sections=["1", "9", "2"]), SECTIONS, "f", 1000)
        self.assertEqual([b["ids"] for b in batches], [["1"], ["9"], ["2"]])
        self.assertEqual([b["found"] for b in batches], [True, False, True])
        self.assertEqual(batches[1]["body"], "")

    def test_single_batch_matches_get_body(self):
        for crit in (_crit(section="1"), _crit(section="*")):
            sid = crit["section"]
            body, title = pr.get_body(SECTIONS, "full", sid)
            [b] = pr.section_batches(crit, SECTIONS, "full", 5)
            self.assertEqual((b["body"], b["title"], b["found"]), (body, title, True))

    def test_note_names_the_other_sections(self):
        seen = []
        _review(_crit(sections=["1", "2"]), {"AAA": 5, "BBB": 5}, seen,
                sections=SPLIT)
        self.assertEqual(len(seen), 2)
        self.assertIn("assessed across", seen[0])
        self.assertIn("this part is \u00a71", seen[0])
        self.assertIn("(\u00a72)", seen[0])
        self.assertIn("(\u00a71)", seen[1])
        self.assertLess(seen[0].index("assessed across"), seen[0].index("PROPOSAL SECTION"))

    def test_strengths_and_gaps_prefixed(self):
        res, _ = _review(_crit(sections=["1", "2"]), {"AAA": 5, "BBB": 5},
                         sections=SPLIT)
        self.assertEqual(res["strengths"], ["\u00a71: good AAA", "\u00a72: good BBB"])
        self.assertEqual(res["gaps"], ["\u00a71: weak AAA", "\u00a72: weak BBB"])

    def test_digest_section_lists_ids(self):
        crit = _crit(sections=["4.1", "4.2"])
        r = {"awarded": 3, "max": 10, "gaps": ["g"], "strengths": [], "justification": ""}
        d = pr.build_recommendation_digest({"criteria": [crit]}, ["a", "b"],
                                           {"a": [r], "b": [r]})
        self.assertEqual(d[0]["section"], "4.1, 4.2")
        d = pr.build_recommendation_digest({"criteria": [_crit(section="3")]}, ["a", "b"],
                                           {"a": [r], "b": [r]})
        self.assertEqual(d[0]["section"], "3")



import contextlib
import io
import re


def _dry(cfg, sections, full="full", **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        pr.dry_run(dict(cfg, **kw), sections, full)
    return buf.getvalue()


class TestDryRunListedSections(unittest.TestCase):
    def test_dry_run_rows_per_pair(self):
        cfg = {"criteria": [_crit(sections=["1", "9"])]}
        out = _dry(cfg, SECTIONS)
        rows = [l for l in out.splitlines() if "(/10)" in l]
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0].rstrip().endswith("(/10) [1/2]"))
        self.assertTrue(rows[1].rstrip().endswith("(/10) [2/2]"))
        self.assertIsNone(re.match(r"^ *[^ ]+ +NO +", rows[0]))
        self.assertTrue(re.match(r"^ *[^ ]+ +NO +", rows[1]))
        self.assertNotIn("Aims", out)            # ids only, never heading text

    def test_single_section_row_format_unchanged(self):
        out = _dry({"criteria": [_crit(section="1")]}, SECTIONS)
        row = [l for l in out.splitlines() if "(/10)" in l][0]
        self.assertEqual(row, "       1    yes       3       13  C (/10)")

    def test_dry_run_truncated_row(self):
        cfg = {"criteria": [_crit(sections=["1", "2"])]}
        out = _dry(cfg, SPLIT, max_section_chars=1000)
        rows = [l for l in out.splitlines() if "(/10)" in l]
        self.assertNotIn("TRUNCATED", rows[0])
        self.assertTrue(rows[1].endswith("[2/2]  ⚠ TRUNCATED"), rows[1])

    def test_dry_run_counts_calls(self):
        cfg = {"criteria": [_crit(name="One", section="1"),
                            _crit(name="Many", sections=["1", "2", "9"])]}
        out = _dry(cfg, SPLIT)
        n = sum(1 for c in cfg["criteria"]
                for b in pr.section_batches(c, SPLIT, "full", 14000) if b["found"])
        self.assertEqual(n, 3)                   # the missing section makes no call
        self.assertIn(f"Model calls per model: {n}\n", out)
        self.assertIn("  Many: 3 sections in 2 calls\n", out)
        self.assertNotIn("One: ", out)
        self.assertLess(out.index("Model calls"), out.index("Keyword coverage"))

    def test_unread_accounts_for_lists(self):
        cfg = {"criteria": [_crit(sections=["4.1", "4.2"])]}
        out = _dry(cfg, SECTIONS)
        unread = [l for l in out.splitlines() if l.startswith("Sections no criterion")]
        self.assertEqual(len(unread), 1)
        self.assertNotIn("4.1", unread[0])
        self.assertNotIn("4.2", unread[0])
        self.assertIn("'1'", unread[0])


class TestAttachmentBased(unittest.TestCase):
    def _md(self, flag):
        crit = {"section": "1.1", "name": "Background", "max": 5,
                "look_for": "x", "group": "G"}
        if flag:
            crit["attachment_based"] = True
        cfg = {"name": "T", "total_points": 5, "criteria": [crit],
               "section_groups": {"1": "G"}, "section_totals": {"G": 5}}
        res = {"m1": [{"awarded": 1, "max": 5, "strengths": [], "gaps": ["g"]}],
               "m2": [{"awarded": 1, "max": 5, "strengths": [], "gaps": ["g"]}]}
        return pr.build_combined(cfg, ["m1", "m2"], res, 100.0, [], [])

    def test_attachment_based_flag_in_combined(self):
        self.assertIn("Background (attachment-based) |", self._md(True))
        self.assertNotIn("attachment-based", self._md(False))

    def test_check_rejects_non_boolean(self):
        import draft_config as dc
        crit = {"id": "x", "name": "N", "max": 5, "look_for": "l", "section": "1",
                "group": "G", "attachment_based": "yes"}
        errors, _ = dc._check({"criteria": [crit], "models": ["a", "b"]}, True)
        self.assertTrue(any("attachment_based" in e for e in errors))
        crit["attachment_based"] = True
        errors, _ = dc._check({"criteria": [crit], "models": ["a", "b"]}, True)
        self.assertFalse(any("attachment_based" in e for e in errors))


class TestUnparsedInReports(unittest.TestCase):
    def test_per_model_report_shows_justifications_and_unparsed(self):
        res, report = _review(_crit(sections=["1", "2"]), {"AAA": 6, "BBB": None},
                              sections=SPLIT)
        self.assertIn("- §2: -/10 (unparsed, not counted)", report)
        self.assertNotIn("§2: 0/10", report)
        self.assertIn("j AAA", report)                    # per-section justification
        self.assertIn("1 of 2 sections unparsed", report)
        self.assertEqual(res["unparsed_sections"], [1, 2])

    def test_per_model_report_justification_when_parsed(self):
        _, report = _review(_crit(sections=["1", "2"]), {"AAA": 6, "BBB": 4},
                            sections=SPLIT)
        self.assertIn("j AAA", report)
        self.assertIn("j BBB", report)
        self.assertNotIn("unparsed", report)

    def _combined(self, ra, rb):
        crit = _crit(name="Merit", sections=["1", "2"])
        cfg = {"name": "T", "total_points": 10, "criteria": [crit],
               "section_totals": {"G": 10}}
        return pr.build_combined(cfg, ["m1", "m2"], {"m1": [ra], "m2": [rb]},
                                 100.0, [], [])

    def test_combined_marks_unparsed_sections(self):
        crit = _crit(sections=["1", "2"])
        parsed = {"awarded": 6, "ids": ["1"], "weight": 1.0, "missing": False}
        bad = {"awarded": 0, "ids": ["2"], "weight": 1.0, "missing": False,
               "unparsed": True}
        ra = pr.combine_parts(crit, [parsed, bad])
        rb = pr.combine_parts(crit, [parsed, dict(bad, unparsed=False, awarded=4)])
        md = self._combined(ra, rb)
        row = [l for l in md.splitlines() if l.startswith("| Merit")][0]
        self.assertIn("(1 of 2 sections unparsed", row)
        self.assertIn("m1", row)
        self.assertNotIn("m2", row)
        md = self._combined(rb, rb)
        self.assertNotIn("unparsed", md)


class TestLoneBatchBody(unittest.TestCase):
    def test_lone_section_that_just_fits_is_not_cut(self):
        body = "Z" * 99 + "!"                 # exactly the cap
        secs = {"1": {"title": "1 Long title", "body": body},
                "2": {"title": "2 Plan", "body": "BBB" + "q" * 50}}
        crit = _crit(sections=["1", "2"])
        batches = pr.section_batches(crit, secs, "full", 100)
        self.assertEqual([b["ids"] for b in batches], [["1"], ["2"]])
        self.assertEqual(batches[0]["body"], body)
        self.assertEqual(batches[0]["title"], "1 Long title")
        seen = []
        pr.review_with_model("m", {"criteria": [crit], "max_section_chars": 100},
                             secs, "full", chat_fn=_scores_by_text({"ZZZ": 5, "BBB": 5}, seen))
        self.assertEqual(len(seen), 2)
        self.assertTrue(seen[0].endswith("PROPOSAL SECTION — 1 Long title:\n" + body))
        out = _dry({"criteria": [crit]}, secs, max_section_chars=100)
        self.assertNotIn("TRUNCATED", out)


class TestSectionErrorsMore(unittest.TestCase):
    def test_null_section_rejected(self):
        errs = config_loader.section_errors({"section": None}, "C")
        self.assertEqual(len(errs), 1)
        self.assertIn("section is empty", errs[0])
        self.assertEqual(config_loader.section_errors({"section": "*"}, "C"), [])

    def test_unquoted_ids_in_sections(self):
        E = config_loader.section_errors
        for secs in ([4.10, 4.2], {4.1: 1, "4.2": 1}, [1, "2"]):
            errs = E({"sections": secs, "group": "G"}, "C")
            self.assertTrue(any("quote" in e for e in errs), (secs, errs))
        self.assertEqual(E({"sections": ["4.10", "4.2"], "group": "G"}, "C"), [])

    def test_non_finite_weights_rejected(self):
        for w in (float("nan"), float("inf")):
            errs = config_loader.section_errors(
                {"sections": {"1": w, "2": 1}, "group": "G"}, "C")
            self.assertTrue(errs, w)


class TestUnscoredSections(unittest.TestCase):
    def run_dry(self, cfg):
        import contextlib, io
        from proposal_reviewer import dry_run, parse_sections
        text = "# 1 Aims\naims text\n# 8 Biographical sketches\nbios\n# 9 References\nrefs\n"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            dry_run(cfg, parse_sections(text), text)
        return buf.getvalue()

    def cfg(self, **kw):
        c = {"name": "T", "criteria": [{"section": "1", "name": "Aims", "max": 10,
                                        "look_for": "x"}]}
        c.update(kw)
        return c

    def test_unscored_sections_are_not_listed_as_unread(self):
        out = self.run_dry(self.cfg(unscored_sections=["8", "9"]))
        self.assertNotIn("Sections no criterion reads", out)
        self.assertIn("Sections marked unscored: ['8', '9']", out)

    def test_other_unread_sections_are_still_listed(self):
        out = self.run_dry(self.cfg(unscored_sections=["9"]))
        self.assertIn("Sections no criterion reads: ['8']", out)

    def test_unscored_sections_must_be_a_list_of_strings(self):
        import config_loader
        with self.assertRaises(config_loader.ConfigError):
            config_loader.check_unscored(self.cfg(unscored_sections=[8]))
        with self.assertRaises(config_loader.ConfigError):
            config_loader.check_unscored(self.cfg(unscored_sections="8"))
        config_loader.check_unscored(self.cfg(unscored_sections=["8"]))


if __name__ == "__main__":
    unittest.main()
