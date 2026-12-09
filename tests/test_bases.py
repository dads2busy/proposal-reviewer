"""Tests for the sponsor bases under configs/agencies/.

Each base adds a row to BASES (its path and short excerpts of real solicitations)
and four test methods that call the helpers below. The excerpts are under 200
characters; agency documents themselves are never committed.
"""
import contextlib
import io
import re
import unittest

import yaml

import config_loader as cl
import draft_config as dc
import proposal_reviewer as pr

NSF_CONFIRM = ("All NSF proposals are evaluated through use of the two National "
               "Science Board approved merit review criteria.")

NIH_FRAMEWORK = ("Factor 1. Importance of the Research (Significance and "
                 "Innovation)")

DOE_CONFIRM = ("10 CFR 605.10 (d), the Office of Science Financial Assistance Rule\n"
               "Appropriateness of the Proposed Method or Approach")

CDMRP_CONFIRM = "CDMRP\n6.2.2. Peer Review Criteria"

SIMONS_CONFIRM = "Simons Foundation\nRequest for Applications\nSimons Award Manager (SAM)"

SLOAN_CONFIRM = ("Alfred P. Sloan Foundation Grant Application Guidelines for "
                 "Research Projects\nProposal Narrative")

RWJF_CONFIRM = "Call for Proposals\nRWJF\nEligibility & Selection Criteria"

