"""Tests for the sponsor bases under configs/agencies/.

Each base adds a row to BASES (its path and short excerpts of real solicitations)
and four test methods that call the helpers below. The excerpts are under 200
characters; agency documents themselves are never committed.
"""
import unittest

import yaml

import config_loader as cl
import draft_config as dc

NSF_CONFIRM = ("All NSF proposals are evaluated through use of the two National "
               "Science Board approved merit review criteria.")

BASES = {
    "nsf": {
        "path": "agencies/nsf.yaml",
        "label": "NSF",
        "detected": [
            "Program Solicitation NSF 25-545\nNSF STEM K-12 (STEM K-12)\n"
            "National Science Foundation\n\n" + NSF_CONFIRM,
            "Program Solicitation NSF 25-515\nSecurity, Privacy, and Trust in "
            "Cyberspace (NSF SaTC)\n\n" + NSF_CONFIRM,
        ],
        # Proposed by the opening lines but lacking the confirming citation.
        "unconfirmed": [
            "Program Solicitation NSF 25-545\nNSF STEM K-12 (STEM K-12)\n"
            "National Science Foundation\n\nProposals are due in December.",
        ],
    },
}

# Opening lines of the sponsors this repo's own configs target, plus two that
# later bases cover. No base may claim another sponsor's solicitation.
OTHER_SPONSORS = [
    "Notice of Funding Opportunity RFA-CA-26-001\nNational Institutes of Health\n"
    "Research Project Grant (R01). Significance, Investigator(s), Innovation, "
    "Approach, Environment.",
    "Department of Energy, Office of Science\nFunding Opportunity Announcement "
    "DE-FOA-0003500\nMerit review under 10 CFR 605.10.",
    "Genesis Mission, Request for Applications 16A\nU.S. Department of Energy",
    "CDC-RFA-IP-26-0102 Notice of Funding Opportunity\nCenters for Disease "
    "Control and Prevention",
    "Advanced Research Projects Agency for Health\nInnovative Solutions Opening "
    "ARPA-H-SOL-26-01",
]


def load_base(key):
    return cl.load_raw(cl.CONFIGS_DIR / BASES[key]["path"])


def check_passes(testcase, key):
    errors, _ = dc.check_base(load_base(key))
    testcase.assertEqual(errors, [])


def merged_passes(testcase, key, child_extra=None):
    child = {"extends": BASES[key]["path"], "name": f"Minimal {key} child"}
    child.update(child_extra or {})
    merged = cl.merge_configs(load_base(key), child)
    errors, _ = dc.check_config(merged)
    testcase.assertEqual(errors, [])


def detected(testcase, key):
    for text in BASES[key]["detected"]:
        testcase.assertLess(len(text), 200)
        base, reason = dc.detect_sponsor(text)
        testcase.assertEqual(base, BASES[key]["path"], reason)


def not_detected_without_confirm(testcase, key):
    for text in BASES[key]["unconfirmed"]:
        testcase.assertLess(len(text), 200)
        base, reason = dc.detect_sponsor(text)
        testcase.assertIsNone(base)
        testcase.assertIn(BASES[key]["label"], reason)


def no_other_base_claims(testcase, key):
    """The fixtures of `key` are claimed by no other row, and `key` claims
    none of the other sponsors' text."""
    others = [r for r in dc.SPONSORS if r["base"] != BASES[key]["path"]]
    for text in BASES[key]["detected"] + BASES[key]["unconfirmed"]:
        base, _ = dc.detect_sponsor(text, others)
        testcase.assertIsNone(base)
    mine = [r for r in dc.SPONSORS if r["base"] == BASES[key]["path"]]
    for other_key, spec in BASES.items():
        if other_key != key:
            for text in spec["detected"]:
                testcase.assertIsNone(dc.detect_sponsor(text, mine)[0])
    for text in OTHER_SPONSORS:
        testcase.assertIsNone(dc.detect_sponsor(text, mine)[0], text)


class TestAllBases(unittest.TestCase):
    def test_every_base_has_a_sponsor_row_and_a_loadable_file(self):
        for key, spec in BASES.items():
            self.assertEqual(
                [r["base"] for r in dc.SPONSORS].count(spec["path"]), 1, key)
            self.assertIsInstance(load_base(key), dict)

    def test_base_ids_use_their_prefix_and_trace_fields(self):
        for key in BASES:
            for c in load_base(key).get("criteria") or []:
                self.assertTrue(c["id"].startswith(f"{key}."), c["id"])
                self.assertIn(c["points_basis"], dc.POINTS_BASES)
                self.assertTrue(c.get("source"))


class TestNsf(unittest.TestCase):
    def test_nsf_passes_check_base(self):
        check_passes(self, "nsf")

    def test_nsf_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "nsf")

    def test_nsf_detected(self):
        detected(self, "nsf")

    def test_nsf_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "nsf")

    def test_no_other_base_claims_nsf_fixtures(self):
        no_other_base_claims(self, "nsf")

    def test_nsf_weights_are_ours_and_both_criteria_equal(self):
        cfg = load_base("nsf")
        totals = {}
        for c in cfg["criteria"]:
            self.assertEqual(c["points_basis"], "ours")
            totals[c["group"]] = totals.get(c["group"], 0) + c["max"]
        self.assertEqual(sorted(totals.values()), [50, 50])
        self.assertEqual(cfg["section_totals"], totals)

    def test_nsf_criterion_sections_have_heading_patterns_or_are_whole(self):
        cfg = load_base("nsf")
        ids = {h["id"] for h in cfg["heading_patterns"]}
        for c in cfg["criteria"]:
            self.assertTrue(c["section"] == "*" or c["section"] in ids, c["id"])

    def test_nsf_broader_impacts_heading_pattern(self):
        import re
        cfg = load_base("nsf")
        pat = next(h["pattern"] for h in cfg["heading_patterns"] if h["id"] == "nsf.bi")
        self.assertTrue(re.search(pat, "## Broader Impacts"))
        self.assertTrue(re.search(pat, "**Broader Impacts**"))
        self.assertFalse(re.search(pat, "Broader Impacts. We will train"))
        self.assertFalse(re.search(pat, "The Broader Impacts of this work"))

    def test_nsf_bi_section_resolves_past_numbered_headings(self):
        import proposal_reviewer as pr
        cfg = cl.resolve_extends({"extends": BASES["nsf"]["path"], "name": "x"})
        md = ("# 1 Introduction\nIntro text.\n\n# 2 Approach\nApproach text.\n\n"
              "## Broader Impacts\nWe will train teachers.\n\n"
              "## Results from Prior NSF Support\nPrior award text.\n\n"
              "# References Cited\nRef.\n")
        sections = pr.parse_sections(md, cfg["heading_patterns"])
        bi = [c for c in cfg["criteria"] if c["id"].startswith("nsf.bi-")]
        self.assertEqual(len(bi), 5)
        for c in bi:
            body, title = pr.get_body(sections, md, c["section"])
            self.assertIn("train teachers", body)
            self.assertNotIn("Approach text", body)
            self.assertNotIn("Prior award text", body)
        self.assertIn("Approach text", sections["2"]["body"])
        self.assertIn("Prior award text", sections["nsf.prior"]["body"])


if __name__ == "__main__":
    unittest.main()
