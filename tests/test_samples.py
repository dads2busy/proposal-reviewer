"""`samples`: each slot scores every criterion N times and reports the mean."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import proposal_reviewer as pr

SECTIONS = {"1": {"title": "1 Aims", "body": "AAA aims text"}}


def _crit(**kw):
    c = {"name": "C", "max": 10, "look_for": "lf", "group": "G", "section": "1"}
    c.update(kw)
    return c


def _sequence(replies, calls=None):
    """A fake chat_fn answering each call with the next reply: an int is a score
    (with a gap naming it), None is unparseable output."""
    # An unreadable reply is retried, so None stands for every attempt of a sample.
    expanded = []
    for r in replies:
        expanded += [None] * pr.MAX_JSON_ATTEMPTS if r is None else [r]
    it = iter(expanded)

    def fake(model, system, user, timeout=900, **kw):
        if calls is not None:
            calls.append(user)
        r = next(it)
        if r is None:
            return "not json"
        return json.dumps({"awarded": r, "max": 10, "strengths": ["s"],
                           "gaps": [f"gap {r}", "shared gap"], "justification": f"j{r}"})
    return fake


def _review(crit, replies, samples, calls=None, sections=SECTIONS):
    res, report = pr.review_with_model("m", {"criteria": [crit]}, sections, "full",
                                       chat_fn=_sequence(replies, calls), samples=samples)
    return res[0], report


class TestSamplesPerSlot(unittest.TestCase):
    def test_one_sample_is_unchanged(self):
        calls = []
        res, _ = _review(_crit(), [7], 1, calls)
        self.assertEqual(len(calls), 1)
        self.assertEqual(res["awarded"], 7)
        self.assertIsInstance(res["awarded"], int)
        self.assertNotIn("sample_scores", res)
        self.assertEqual(res["justification"], "j7")

    def test_mean_of_samples(self):
        calls = []
        res, report = _review(_crit(), [6, 9], 2, calls)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(res["awarded"], 7.5)
        self.assertEqual(res["sample_scores"], [6, 9])
        self.assertIn("7.5/10", report)
        self.assertIn("6, 9", report)

    def test_mean_is_rounded_to_one_decimal(self):
        res, _ = _review(_crit(), [6, 6, 7], 3)
        self.assertEqual(res["awarded"], 6.3)

    def test_gaps_from_every_sample_without_repeats(self):
        res, _ = _review(_crit(), [6, 9], 2)
        self.assertEqual(res["gaps"], ["gap 6", "shared gap", "gap 9"])
        self.assertEqual(res["strengths"], ["s"])

    def test_unparsed_sample_drops_out_of_the_mean(self):
        res, _ = _review(_crit(), [None, 8, 6], 3)
        self.assertEqual(res["awarded"], 7.0)
        self.assertEqual(res["sample_scores"], [None, 8, 6])

    def test_all_samples_unparsed_scores_zero(self):
        res, _ = _review(_crit(), [None, None], 2)
        self.assertEqual(res["awarded"], 0)
        self.assertIn("UNPARSED", res["justification"])

    def test_missing_section_makes_no_calls(self):
        calls = []
        res, report = _review(_crit(section="9"), [], 2, calls)
        self.assertEqual(calls, [])
        self.assertEqual(res["awarded"], 0)
        self.assertIn("SECTION MISSING", report)
        self.assertTrue(pr.is_missing_result(res))


def _result(awarded, samples=None, mx=10):
    r = {"awarded": awarded, "max": mx, "strengths": ["s"], "gaps": ["g"],
         "justification": "j"}
    if samples:
        r["sample_scores"] = samples
    return r


class TestCombinedWithSamples(unittest.TestCase):
    CFG = {"criteria": [_crit(name="C1"), _crit(name="C2")], "total_points": 20}

    def combined(self, ra, rb, single=False):
        return pr.build_combined(self.CFG, ["A", "B"], {"A": ra, "B": rb}, 100.0, [], [],
                                 single_family=single)

    def test_whole_number_scores_print_as_before(self):
        md = self.combined([_result(7), _result(4)], [_result(6), _result(5)])
        self.assertIn("| C1 | 10 | 7 | 6 |", md)
        self.assertIn("**11/20**", md)

    def test_means_show_one_decimal_and_their_range(self):
        md = self.combined([_result(7.5, [6, 9]), _result(4.0, [4, 4])],
                           [_result(6.5, [6, 7]), _result(5.0, [5, 5])])
        self.assertIn("| C1 | 10 | 7.5 (6–9) | 6.5 (6–7) |", md)
        self.assertIn("| C2 | 10 | 4.0 (4–4) | 5.0 (5–5) |", md)
        self.assertIn("**11.5/20**", md)
        self.assertIn("**11.5/20**", md.split("## 2.")[0])
        self.assertIn("A 7.5/10, B 6.5/10", md)

    def test_range_skips_unparsed_samples(self):
        md = self.combined([_result(7.0, [None, 8, 6]), _result(4)],
                           [_result(6), _result(5)])
        self.assertIn("| C1 | 10 | 7.0 (6–8) | 6 |", md)

    def test_report_says_how_many_samples(self):
        md = self.combined([_result(7.5, [6, 9]), _result(4.0, [4, 4])],
                           [_result(6.5, [6, 7]), _result(5.0, [5, 5])])
        self.assertIn("2 samples", md)
        self.assertIn("mean", md)

    def test_digest_carries_means(self):
        d = pr.build_recommendation_digest(self.CFG, ["A", "B"],
                                           {"A": [_result(7.5, [6, 9]), _result(10)],
                                            "B": [_result(6.5, [6, 7]), _result(10)]})
        self.assertEqual(len(d), 1)
        self.assertEqual(d[0]["points_at_stake"], 6.0)


class TestSamplesSetting(unittest.TestCase):
    def test_default_is_two(self):
        self.assertEqual(pr.resolve_samples(None, {}), pr.DEFAULT_SAMPLES)
        self.assertEqual(pr.DEFAULT_SAMPLES, 2)

    def test_config_then_command_line(self):
        self.assertEqual(pr.resolve_samples(None, {"samples": 2}), 2)
        self.assertEqual(pr.resolve_samples(3, {"samples": 2}), 3)

    def test_bad_values_are_refused(self):
        for bad in (0, -1, "2", 2.5, True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pr.resolve_samples(None, {"samples": bad})
        with self.assertRaises(ValueError):
            pr.resolve_samples(0, {})



class TestDryRunCountsSamples(unittest.TestCase):
    def run_dry(self, cfg):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            pr.dry_run(cfg, SECTIONS, "full")
        return out.getvalue()

    def test_one_sample_line_is_unchanged(self):
        out = self.run_dry({"criteria": [_crit()]})
        self.assertIn("Model calls per model: 1\n", out)

    def test_samples_multiply_the_calls(self):
        out = self.run_dry({"criteria": [_crit(), _crit(name="D")], "samples": 2})
        self.assertIn("Model calls per model: 2 per sample, 4 in all (2 samples)\n", out)



class TestScoringScale(unittest.TestCase):
    """The scoring prompt gives every model the same scale, so two models'
    scores mean the same thing (Kimi and qwen differed by 34.5 of 104 on the
    practice proposal when each made up its own)."""

    def prompt(self):
        return pr.SYSTEM_TEMPLATE.format(role="a reviewer")

    def test_scale_has_every_band(self):
        p = self.prompt()
        for band in ("full points", "three quarters", "half", "a quarter", "0 when"):
            self.assertIn(band, p)

    def test_no_push_to_be_critical(self):
        self.assertNotIn("critical", self.prompt())

    def test_still_grounded_and_names_gaps(self):
        p = self.prompt()
        self.assertIn("grounded only in the provided text", p)
        self.assertIn("gap", p)
        self.assertIn('"awarded": <int>', p)


if __name__ == "__main__":
    unittest.main()