GATES_CONFIRM = "Grand Challenges\nRules & Guidelines\nGates Foundation"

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
    "nih": {
        "path": "agencies/nih-research.yaml",
        "label": "NIH",
        "detected": [
            "PA-25-301: NIH Research Project Grant (Parent R01 Clinical Trial Not "
            "Allowed)\nNational Institutes of Health\nActivity Code R01\n"
            + NIH_FRAMEWORK,
            "PA-25-304: NIH Exploratory/Developmental Research Project Grant "
            "(Parent R21)\nNational Institutes of Health\nActivity Code R21\n"
            + NIH_FRAMEWORK,
            "RFA-CA-25-001: Innovative Molecular and Cellular Analysis "
            "Technologies (R61)\nNational Institutes of Health\nActivity Code "
            "R61\n" + NIH_FRAMEWORK,
        ],
        # Proposed by the NOFO number or agency name, not confirmed.
        "unconfirmed": [
            # Real K99/R00 NOFO: the R01 appears only in prose, and no
            # Importance of the Research factor.
            "PAR-25-333: NIDCR Dual Degree Dentist Scientist Pathway to "
            "Independence Award (K99/R00)\nNational Institutes of Health\n"
            "Activity Code K99 / R00",
            # Synthetic: the review factor is present, the activity code is not
            # an R-series research code, so the activity code alone must refuse.
            "PA-25-422: Individual Predoctoral Fellowship (Parent F31)\n"
            "National Institutes of Health\nActivity Code F31\n" + NIH_FRAMEWORK,
            "PAR-25-999: Institutional Research Training Grant\nNational "
            "Institutes of Health\nActivity Code T32\n" + NIH_FRAMEWORK,
            "RFA-XX-26-001: Center Grant\nNational Institutes of Health\n"
            "Activity Code P50\n" + NIH_FRAMEWORK,
            "PA-25-301: NIH Research Project Grant (Parent R01)\nNational "
            "Institutes of Health\nActivity Code R01\nSignificance, Investigator(s), "
            "Innovation, Approach, Environment.",
        ],
    },
    "doe": {
        "path": "agencies/doe-science.yaml",
        "label": "DOE Office of Science",
        "detected": [
            "DE-FOA-0003600: Office of Science\n"
            "U.S. Department of Energy\n" + DOE_CONFIRM,
            "DE-FOA-0003602: Early Career Research Program\nU.S. Department "
            "of Energy\n" + DOE_CONFIRM,
        ],
        "unconfirmed": [
            # Real 16A RFA: Office of Science named, 10 CFR 605 listed only as a
            # governing regulation.
            "DE-FOA-0003612: The Genesis Mission\nU.S. Department of Energy, Office "
            "of Science\nOffice of Science Financial Assistance Program Rule, "
            "codified at 10 C.F.R. § 605 (2014).",
            # Real Genesis RFA, Focus Area C review pages: Office of Science and
            # 605.10(d) are both named, but the criteria are the RFA's own.
            "DE-FOA-0003612\nOffice of Science\n1. Scientific and/or "
            "Technical Merit and Impact\n2. Technical Approach, Methods, and "
            "Feasibility\nevaluated based on the criteria codified at 10 C.F.R. "
            "§ 605.10(d).",
            # Not Office of Science: no 605.10(d) citation.
            "DE-FOA-0003500: Advanced Research Projects\nU.S. Department of Energy\n"
            "Applications are reviewed under the criteria in this announcement.",
        ],
    },
    "cdmrp": {
        "path": "agencies/dod-cdmrp.yaml",
        "label": "DoD CDMRP",
        "detected": [
            "Program Announcement for the Defense Health Agency\nPeer Reviewed "
            "Medical Research Program\nDiscovery Award\nFunding Opportunity Number: "
            "HT942526PRMRPDA\n" + CDMRP_CONFIRM,
            "Program Announcement for the Defense Health Agency\nDuchenne Muscular "
            "Dystrophy Research Program\nFunding Opportunity Number: "
            "HT942526DMDRPIDA\n" + CDMRP_CONFIRM,
        ],
        "unconfirmed": [
            # Proposed by the number, but no CDMRP or review-criteria heading.
            "Program Announcement for the Defense Health Agency\nFunding "
            "Opportunity Number: HT942526PRMRPDA\nApplications are due in July.",
            # DHA broad agency announcement, not a CDMRP program announcement.
            "HT9425-23-S-SOC1 BROAD AGENCY ANNOUNCEMENT (BAA) for Extramural "
            "Biomedical and Human Performance Research\nDefense Health Agency",
        ],
    },
    "gates": {
        "path": "agencies/gates.yaml",
        "label": "Gates Foundation",
        "detected": [
            "2026 Grand Challenges Annual Meeting Call-to-Action\n" + GATES_CONFIRM,
            "Innovations in Low-Cost and Simplified Pathogen Sequencing Workflows\n"
            "Grand Challenge\nRules & Guidelines\nGates Foundation global access "
            "requirements; Grand Challenges",
        ],
        "unconfirmed": [
            # Names the foundation and the program, but is not a call.
            "The Gates Foundation is part of the Grand Challenges partnership network. "
            "Visit the map of awarded grants.",
        ],
    },
    "simons": {
        "path": "agencies/simons.yaml",
        "label": "Simons Foundation",
        "detected": [
            "Simons Collaborations in Ecology and Evolution \u2013 2027 Request for "
            "Applications\n" + SIMONS_CONFIRM,
            "Scientific Software Research Faculty Award \u2013 2027\u20132028 Request "
            "for Applications\nSimons Foundation\nsubmitted via the Simon Award "
            "Manager (SAM)",
        ],
        "unconfirmed": [
            # Names the foundation and an RFA, but not the application portal.
            "Simons Foundation\nFellows-to-Faculty \u2013 2027 Request for "
            "Applications\nApplications are due in January.",
        ],
    },
    "sloan": {
        "path": "agencies/sloan.yaml",
        "label": "Alfred P. Sloan Foundation",
        "detected": [
            "Last modified 10/27/2025\n" + SLOAN_CONFIRM,
            "Alfred P. Sloan Foundation Grant Application Guidelines for "
            "Non-Research Projects\nElements of a Complete Grant Proposal\n"
            "Proposal Narrative",
        ],
        "unconfirmed": [
            # Names the foundation but is not the proposal guidelines.
            "Alfred P. Sloan Foundation\nThe Foundation does not accept or review "
            "unsolicited grant proposals.",
        ],
    },
    "rwjf": {
        "path": "agencies/rwjf.yaml",
        "label": "Robert Wood Johnson Foundation",
        "detected": [
            "Seeding Research, Networking, and Capacity Building at Minority-Serving "
            "Institutions\n2026 " + RWJF_CONFIRM,
            "Connecting Champions for Diversity, Equity, Inclusion, and Belonging\n"
            "Robert Wood Johnson Foundation\n" + RWJF_CONFIRM,
        ],
        "unconfirmed": [
            # Names the foundation but is not a call.
            "Robert Wood Johnson Foundation\nShop talk for researchers. This monthly "
            "newsletter covers research news and opportunities.",
            # A call with no selection criteria section.
            "RWJF Call for Proposals\nKey Dates & Deadlines\nTotal Awards",
        ],
    },
}

# Opening lines of the sponsors this repo's own configs target, plus two that
# later bases cover. No base may claim another sponsor's solicitation.
OTHER_SPONSORS = [
    "Notice of Funding Opportunity RFA-CA-26-001\nNational Institutes of Health\n"
    "Research Project Grant (R01). Significance, Investigator(s), Innovation, "
    "Approach, Environment.",  # the pre-2025 criteria: the NIH base must not claim it
    "Department of Energy, Office of Science\nFunding Opportunity Announcement "
    "DE-FOA-0003500\nMerit review under 10 CFR 605.10.",
    "Genesis Mission, Request for Applications 16A\nU.S. Department of Energy",
    "CDC-RFA-IP-26-0102 Notice of Funding Opportunity\nCenters for Disease "
    "Control and Prevention",
    "Advanced Research Projects Agency for Health\nInnovative Solutions Opening "
    "ARPA-H-SOL-26-01",
    # Another DoD research office: not a CDMRP announcement.
    "W911NF-22-S-0011 Tactical Behaviors for Autonomous Maneuver\nArmy Research "
    "Office, Department of Defense\nBroad Agency Announcement",
    # A federal solicitation that mentions a foundation as a partner, in passing.
    "Program Solicitation NSF 26-501\nNational Science Foundation\nProjects may "
    "complement work funded by the Gates Foundation and Grand Challenges Canada.",
    "Notice of Funding Opportunity PA-26-101\nNational Institutes of Health\nA Simons "
    "Foundation request for applications funds related autism work.",
    "Program Solicitation NSF 26-503\nNational Science Foundation\nProposers may "
    "also seek support from the Alfred P. Sloan Foundation for related work.",
    "Notice of Funding Opportunity PA-26-102\nNational Institutes of Health\nApplicants "
    "may also answer a Robert Wood Johnson Foundation Call for Proposals.",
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
        self.assertTrue(re.search(pat, "4. Broader Impacts"))
        self.assertTrue(re.search(pat, "## 4. Broader Impacts"))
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


class TestNih(unittest.TestCase):
    def test_nih_passes_check_base(self):
        check_passes(self, "nih")

    def test_nih_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "nih")

    def test_nih_detected(self):
        detected(self, "nih")

    def test_nih_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "nih")

    def test_no_other_base_claims_nih_fixtures(self):
        no_other_base_claims(self, "nih")

    def test_nih_weights_are_ours_and_factor_3_is_small(self):
        cfg = load_base("nih")
        totals = {}
        for c in cfg["criteria"]:
            self.assertEqual(c["points_basis"], "ours")
            totals[c["group"]] = totals.get(c["group"], 0) + c["max"]
        self.assertEqual(cfg["section_totals"], totals)
        self.assertEqual(sum(totals.values()), 100)
        f3 = [v for k, v in totals.items() if k.startswith("Factor 3")]
        self.assertEqual(len(f3), 1)
        self.assertLessEqual(f3[0], 10)
        self.assertEqual(len(totals), 3)

    def test_nih_criterion_sections_have_heading_patterns_or_are_whole(self):
        cfg = load_base("nih")
        ids = {h["id"] for h in cfg["heading_patterns"]}
        for c in cfg["criteria"]:
            for sid, _w in pr.criterion_sections(c):
                self.assertTrue(sid == "*" or sid in ids, c["id"])

    def test_nih_heading_patterns(self):
        import re
        cfg = load_base("nih")
        pats = {h["id"]: h["pattern"] for h in cfg["heading_patterns"]}
        for hid, good in (("nih.aims", ["## Specific Aims", "**Specific Aims**"]),
                          ("nih.significance", ["# Significance", "## A. Significance",
                                                "**1. Significance**"]),
                          ("nih.innovation", ["## Innovation", "B. Innovation"]),
                          ("nih.approach", ["## Approach", "# C. Approach"])):
            for line in good:
                self.assertTrue(re.search(pats[hid], line), (hid, line))
        self.assertFalse(re.search(pats["nih.approach"], "Approach. We will use"))
        self.assertFalse(re.search(pats["nih.significance"],
                                   "The significance of this work"))
        self.assertFalse(re.search(pats["nih.aims"], "Specific Aims 1 and 2 follow"))

    def test_nih_sections_resolve_past_numbered_headings(self):
        import proposal_reviewer as pr
        cfg = cl.resolve_extends({"extends": BASES["nih"]["path"], "name": "x"})
        md = ("# 1 Introduction\nIntro text.\n\n## Specific Aims\nAims text.\n\n"
              "# 2 Research Strategy\nStrategy lead-in.\n\n"
              "## Significance\nGap text.\n\n## Innovation\nNovel text.\n\n"
              "## Approach\nDesign text.\n\n### 3.1 Preliminary data\nPrelim.\n\n"
              "# 3 Team\nTeam text.\n\n# References\nRef.\n")
        sections = pr.parse_sections(md, cfg["heading_patterns"])
        want = {"nih.significance": ("Gap text", "Novel text"),
                "nih.innovation": ("Novel text", "Design text"),
                "nih.approach": ("Design text", "Gap text")}
        seen = set()
        for c, sid in [(c, sid) for c in cfg["criteria"]
                       for sid, _w in pr.criterion_sections(c)]:
            if sid == "*" or sid not in want:
                continue
            seen.add(sid)
            body, _ = pr.get_body(sections, md, sid)
            inside, outside = want[sid]
            self.assertIn(inside, body, c["id"])
            self.assertNotIn(outside, body, c["id"])
            self.assertNotIn("Aims text", body, c["id"])
        self.assertEqual(seen, set(want))


class TestDoe(unittest.TestCase):
    def test_doe_passes_check_base(self):
        check_passes(self, "doe")

    def test_doe_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "doe")

    def test_doe_detected(self):
        detected(self, "doe")

    def test_doe_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "doe")

    def test_no_other_base_claims_doe_fixtures(self):
        no_other_base_claims(self, "doe")

    def test_doe_weights_are_ours_in_descending_order_and_budget_omitted(self):
        cfg = load_base("doe")
        totals = {}
        for c in cfg["criteria"]:
            self.assertEqual(c["points_basis"], "ours")
            totals[c["group"]] = totals.get(c["group"], 0) + c["max"]
            self.assertNotIn("budget", c["name"].lower())
        self.assertEqual(cfg["section_totals"], totals)
        # 10 CFR 605.10(d) lists the criteria in descending order of importance.
        self.assertEqual(list(totals.values()), sorted(totals.values(), reverse=True))
        self.assertEqual(sum(totals.values()), 100)

    def test_doe_criterion_sections_have_heading_patterns_or_are_whole(self):
        cfg = load_base("doe")
        ids = {h["id"] for h in cfg["heading_patterns"]}
        for c in cfg["criteria"]:
            for sid, _w in pr.criterion_sections(c):
                self.assertTrue(sid == "*" or sid in ids, c["id"])

    def test_doe_heading_patterns(self):
        import re
        pats = {h["id"]: h["pattern"] for h in load_base("doe")["heading_patterns"]}
        for hid, good in (
                ("doe.background", ["## Background/Introduction", "# Introduction",
                                    "**A. Background / Introduction**"]),
                ("doe.objectives", ["## Project Objectives", "# Objectives"]),
                ("doe.progress", ["## Progress Report"]),
                ("doe.methods", ["## Proposed Research and Methods",
                                 "# 3. Research and Methods"]),
                ("doe.timetable", ["## Timetable of Activities"])):
            for line in good:
                self.assertTrue(re.search(pats[hid], line), (hid, line))
        self.assertFalse(re.search(pats["doe.methods"], "Research and Methods. We"))
        self.assertFalse(re.search(pats["doe.background"], "The background of this"))
        self.assertFalse(re.search(pats["doe.objectives"], "Objectives 1 and 2 follow"))

    def test_doe_sections_resolve_past_numbered_headings(self):
        import proposal_reviewer as pr
        cfg = cl.resolve_extends({"extends": BASES["doe"]["path"], "name": "x"})
        md = ("# 1 Overview\nOverview text.\n\n# 2 Narrative\nLead-in.\n\n"
              "## Background/Introduction\nLiterature text.\n\n"
              "## Project Objectives\nAims text.\n\n"
              "## Proposed Research and Methods\nDesign text.\n\n"
              "### 2.1 Task one\nTask text.\n\n"
              "## Timetable of Activities\nSchedule text.\n\n"
              "# 3 Team\nTeam text.\n\n# Appendix 1: Bibliography\nRef.\n")
        sections = pr.parse_sections(md, cfg["heading_patterns"])
        want = {"doe.background": ("Literature text", "Design text"),
                "doe.methods": ("Design text", "Literature text")}
        seen = set()
        for c, sid in [(c, sid) for c in cfg["criteria"]
                       for sid, _w in pr.criterion_sections(c)]:
            if sid == "*" or sid not in want:
                continue
            seen.add(sid)
            body, _ = pr.get_body(sections, md, sid)
            inside, outside = want[sid]
            self.assertIn(inside, body, c["id"])
            self.assertNotIn(outside, body, c["id"])
            self.assertNotIn("Schedule text", body, c["id"])
        self.assertEqual(seen, set(want))
        self.assertIn("Overview text", sections["1"]["body"])


class TestCdmrp(unittest.TestCase):
    CHILD = {"criteria": [{
        "section": "*", "group": "Impact", "name": "Impact", "max": 100,
        "look_for": "Impact on the field of study and patient care.",
    }]}

    def test_cdmrp_passes_check_base(self):
        check_passes(self, "cdmrp")

    def test_cdmrp_base_is_criteria_less(self):
        # Each award mechanism words and orders its criteria differently.
        self.assertFalse(load_base("cdmrp").get("criteria"))

    def test_cdmrp_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "cdmrp", self.CHILD)

    def test_cdmrp_detected(self):
        detected(self, "cdmrp")

    def test_cdmrp_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "cdmrp")

    def test_no_other_base_claims_cdmrp_fixtures(self):
        no_other_base_claims(self, "cdmrp")

    def test_cdmrp_ids_are_namespaced(self):
        for h in load_base("cdmrp")["heading_patterns"]:
            self.assertTrue(h["id"].startswith("cdmrp."), h["id"])

    def test_cdmrp_heading_patterns(self):
        import re
        pats = {h["id"]: h["pattern"] for h in load_base("cdmrp")["heading_patterns"]}
        for hid, good in (
                ("cdmrp.background", ["## Rationale", "# Background", "**Background**"]),
                ("cdmrp.hypothesis", ["## Hypothesis", "## Hypothesis or Objective",
                                      "## Hypothesis and Objective"]),
                ("cdmrp.aims", ["## Specific Aims", "**Specific Aims**"]),
                ("cdmrp.strategy", ["## Research Strategy and Feasibility",
                                    "# 3. Research Strategy and Feasibility"])):
            for line in good:
                self.assertTrue(re.search(pats[hid], line), (hid, line))
        self.assertFalse(re.search(pats["cdmrp.strategy"],
                                   "Research Strategy and Feasibility. We"))
        self.assertFalse(re.search(pats["cdmrp.background"], "The background of this"))
        self.assertFalse(re.search(pats["cdmrp.aims"], "Specific Aims 1 and 2 follow"))

    def test_cdmrp_sections_resolve_past_numbered_headings(self):
        import proposal_reviewer as pr
        cfg = cl.resolve_extends({"extends": BASES["cdmrp"]["path"], "name": "x",
                                  **self.CHILD})
        md = ("# 1 Overview\nOverview text.\n\n# 2 Narrative\nLead-in.\n\n"
              "## Background\nLiterature text.\n\n"
              "## Hypothesis or Objective\nHypothesis text.\n\n"
              "## Specific Aims\nAims text.\n\n"
              "## Research Strategy and Feasibility\nDesign text.\n\n"
              "### 2.1 Models\nModel text.\n\n"
              "# 3 Team\nTeam text.\n\n# References Cited\nRef.\n")
        sections = pr.parse_sections(md, cfg["heading_patterns"])
        want = {"cdmrp.background": ("Literature text", "Hypothesis text"),
                "cdmrp.hypothesis": ("Hypothesis text", "Aims text"),
                "cdmrp.aims": ("Aims text", "Design text"),
                "cdmrp.strategy": ("Design text", "Aims text")}
        for sid, (inside, outside) in want.items():
            body, _ = pr.get_body(sections, md, sid)
            self.assertIn(inside, body, sid)
            self.assertNotIn(outside, body, sid)
        self.assertIn("Overview text", sections["1"]["body"])


class TestGates(unittest.TestCase):
    CHILD = {"criteria": [{
        "section": "*", "group": "Merit", "name": "Technical merit", "max": 100,
        "look_for": "Technical merit and feasibility of the proposed work.",
    }]}

    def test_gates_passes_check_base(self):
        check_passes(self, "gates")

    def test_gates_base_is_criteria_less(self):
        # Each Grand Challenges call states its own review criteria.
        self.assertFalse(load_base("gates").get("criteria"))

    def test_gates_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "gates", self.CHILD)

    def test_gates_detected(self):
        detected(self, "gates")

    def test_gates_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "gates")

    def test_no_other_base_claims_gates_fixtures(self):
        no_other_base_claims(self, "gates")

    def test_federal_solicitation_mentioning_gates_in_passing_is_not_claimed(self):
        text = ("Notice of Funding Opportunity PA-26-100\nNational Institutes of "
                "Health\nActivity Code R01\nPartners include the Gates Foundation and "
                "Grand Challenges Canada.")
        self.assertLess(len(text), 200)
        mine = [r for r in dc.SPONSORS if r["base"] == BASES["gates"]["path"]]
        self.assertIsNone(dc.detect_sponsor(text, mine)[0])
        self.assertIsNone(dc.detect_sponsor(text)[0])

    def test_gates_ids_are_namespaced(self):
        for h in load_base("gates")["heading_patterns"]:
            self.assertTrue(h["id"].startswith("gates."), h["id"])

    def test_gates_heading_patterns(self):
        import re
        pats = {h["id"]: h["pattern"] for h in load_base("gates")["heading_patterns"]}
        for hid, good in (
                ("gates.introduction", ["## Introductory information",
                                        "**Introductory Information**"]),
                ("gates.proposal", ["# Proposal information", "## Proposal Information"]),
                ("gates.impact", ["## Path to impact", "# 3. Path to Impact"])):
            for line in good:
                self.assertTrue(re.search(pats[hid], line), (hid, line))
        self.assertFalse(re.search(pats["gates.impact"], "Our path to impact is clear."))
        self.assertFalse(re.search(pats["gates.proposal"], "Proposal information follows"))

    def test_gates_sections_resolve_past_numbered_headings(self):
        import proposal_reviewer as pr
        cfg = cl.resolve_extends({"extends": BASES["gates"]["path"], "name": "x",
                                  **self.CHILD})
        md = ("# 1 Overview\nOverview text.\n\n# 2 Proposal\nLead-in.\n\n"
              "## Introductory information\nProblem text.\n\n"
              "## Proposal information\nHypothesis text.\n\n"
              "### 2.1 Models\nModel text.\n\n"
              "## Path to impact\nImpact text.\n\n# 3 Team\nTeam text.\n")
        sections = pr.parse_sections(md, cfg["heading_patterns"])
        want = {"gates.introduction": ("Problem text", "Hypothesis text"),
                "gates.proposal": ("Hypothesis text", "Impact text"),
                "gates.impact": ("Impact text", "Hypothesis text")}
        for sid, (inside, outside) in want.items():
            body, _ = pr.get_body(sections, md, sid)
            self.assertIn(inside, body, sid)
            self.assertNotIn(outside, body, sid)
        self.assertIn("Overview text", sections["1"]["body"])


class TestSimons(unittest.TestCase):
    CHILD = {"criteria": [{
        "section": "*", "group": "Merit", "name": "Scientific vision", "max": 100,
        "look_for": "The importance and originality of the scientific vision.",
    }]}

    def test_simons_passes_check_base(self):
        check_passes(self, "simons")

    def test_simons_base_is_criteria_less(self):
        # The RFAs state no review criteria and no application outline.
        base = load_base("simons")
        self.assertFalse(base.get("criteria"))
        self.assertFalse(base.get("heading_patterns"))

    def test_simons_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "simons", self.CHILD)

    def test_simons_detected(self):
        detected(self, "simons")

    def test_simons_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "simons")

    def test_no_other_base_claims_simons_fixtures(self):
        no_other_base_claims(self, "simons")


class TestSloan(unittest.TestCase):
    CHILD = {"criteria": [{
        "section": "*", "group": "Merit", "name": "Importance", "max": 100,
        "look_for": "The importance of the research question.",
    }]}

    def test_sloan_passes_check_base(self):
        check_passes(self, "sloan")

    def test_sloan_base_is_criteria_less(self):
        # The guidelines state content requirements, not scored review criteria.
        self.assertFalse(load_base("sloan").get("criteria"))

    def test_sloan_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "sloan", self.CHILD)

    def test_sloan_detected(self):
        detected(self, "sloan")

    def test_sloan_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "sloan")

    def test_no_other_base_claims_sloan_fixtures(self):
        no_other_base_claims(self, "sloan")

    def test_sloan_ids_are_namespaced(self):
        for h in load_base("sloan")["heading_patterns"]:
            self.assertTrue(h["id"].startswith("sloan."), h["id"])

    def test_sloan_heading_patterns(self):
        import re
        pats = {h["id"]: h["pattern"] for h in load_base("sloan")["heading_patterns"]}
        for hid, good in (
                ("sloan.work_plan", ["## Work Plan", "# 5. Work plan", "**Work Plan**"]),
                ("sloan.engagement", ["## Participation & Engagement Plan",
                                      "# Participation and Engagement Plan"]),
                ("sloan.methods", ["# Empirical Research Methods",
                                   "## Appendix: Empirical Research Methods"]),
                ("sloan.products", ["# Information Products"])):
            for line in good:
                self.assertTrue(re.search(pats[hid], line), (hid, line))
        self.assertFalse(re.search(pats["sloan.work_plan"], "Work plan details follow"))
        self.assertFalse(re.search(pats["sloan.products"], "Information products are"))

    def test_sloan_sections_resolve_past_numbered_headings(self):
        import proposal_reviewer as pr
        cfg = cl.resolve_extends({"extends": BASES["sloan"]["path"], "name": "x",
                                  **self.CHILD})
        md = ("# 1 Overview\nOverview text.\n\n# 2 Narrative\nLead-in.\n\n"
              "## Work Plan\nSchedule text.\n\n"
              "### 2.1 Staffing\nStaff text.\n\n"
              "# Participation & Engagement Plan\nEngagement text.\n\n"
              "# Empirical Research Methods\nDesign text.\n\n"
              "# Information Products\nProducts text.\n")
        sections = pr.parse_sections(md, cfg["heading_patterns"])
        want = {"sloan.work_plan": ("Schedule text", "Engagement text"),
                "sloan.engagement": ("Engagement text", "Design text"),
                "sloan.methods": ("Design text", "Products text"),
                "sloan.products": ("Products text", "Design text")}
        for sid, (inside, outside) in want.items():
            body, _ = pr.get_body(sections, md, sid)
            self.assertIn(inside, body, sid)
            self.assertNotIn(outside, body, sid)
        self.assertIn("Overview text", sections["1"]["body"])


class TestRwjf(unittest.TestCase):
    CHILD = {"criteria": [{
        "section": "*", "group": "Merit", "name": "Fit to the call", "max": 100,
        "look_for": "How well the proposal responds to the purpose of the call.",
    }]}

    def test_rwjf_passes_check_base(self):
        check_passes(self, "rwjf")

    def test_rwjf_base_is_criteria_less(self):
        # Selection criteria change per call.
        base = load_base("rwjf")
        self.assertFalse(base.get("criteria"))
        self.assertFalse(base.get("heading_patterns"))

    def test_rwjf_merged_with_minimal_child_passes_check_config(self):
        merged_passes(self, "rwjf", self.CHILD)

    def test_rwjf_detected(self):
        detected(self, "rwjf")

    def test_rwjf_not_detected_without_confirm(self):
        not_detected_without_confirm(self, "rwjf")

    def test_no_other_base_claims_rwjf_fixtures(self):
        no_other_base_claims(self, "rwjf")

    def test_federal_solicitation_citing_a_foundation_call_is_not_claimed(self):
        # The NIH-style entry in OTHER_SPONSORS names the foundation and its call.
        mine = [r for r in dc.SPONSORS if r["base"] == BASES["rwjf"]["path"]]
        text = [t for t in OTHER_SPONSORS if "Robert Wood Johnson" in t][0]
        self.assertIsNone(dc.detect_sponsor(text, mine)[0])
        self.assertIsNone(dc.detect_sponsor(text)[0])


class TestEveryConfig(unittest.TestCase):
    def test_every_config_dry_runs(self):
        """Every config and base loads and dry-runs. The NSF and NIH bases run
        against their fictional proposals and must find every section untruncated;
        the rest run against the IGoR practice proposal and need only not raise."""
        examples = cl.CONFIGS_DIR.parent / "examples"
        fixtures = {
            "nsf.yaml": examples / "nsf-practice" / "proposal.md",
            "nih-research.yaml": examples / "nih-practice" / "proposal.md",
        }
        default = examples / "igor-practice" / "proposal.md"
        paths = sorted(cl.CONFIGS_DIR.glob("*.yaml")) + sorted(
            (cl.CONFIGS_DIR / "agencies").glob("*.yaml"))
        self.assertGreater(len(paths), 10)
        for path in paths:
            with self.subTest(config=path.name):
                cfg = cl.load_config(path)
                if not cfg.get("criteria"):
                    # A criteria-less base runs only under a child that adds the
                    # solicitation's criteria; dry-run it under a minimal one.
                    cfg = cl.resolve_extends({
                        "extends": f"agencies/{path.name}",
                        "name": f"Minimal {path.stem} child",
                        "criteria": [{"id": "x.whole", "section": "*", "max": 10,
                                      "name": "Whole document", "look_for": "Any."}]})
                fixture = fixtures.get(path.name) if path.parent.name == "agencies" else None
                whole = pr.extract_text(fixture or default)
                text = pr.cut_at_stop_marker(whole, cfg.get("stop_marker"))
                sections = pr.parse_sections(text, cfg.get("heading_patterns"))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    pr.dry_run(cfg, sections, text, keyword_text=whole)
                if fixture:
                    rows = out.getvalue().splitlines()
                    self.assertFalse([r for r in rows if re.match(r"^ *[^ ]+ +NO +", r)],
                                     out.getvalue())
                    self.assertNotIn("TRUNCATED", out.getvalue())
                    self.assertTrue([r for r in rows if re.match(r"^ *[^ ]+ +yes +", r)])

    def test_igor_practice_versions_dry_run_clean(self):
        """The IGoR practice proposal and its revision both find every section of
        arpa-h-igor.yaml untruncated, so their reviews can be compared."""
        cfg = cl.load_config(cl.CONFIGS_DIR / "arpa-h-igor.yaml")
        kit = cl.CONFIGS_DIR.parent / "examples" / "igor-practice"
        for name in ("proposal.md", "proposal-revised.md"):
            with self.subTest(proposal=name):
                whole = pr.extract_text(kit / name)
                text = pr.cut_at_stop_marker(whole, cfg.get("stop_marker"))
                sections = pr.parse_sections(text, cfg.get("heading_patterns"))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    pr.dry_run(cfg, sections, text, keyword_text=whole)
                rows = out.getvalue().splitlines()
                self.assertFalse([r for r in rows if re.match(r"^ *[^ ]+ +NO +", r)])
                self.assertNotIn("TRUNCATED", out.getvalue())



class TestAttachmentMappings(unittest.TestCase):
    def _crits(self, path):
        raw = cl.load_raw(cl.CONFIGS_DIR / path)
        return {c["id"]: c for c in raw["criteria"]}

    def test_nih_factor3_mapped(self):
        crits = self._crits("agencies/nih-research.yaml")
        for cid in ("nih.investigators", "nih.environment"):
            self.assertEqual(crits[cid]["sections"], ["nih.approach"])
            self.assertIs(crits[cid]["attachment_based"], True)
            self.assertNotIn("section", crits[cid])
        self.assertFalse([c for c in crits.values() if c.get("section") == "*"])

    def test_doe_attachment_criteria_mapped(self):
        crits = self._crits("agencies/doe-science.yaml")
        for cid in ("doe.personnel", "doe.resources"):
            self.assertEqual(crits[cid]["sections"], ["doe.methods", "doe.timetable"])
            self.assertIs(crits[cid]["attachment_based"], True)
        for cid in ("doe.merit-innovation", "doe.merit-likelihood"):
            self.assertEqual(crits[cid]["sections"],
                             ["doe.background", "doe.objectives", "doe.methods"])
        self.assertFalse([c for c in crits.values() if c.get("section") == "*"])
        self.assertFalse([c for c in crits.values() if "sections" in c and not c.get("group")])

    def test_arpa_h_keeps_whole_document(self):
        crits = self._crits("agencies/arpa-h.yaml")
        self.assertTrue(all(c.get("section") == "*" for c in crits.values()))


def _fixture_dry_run(cfg, fixture):
    whole = pr.extract_text(cl.CONFIGS_DIR.parent / "examples" / fixture / "proposal.md")
    text = pr.cut_at_stop_marker(whole, cfg.get("stop_marker"))
    sections = pr.parse_sections(text, cfg.get("heading_patterns"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        pr.dry_run(cfg, sections, text, keyword_text=whole)
    return out.getvalue(), sections, text


class TestListedSectionsOnFixtures(unittest.TestCase):
    """A criterion with several `sections`, found in a committed fictional proposal."""

    def _rows(self, out, name):
        return [l for l in out.splitlines() if f"{name} (/" in l]

    def test_nsf_merit_over_two_sections(self):
        cfg = cl.resolve_extends({
            "extends": "agencies/nsf.yaml", "name": "NSF child",
            "criteria_override": {"nsf.im-plan": {
                "sections": ["nsf.bi", "nsf.prior"], "group": "Intellectual Merit"}}})
        crit = [c for c in cfg["criteria"] if c["id"] == "nsf.im-plan"][0]
        self.assertNotIn("section", crit)
        self.assertEqual(cl.section_errors(crit, "x"), [])
        out, _, _ = _fixture_dry_run(cfg, "nsf-practice")
        rows = self._rows(out, crit["name"])
        self.assertEqual(len(rows), 2, out)
        self.assertTrue(rows[0].lstrip().startswith("nsf.bi "), rows[0])
        self.assertTrue(rows[0].rstrip().endswith("[1/2]"), rows[0])
        self.assertTrue(rows[1].lstrip().startswith("nsf.prior "), rows[1])
        self.assertTrue(rows[1].rstrip().endswith("[2/2]"), rows[1])
        for r in rows:
            self.assertTrue(re.match(r"^ *[^ ]+ +yes +", r), r)
        # Both sections fit the 64,000-char cap together: one call for the pair.
        self.assertIn(f"  {crit['name']}: 2 sections in 1 calls\n", out)
        self.assertIn(f"Model calls per model: {len(cfg['criteria'])}\n", out)
        self.assertNotIn("TRUNCATED", out)

    def test_nih_significance_and_approach(self):
        cfg = cl.resolve_extends({
            "extends": "agencies/nih-research.yaml", "name": "NIH child",
            "max_section_chars": 20000,
            "criteria_override": {"nih.significance-importance": {
                "sections": {"nih.significance": 2, "nih.approach": 1}}}})
        crit = [c for c in cfg["criteria"]
                if c["id"] == "nih.significance-importance"][0]
        out, sections, text = _fixture_dry_run(cfg, "nih-practice")
        rows = self._rows(out, crit["name"])
        self.assertEqual(len(rows), 2, out)
        self.assertTrue(rows[0].rstrip().endswith("[1/2]"))
        self.assertIn("[2/2]", rows[1])
        for r in rows:
            self.assertTrue(re.match(r"^ *[^ ]+ +yes +", r), r)
        # At a 20,000 cap the two sections cannot share a call.
        self.assertIn(f"  {crit['name']}: 2 sections in 2 calls\n", out)

        def fake(model, system, user, timeout=900, **kw):
            score = 15 if "this part is §nih.significance" in user else 6
            return ('{"awarded": %d, "strengths": ["s"], "gaps": ["g"], '
                    '"justification": "j"}' % score)

        results, report = pr.review_with_model(
            "m", dict(cfg, criteria=[crit]), sections, text, chat_fn=fake)
        self.assertEqual(results[0]["awarded"], 12)      # (2*15 + 1*6) / 3
        self.assertEqual(results[0]["max"], 18)
        self.assertIn("- §nih.significance: 15/18", report)
        self.assertIn("- §nih.approach: 6/18", report)


if __name__ == "__main__":
    unittest.main()
