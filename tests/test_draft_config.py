import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml

import config_loader as cl
import draft_config as dc

GOOD = """\
name: "Test opportunity"
models: ["gemma3:27b", "qwen2.5:32b"]
section_totals:
  "Approach": 30
criteria:
  - section: "1.1"
    name: "Aims"
    max: 10
    look_for: "Clear aims."
    group: "Approach"
  - section: "*"
    name: "Overall"
    max: 20
    look_for: "Coherent plan."
    group: "Approach"
keywords:
  - {pattern: "data management plan", category: "Attachments"}
"""


def good():
    return yaml.safe_load(GOOD)


class TestPrompts(unittest.TestCase):
    def test_doc_holds_three_prompts(self):
        draft, revise, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        self.assertIn("Take the rubric from the solicitation only", draft)
        self.assertIn("`points_basis`", draft)
        self.assertIn(dc.DRYRUN_PLACEHOLDER, revise)
        self.assertNotIn("## Follow-up", draft)
        self.assertIn("extends: <base>", extend)
        self.assertIn("criteria_override", extend)
        self.assertIn("criteria_drop", extend)
        self.assertIn("Never repeat a base criterion", extend)
        self.assertIn("agencies/nsf.yaml", extend)
        self.assertNotIn("Follow-up", extend)

    def test_wrong_number_of_rules_is_an_error(self):
        with self.assertRaises(dc.DraftError):
            dc.load_prompts("intro\n---\nonly one prompt\n---\n")

    def test_revise_prompt_fills_in_dry_run(self):
        _, revise, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        text = dc.revise_user_prompt(revise, "DRYRUN-OUTPUT", "name: x",
                                     ["# 1. Intro"], "SCHEMA")
        self.assertIn("DRYRUN-OUTPUT", text)
        self.assertNotIn(dc.DRYRUN_PLACEHOLDER, text)
        self.assertIn("# 1. Intro", text)
        self.assertIn("SCHEMA", text)

    def test_draft_prompt_attaches_every_file(self):
        draft, _, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        text = dc.draft_user_prompt(draft, [("nofo.pdf", "SOLICITATION TEXT"),
                                            ("appx-c.pdf", "CRITERIA TEXT")],
                                    dc.EXAMPLES, "SCHEMA")
        for name in ["nofo.pdf", "SOLICITATION TEXT", "appx-c.pdf", "CRITERIA TEXT",
                     "writing-configs.md",
                     *(p.name for p in dc.EXAMPLES)]:
            self.assertIn(name, text)


class TestSplitReply(unittest.TestCase):
    def test_takes_longest_yaml_block_and_keeps_the_rest_as_notes(self):
        reply = ("Chose the CDC example.\n```yaml\na: 1\n```\n"
                 f"```yaml\n{GOOD}```\n| criterion | max |\n")
        text, notes = dc.split_reply(reply)
        self.assertEqual(yaml.safe_load(text)["name"], "Test opportunity")
        self.assertIn("Chose the CDC example.", notes)
        self.assertIn("| criterion | max |", notes)

    def test_bare_yaml_reply(self):
        text, notes = dc.split_reply(GOOD)
        self.assertEqual(yaml.safe_load(text)["models"][1], "qwen2.5:32b")
        self.assertEqual(notes, "")

    def test_prose_only_reply_is_an_error(self):
        with self.assertRaises(dc.DraftError):
            dc.split_reply("I could not find the evaluation criteria.")


class TestCheckConfig(unittest.TestCase):
    def test_good_config_passes(self):
        self.assertEqual(dc.check_config(good()), ([], []))

    def test_example_configs_pass(self):
        # The examples are what the model imitates; the checker must accept them.
        for p in dc.EXAMPLES + [dc.REPO / "configs" / "uva-kimi-example.yaml"]:
            errors, _ = dc.check_config(yaml.safe_load(p.read_text()))
            self.assertEqual(errors, [], p.name)

    def test_api_key_anywhere_is_an_error(self):
        cfg = good()
        cfg["providers"] = {"uva": {"kind": "openai", "api_key": "sk-123"}}
        errors, _ = dc.check_config(cfg)
        self.assertTrue(any("api_key" in e for e in errors))

    def test_whole_document_criterion_needs_group(self):
        cfg = good()
        del cfg["criteria"][1]["group"]
        errors, _ = dc.check_config(cfg)
        self.assertTrue(any("needs a `group`" in e for e in errors))

    def test_bad_max_and_missing_fields(self):
        cfg = good()
        cfg["criteria"][0]["max"] = "ten"
        del cfg["criteria"][0]["look_for"]
        errors, _ = dc.check_config(cfg)
        self.assertTrue(any("`max`" in e for e in errors))
        self.assertTrue(any("look_for" in e for e in errors))

    def test_bad_regex_is_an_error(self):
        cfg = good()
        cfg["keywords"].append({"pattern": "(unclosed", "category": "X"})
        errors, _ = dc.check_config(cfg)
        self.assertTrue(any("not a valid regex" in e for e in errors))

    def test_one_model_is_an_error(self):
        cfg = good()
        cfg["models"] = ["gemma3:27b"]
        errors, _ = dc.check_config(cfg)
        self.assertTrue(any("exactly two" in e for e in errors))

    def test_point_mismatches_are_warnings(self):
        cfg = good()
        cfg["total_points"] = 100
        cfg["section_totals"]["Approach"] = 25
        errors, warnings = dc.check_config(cfg)
        self.assertEqual(errors, [])
        self.assertTrue(any("total_points" in w for w in warnings))
        self.assertTrue(any("sum to 30" in w for w in warnings))

    def test_copied_cdc_required_elements_is_a_warning(self):
        cfg = good()
        cfg["required_elements"] = sorted(dc.CDC_REQUIRED)
        _, warnings = dc.check_config(cfg)
        self.assertTrue(any("CDC" in w for w in warnings))

    def test_section_cap_over_context_is_a_warning(self):
        cfg = good()
        cfg["max_section_chars"] = 64000
        _, warnings = dc.check_config(cfg)
        self.assertTrue(any("num_ctx" in w for w in warnings))


class TestAskForConfig(unittest.TestCase):
    def test_retries_with_the_problems_then_succeeds(self):
        bad = GOOD.replace('    group: "Approach"\n  - section: "*"',
                           '    group: "Approach"\n  - section: "*"', 1)
        bad = bad.replace('    look_for: "Coherent plan."\n    group: "Approach"\n',
                          '    look_for: "Coherent plan."\n')
        replies = [f"```yaml\n{bad}```", f"```yaml\n{GOOD}```\nnotes here"]
        prompts = []

        def chat(model, system, user, timeout=None, num_ctx=None):
            prompts.append(user)
            return replies.pop(0)

        text, notes, warnings, _ = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(yaml.safe_load(text)["name"], "Test opportunity")
        self.assertEqual(notes, "notes here")
        self.assertEqual(len(prompts), 2)
        self.assertIn("needs a `group`", prompts[1])

    def test_point_mismatch_earns_a_retry(self):
        off = GOOD.replace('"Approach": 30', '"Approach": 25')
        replies = [f"```yaml\n{off}```", f"```yaml\n{GOOD}```"]
        prompts = []

        def chat(model, system, user, timeout=None, num_ctx=None):
            prompts.append(user)
            return replies.pop(0)

        text, _, warnings, _ = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(warnings, [])
        self.assertIn("sum to 30", prompts[1])
        self.assertEqual(yaml.safe_load(text)["section_totals"]["Approach"], 30)

    def test_keeps_the_usable_first_reply_when_the_retry_is_worse(self):
        off = GOOD.replace('"Approach": 30', '"Approach": 25')
        replies = [f"```yaml\n{off}```", "no yaml at all"]

        def chat(model, system, user, timeout=None, num_ctx=None):
            return replies.pop(0)

        text, _, warnings, _ = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(yaml.safe_load(text)["section_totals"]["Approach"], 25)
        self.assertTrue(any("sum to 30" in w for w in warnings))

    def test_gives_up_and_hands_back_the_last_reply(self):
        def chat(model, system, user, timeout=None, num_ctx=None):
            return "no yaml here"

        with self.assertRaises(dc.DraftError) as cm:
            dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(cm.exception.args[1], "no yaml here")


class TestHeadingLines(unittest.TestCase):
    def test_picks_headings_and_skips_body_and_toc(self):
        text = ("# 1. Introduction\nSome body text that goes on.\n"
                "TA1. Digital twins of disease\n2.1 Background\n"
                "1.1 Background ........ 3\n"
                "This sentence is body text and should not appear.\n")
        self.assertEqual(dc.heading_lines(text),
                         ["# 1. Introduction", "TA1. Digital twins of disease",
                          "2.1 Background"])

    def test_bold_and_underlined_headings_are_included(self):
        text = ("**System architecture and interfaces**\n"
                "[Technical Plan]{.underline}\n"
                "A paragraph with **bold words** inside it is body text.\n"
                "**" + "x" * 150 + "**\n")
        self.assertEqual(dc.heading_lines(text),
                         ["**System architecture and interfaces**",
                          "[Technical Plan]{.underline}"])

    def test_limit(self):
        text = "\n".join(f"# {i}. H" for i in range(10))
        self.assertEqual(len(dc.heading_lines(text, limit=3)), 3)


class TestProviderCfg(unittest.TestCase):
    def test_uva_resolves_from_the_examples(self):
        pcfg = dc.provider_cfg(dc.EXAMPLES)
        known = dc.providers.known_provider_names(pcfg)
        self.assertEqual(dc.providers.split_model_ref(dc.DEFAULT_MODEL, known),
                         ("uva", "Kimi K2.5"))


class TestMergedChecks(unittest.TestCase):
    def test_duplicate_criterion_names_is_error(self):
        cfg = good()
        cfg["criteria"][1]["name"] = "Aims"
        errors, _ = dc.check_config(cfg)
        self.assertTrue(any("duplicate" in e.lower() and "Aims" in e for e in errors))

    def test_bad_points_basis_is_error(self):
        cfg = good()
        cfg["criteria"][0]["points_basis"] = "guess"
        errors, _ = dc.check_config(cfg)
        self.assertTrue(any("points_basis" in e for e in errors))

    def test_good_points_basis_passes(self):
        for basis in ("published", "split", "ours"):
            cfg = good()
            cfg["criteria"][0]["points_basis"] = basis
            self.assertEqual(dc.check_config(cfg), ([], []), basis)

    def test_check_base_allows_no_criteria(self):
        base = {"name": "Base", "models": ["a", "b"]}
        self.assertEqual(dc.check_base(base), ([], []))

    def test_check_base_needs_ids(self):
        base = {"name": "Base", "models": ["a", "b"], "criteria": [
            {"section": "1", "name": "A", "max": 3, "look_for": "x"}]}
        errors, _ = dc.check_base(base)
        self.assertTrue(any("`id`" in e for e in errors))

    def test_check_base_ids_unique(self):
        c = {"id": "a", "section": "1", "name": "A", "max": 3, "look_for": "x"}
        d = dict(c, name="B")
        errors, _ = dc.check_base({"models": ["a", "b"], "criteria": [c, d]})
        self.assertTrue(any("duplicate" in e.lower() and "'a'" in e for e in errors))

    def test_check_base_rejects_extends(self):
        errors, _ = dc.check_base({"models": ["a", "b"], "extends": "x.yaml"})
        self.assertTrue(any("extends" in e for e in errors))

    def test_ask_for_config_checks_merged(self):
        base = ('name: Base\nmodels: ["a", "b"]\ncriteria:\n'
                '  - {id: a, section: "1", name: A, max: 5, look_for: la}\n')
        child = 'name: Child\nextends: base.yaml\n'
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "base.yaml").write_text(base)
            calls = []

            def chat(model, system, user, timeout=None, num_ctx=None):
                calls.append(user)
                return f"```yaml\n{child}```"

            with mock.patch.object(cl, "CONFIGS_DIR", Path(d)):
                text, _, _, _ = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(len(calls), 1)
        self.assertIn("extends", text)

    def test_ask_for_config_retries_on_config_error(self):
        replies = ['```yaml\nname: C\nextends: missing.yaml\n```',
                   f"```yaml\n{GOOD}```"]
        prompts = []

        def chat(model, system, user, timeout=None, num_ctx=None):
            prompts.append(user)
            return replies.pop(0)

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(cl, "CONFIGS_DIR", Path(d)):
            dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(len(prompts), 2)
        self.assertIn("base config not found", prompts[1])

    def test_unverified_criteria_lists_names(self):
        cfg = {"criteria": [{"name": "A", "trace": "unverified"},
                            {"name": "B"}, {"name": "C", "trace": "ok"},
                            {"name": "D", "trace": "unverified"}]}
        self.assertEqual(cl.unverified_criteria(cfg), ["A", "D"])
        self.assertEqual(cl.unverified_criteria({}), [])


SOL = ("Reviewers score the Approach criterion out of 30 points, judging whether "
       "the aims are clear and the plan is feasible and coherent. "
       "Applicants must describe the community partners and the role each will play. "
       "A data management plan is required.")
GOOD_SRC = ("Reviewers score the Approach criterion out of 30 points, judging "
            "whether the aims are clear and the plan is feasible")
BAD_SRC = ("The panel will rank every submission by the number of prior awards "
           "the principal investigator has held at any institution")


def sourced(src, basis="published"):
    cfg = yaml.safe_load(GOOD)
    cfg["criteria"] = [{"section": "1.1", "name": "Approach", "max": 30,
                        "look_for": "Clear aims.", "group": "Approach",
                        "source": src, "points_basis": basis}]
    return "```yaml\n" + yaml.safe_dump(cfg) + "```"


def scripted(replies, prompts=None):
    replies = list(replies)

    def chat(model, system, user, timeout=None, num_ctx=None):
        if prompts is not None:
            prompts.append(user)
        return replies.pop(0)
    return chat


class TestDetectSponsor(unittest.TestCase):
    TABLE = [
        {"base": "agencies/nsf.yaml", "propose": r"national science foundation",
         "confirm": r"broader impacts", "label": "NSF"},
        {"base": "agencies/nih.yaml", "propose": r"national institutes of health",
         "confirm": r"significance.{0,40}innovation", "label": "NIH"},
    ]

    def test_detect_one_match(self):
        text = "National Science Foundation program.\n" + "x " * 50 + "Broader Impacts."
        base, reason = dc.detect_sponsor(text, self.TABLE)
        self.assertEqual(base, "agencies/nsf.yaml")
        self.assertIn("NSF", reason)

    def test_detect_none(self):
        base, reason = dc.detect_sponsor("A foundation call.", self.TABLE)
        self.assertIsNone(base)
        self.assertIn("no sponsor", reason)

    def test_detect_propose_without_confirm_falls_back(self):
        base, reason = dc.detect_sponsor("National Science Foundation call.",
                                         self.TABLE)
        self.assertIsNone(base)
        self.assertIn("NSF", reason)
        self.assertNotIn("NIH", reason)

    def test_detect_tie_falls_back(self):
        text = ("National Science Foundation and National Institutes of Health. "
                "Broader impacts. Significance and innovation.")
        base, reason = dc.detect_sponsor(text, self.TABLE)
        self.assertIsNone(base)
        self.assertIn("NSF", reason)
        self.assertIn("NIH", reason)

    def test_propose_only_searches_the_start(self):
        text = "x" * 25000 + " National Science Foundation Broader Impacts"
        self.assertIsNone(dc.detect_sponsor(text, self.TABLE)[0])

    def test_sponsors_starts_empty_list(self):
        self.assertIsInstance(dc.SPONSORS, list)


class TestExtendPrompt(unittest.TestCase):
    def test_extend_prompt_attaches_base_and_schema(self):
        _, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "agencies" / "nsf.yaml"
            base.parent.mkdir()
            base.write_text("name: BASE-TEXT\n")
            with mock.patch.object(cl, "CONFIGS_DIR", Path(d)):
                text = dc.extend_user_prompt(extend, [("nofo.pdf", "SOL-TEXT")],
                                             base, None, "SCHEMA-TEXT")
        for needle in ("SOL-TEXT", "BASE-TEXT", "SCHEMA-TEXT", "agencies/nsf.yaml",
                       "writing-configs.md"):
            self.assertIn(needle, text)
        self.assertNotIn("<base>", text.split("The attached files follow.")[0]
                         .replace("extends: <base>", ""))


class TestTraceInAsk(unittest.TestCase):
    def test_trace_errors_earn_a_retry(self):
        prompts = []
        chat = scripted([sourced(BAD_SRC), sourced(GOOD_SRC)], prompts)
        text, _, warnings, trace = dc.ask_for_config(
            chat, "m", "PROMPT", solicitation_text=SOL)
        self.assertEqual(len(prompts), 2)
        self.assertIn("source quote not found", prompts[1])
        self.assertEqual(trace.errors, [])
        self.assertNotIn("unverified", text)

    def test_unverified_marked_after_last_attempt(self):
        chat = scripted([sourced(BAD_SRC), sourced(BAD_SRC)])
        text, notes, warnings, trace = dc.ask_for_config(
            chat, "m", "PROMPT", solicitation_text=SOL)
        self.assertEqual(trace.unverified, ["Approach"])
        self.assertEqual(yaml.safe_load(text)["criteria"][0]["trace"], "unverified")
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "c.yaml"
            np = dc.write_outputs(out, text, notes, "m", trace)
            self.assertIn("## Trace check failures", np.read_text())
            self.assertIn("source quote not found", np.read_text())

    def test_ours_listed_in_notes(self):
        chat = scripted([sourced(GOOD_SRC, "ours")])
        text, notes, _, trace = dc.ask_for_config(
            chat, "m", "PROMPT", solicitation_text=SOL)
        self.assertEqual(trace.ours, ["Approach"])
        with tempfile.TemporaryDirectory() as d:
            np = dc.write_outputs(Path(d) / "c.yaml", text, notes, "m", trace)
            body = np.read_text()
        self.assertIn("## Weights we chose", body)
        self.assertIn("- Approach", body)
        self.assertNotIn("## Trace check failures", body)

    def test_notes_show_each_quote_of_a_list(self):
        trace = dc.trace_check.TraceResult(
            context_sources=[("It wants a named manager.", ["first quote", "second quote"])])
        with tempfile.TemporaryDirectory() as d:
            np = dc.write_outputs(Path(d) / "c.yaml", GOOD, "", "m", trace)
            body = np.read_text()
        self.assertIn("- It wants a named manager.\n  > first quote\n  > second quote", body)

    def test_no_solicitation_text_skips_trace(self):
        chat = scripted([f"```yaml\n{GOOD}```"])
        _, _, _, trace = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertIsNone(trace)

    def test_unknown_base_id_earns_retry(self):
        base = ('name: Base\nmodels: ["a", "b"]\ncriteria:\n'
                '  - {id: aims, section: "1", name: A, max: 5, look_for: la}\n')
        bad = ('name: C\nextends: agencies/b.yaml\ncriteria_override:\n'
               '  nope: {max: 9}\n')
        good = 'name: C\nextends: agencies/b.yaml\nrfa_context: Funds X.\n'
        prompts = []
        chat = scripted([f"```yaml\n{bad}```", f"```yaml\n{good}```"], prompts)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "agencies").mkdir()
            (Path(d) / "agencies" / "b.yaml").write_text(base)
            with mock.patch.object(cl, "CONFIGS_DIR", Path(d)):
                text, _, _, _ = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(len(prompts), 2)
        self.assertIn("aims", prompts[1])
        self.assertNotIn("nope", text)


class TestPromptExampleAndFallback(unittest.TestCase):
    def test_example_child_passes_its_own_trace(self):
        import re
        import trace_check as tc
        _, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        block = re.search(r"```yaml\n(extends: agencies/nsf.yaml.*?)```", extend, re.S)
        child = yaml.safe_load(block.group(1))
        passage = " ".join(
            [child["criteria_override"]["broader_impacts"]["source"],
             child["criteria"][0]["source"]]
            + [e["source"] for e in child["rfa_context_sources"]])
        res = tc.check_trace(child, passage)
        self.assertEqual(res.errors, [])

    def test_with_base_prompt_covers_totals_and_example_follows_it(self):
        import re
        _, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        self.assertIn("`total_points`", extend)
        self.assertIn("`section_totals`", extend)
        block = re.search(r"```yaml\n(extends: agencies/nsf.yaml.*?)```", extend, re.S)
        child = yaml.safe_load(block.group(1))
        self.assertEqual(child["total_points"], 100)
        self.assertEqual(sum(child["section_totals"].values()), 100)
        self.assertIn(child["criteria"][0]["group"], child["section_totals"])

    def test_full_prompt_says_examples_predate_trace_fields(self):
        draft, _, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        self.assertIn("predate rules 8, 13 and 14", " ".join(draft.split()))

    def test_flow_style_failure_is_marked_by_fallback(self):
        flow = ('name: T\nmodels: [a, b]\ncriteria:\n'
                f'  - {{section: "1", name: Approach, max: 30, look_for: x, '
                f'source: "{BAD_SRC}", points_basis: published}}\n')
        chat = scripted([f"```yaml\n{flow}```", f"```yaml\n{flow}```"])
        text, notes, _, trace = dc.ask_for_config(
            chat, "m", "PROMPT", solicitation_text=SOL)
        cfg = yaml.safe_load(text)
        self.assertEqual(cfg["criteria"][0]["trace"], "unverified")
        self.assertTrue(text.startswith("# Comments"))
        self.assertEqual(cl.unverified_criteria(cl.resolve_extends(cfg)),
                         ["Approach"])

    def test_detect_reason_was_were(self):
        one = [{"base": "a", "propose": "x", "confirm": "zzz", "label": "A"}]
        self.assertIn("A matched the start but was not", dc.detect_sponsor("x", one)[1])
        two = one + [{"base": "b", "propose": "x", "confirm": "yyy", "label": "B"}]
        self.assertIn("were not", dc.detect_sponsor("x", two)[1])


CHILD = """\
extends: agencies/nsf.yaml
name: "Child"
heading_patterns:
  - {pattern: '^A', id: "1"}
criteria_override:
  nsf.im:
    max: 30
    points_basis: published
    source: "Intellectual merit is worth thirty points in total here"
criteria:
  - section: "2"
    name: "Extra"
    max: 5
    look_for: "x"
    group: "G"
"""


def child():
    return yaml.safe_load(CHILD)


class TestCopyBase(unittest.TestCase):
    """A drafted config is saved with its base's criteria copied in, so later
    edits to the base cannot change the rubric of a proposal under review."""

    TEXT = """\
extends: agencies/nsf.yaml
name: "Child"
criteria_override:
  nsf.im-creative:
    max: 6
    trace: unverified
criteria_drop:
  - {id: nsf.bi-creative, source: "Broader impacts are not reviewed for this program at all"}
unverified_drops: [nsf.bi-creative]
criteria:
  - section: "2"
    name: "Extra"
    max: 5
    look_for: "x"
    group: "G"
"""

    def test_copied_config_has_the_merged_rubric_and_no_extends(self):
        import hashlib
        merged = cl.resolve_extends(yaml.safe_load(self.TEXT))
        out = yaml.safe_load(dc.copy_base(self.TEXT))
        self.assertNotIn("extends", out)
        self.assertNotIn("criteria_drop", out)
        self.assertNotIn("criteria_override", out)
        self.assertEqual(out["criteria"], merged["criteria"])
        self.assertEqual(out["keywords"], merged.get("keywords"))
        self.assertEqual(out["rfa_context"], merged.get("rfa_context"))
        self.assertEqual(out["unverified_drops"], ["nsf.bi-creative"])
        prov = out["base_copied_from"]
        self.assertEqual(prov["file"], "agencies/nsf.yaml")
        body = (cl.CONFIGS_DIR / "agencies/nsf.yaml").read_bytes()
        self.assertEqual(prov["sha256"], hashlib.sha256(body).hexdigest()[:12])
        self.assertEqual(prov["dropped"][0]["id"], "nsf.bi-creative")

    def test_copied_config_loads_and_checks_clean(self):
        import tempfile
        text = dc.copy_base(self.TEXT)
        self.assertTrue(text.startswith("# "))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.yaml"
            path.write_text(text)
            cfg = cl.load_config(path)
        merged = cl.resolve_extends(yaml.safe_load(self.TEXT))
        merged.pop("extends", None)
        cfg.pop("base_copied_from")
        self.assertEqual(cfg, merged)
        self.assertEqual(cl.unverified_criteria(cfg),
                         [cfg["criteria"][1]["name"], "dropped: nsf.bi-creative"])

    def test_text_without_extends_is_unchanged(self):
        text = "name: P\nmodels: [a, b]\n"
        self.assertEqual(dc.copy_base(text), text)

    def test_notes_list_drops_from_a_copied_config(self):
        drops = dc.criteria_drops(dc.copy_base(self.TEXT))
        self.assertEqual(drops, [("nsf.bi-creative", "Broader impacts are not reviewed for "
                                            "this program at all")])


class TestNonMappingChanges(unittest.TestCase):
    def test_revise_may_add_mapping_override(self):
        new = child()
        new["criteria_override"]["nsf.bi"] = {"section": "3", "group": "H"}
        new["heading_patterns"] = [{"pattern": "^B", "id": "3"}]
        new["heading_patterns_replace"] = True
        new["stop_marker"] = "References"
        new["max_section_chars"] = 20000
        new["num_ctx"] = 32768
        new["criteria"][0]["section"] = "9"
        new["criteria_override"]["nsf.im"]["section"] = "2"
        self.assertEqual(dc.non_mapping_changes(child(), new), [])

    def test_revise_may_not_change_max(self):
        new = child()
        new["criteria_override"]["nsf.im"]["max"] = 40
        problems = dc.non_mapping_changes(child(), new)
        self.assertEqual(len(problems), 1)
        self.assertIn("nsf.im", problems[0])
        self.assertIn("max", problems[0])

    def test_new_override_with_non_mapping_field_is_flagged(self):
        new = child()
        new["criteria_override"]["nsf.bi"] = {"section": "3", "max": 9}
        self.assertTrue(any("nsf.bi" in p and "max" in p
                            for p in dc.non_mapping_changes(child(), new)))

    def test_plain_config_changes_are_flagged(self):
        old, new = good(), good()
        new["criteria"][0]["max"] = 11
        new["criteria"][1]["section"] = "2"
        new["name"] = "Other"
        new["criteria"].pop(1)
        problems = dc.non_mapping_changes(old, new)
        joined = " ".join(problems)
        self.assertIn("name", joined)
        self.assertIn("Overall", joined)
        self.assertIn("max", joined)

    def test_dropped_or_extended_fields_flagged(self):
        new = child()
        new["criteria_drop"] = ["nsf.bi"]
        del new["criteria_override"]["nsf.im"]["source"]
        self.assertEqual(len(dc.non_mapping_changes(child(), new)), 2)

    def test_trace_marks_ignored(self):
        new = child()
        new["criteria"][0]["trace"] = "unverified"
        new["criteria_override"]["nsf.im"]["trace"] = "unverified"
        new["unverified_drops"] = ["x"]
        self.assertEqual(dc.non_mapping_changes(child(), new), [])

    def test_removed_trace_marks_and_drops_are_flagged(self):
        old = child()
        old["criteria"][0]["trace"] = "unverified"
        old["criteria_override"]["nsf.im"]["trace"] = "unverified"
        old["unverified_drops"] = ["nsf.bi", "nsf.x"]
        new = child()
        new["unverified_drops"] = ["nsf.x"]
        problems = dc.non_mapping_changes(old, new)
        joined = " ".join(problems)
        self.assertEqual(len(problems), 3, problems)
        self.assertIn("trace", joined)
        self.assertIn("nsf.bi", joined)
        self.assertIn("unverified_drops", joined)
        new = child()
        new["unverified_drops"] = ["nsf.bi", "nsf.x"]
        new["criteria"][0]["trace"] = "unverified"
        new["criteria_override"]["nsf.im"]["trace"] = "unverified"
        self.assertEqual(len(dc.non_mapping_changes(old, new)), 0)

    def test_revise_prompt_says_to_keep_marks(self):
        _, revise, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        text = dc.revise_user_prompt(revise, "DRY", "name: x", [], "SCHEMA")
        for t in (revise, text):
            self.assertIn("trace: unverified", t)
            self.assertIn("unverified_drops", t)
        self.assertIn("heading_patterns_replace", text)
        self.assertIn("criteria_override", text)


class TestReviseMerged(unittest.TestCase):
    def test_revise_prompt_attaches_merged(self):
        _, revise, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        text = dc.revise_user_prompt(revise, "DRY", "extends: x", [], "SCHEMA",
                                     merged_text="MERGED-CONFIG")
        self.assertIn("MERGED-CONFIG", text)
        self.assertIn("for reference; edit only the extending file", text)
        plain = dc.revise_user_prompt(revise, "DRY", "name: x", [], "SCHEMA")
        self.assertNotIn("The merged config", plain)

    def test_ask_validate_problems_earn_a_retry(self):
        replies = [f"```yaml\n{GOOD}```", f"```yaml\n{GOOD}```"]
        prompts = []
        calls = []

        def chat(model, system, user, timeout=None, num_ctx=None):
            prompts.append(user)
            return replies.pop(0)

        def validate(parsed):
            calls.append(parsed)
            return ["changed max of Aims"] if len(calls) == 1 else []

        dc.ask_for_config(chat, "m", "PROMPT", validate=validate)
        self.assertEqual(len(prompts), 2)
        self.assertIn("changed max of Aims", prompts[1])


class TestDraftWithBaseValidate(unittest.TestCase):
    def test_reply_without_extends_earns_retry(self):
        base = ('name: Base\nmodels: ["a", "b"]\ncriteria:\n'
                '  - {id: aims, section: "1", name: A, max: 5, look_for: la}\n')
        bad = GOOD
        good = 'name: C\nextends: agencies/b.yaml\nrfa_context: Funds X.\n'
        prompts = []
        chat = scripted([f"```yaml\n{bad}```", f"```yaml\n{good}```"], prompts)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "agencies").mkdir()
            (Path(d) / "agencies" / "b.yaml").write_text(base)
            with mock.patch.object(cl, "CONFIGS_DIR", Path(d)):
                text, _, _, _ = dc.ask_for_config(
                    chat, "m", "PROMPT", base="agencies/b.yaml")
        self.assertEqual(len(prompts), 2)
        self.assertIn("must start with `extends: agencies/b.yaml`", prompts[1])
        self.assertIn("complete extending config", prompts[1])
        self.assertNotIn("the complete config again", prompts[1])
        self.assertIn("extends: agencies/b.yaml", text)

    def test_different_base_is_a_problem(self):
        check = dc.extends_check("agencies/nsf.yaml")
        self.assertEqual(check({"extends": "agencies/nsf.yaml",
                                "rfa_context": "Funds X."}), [])
        self.assertEqual(len(check({"extends": "agencies/nih-research.yaml"})), 1)
        self.assertEqual(len(check({"name": "x"})), 1)


    def test_missing_program_context_is_a_problem(self):
        check = dc.extends_check("agencies/nsf.yaml")
        for cfg in ({"extends": "agencies/nsf.yaml"},
                    {"extends": "agencies/nsf.yaml", "rfa_context": "  "}):
            problems = check(cfg)
            self.assertEqual(len(problems), 1)
            self.assertIn("rfa_context", problems[0])


class TestDraftPromptRules(unittest.TestCase):
    def test_conditional_required_element_is_a_warning(self):
        cfg = good()
        cfg["required_elements"] = ["Data Management Plan",
                                    "Mentoring Plan (if applicable)"]
        errors, warnings = dc.check_config(cfg)
        self.assertEqual(errors, [])
        hits = [w for w in warnings if "applies only to some proposals" in w]
        self.assertEqual(len(hits), 1)
        self.assertIn("mentoring plan", hits[0])

    def test_for_certain_organizations_is_conditional(self):
        cfg = good()
        cfg["required_elements"] = [
            "Letters of collaboration for certain organizations in the budget"]
        _, warnings = dc.check_config(cfg)
        self.assertEqual(
            len([w for w in warnings if "applies only to some proposals" in w]), 1)

    def test_prohibition_keyword_is_a_warning(self):
        cfg = good()
        cfg["keywords"] = [
            {"pattern": "foreign subaward", "category": "Compliance",
             "label": "Foreign subaward (prohibited)"},
            {"pattern": "data management plan", "category": "Attachments"}]
        _, warnings = dc.check_config(cfg)
        hits = [w for w in warnings if "must not contain" in w]
        self.assertEqual(len(hits), 1)
        self.assertIn("foreign subaward", hits[0])

    def test_prompts_rule_out_prohibition_keywords(self):
        draft, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        for prompt in (draft, extend):
            self.assertIn("something the solicitation prohibits",
                          " ".join(prompt.split()))

    def test_unconditional_required_elements_pass(self):
        cfg = good()
        cfg["required_elements"] = ["Data Management Plan", "Letters of Support"]
        _, warnings = dc.check_config(cfg)
        self.assertFalse([w for w in warnings if "some proposals" in w])

    def test_prompts_carry_the_new_rules(self):
        draft, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        for prompt in (draft, extend):
            prompt = " ".join(prompt.split())
            self.assertIn("a compliant proposal itself contains", prompt)
            self.assertIn("if applicable", prompt)
        self.assertIn("Write `rfa_context`", extend)
        for prompt in (draft, extend):
            flat = " ".join(prompt.split())
            self.assertIn("Every statement must come from the solicitation", flat)
            self.assertIn("three letters or fewer", flat)
        for prompt in (draft, extend):
            flat = " ".join(prompt.split())
            self.assertIn("Leave out funding conditions and award terms", flat)
            self.assertIn("each funding condition or award term you left out", flat)
            self.assertIn('under "Not reviewed"', flat)
        # The example must not hold a claim a model could copy as fact.
        self.assertNotIn("curriculum", extend)


class TestBaseProtected(unittest.TestCase):
    """A reply may re-weight and re-map a base criterion, never rewrite it."""

    def check(self, override):
        child = {"extends": "agencies/arpa-h.yaml", "name": "C", "rfa_context": "X.",
                 "criteria_override": {"arpah.merit": override}}
        return dc.extends_check("agencies/arpa-h.yaml")(child)

    def test_weight_and_mapping_changes_pass(self):
        self.assertEqual(self.check({"sections": ["4.1", "4.2"]}), [])
        self.assertEqual(self.check({"attachment_based": True, "section": "4"}), [])

    def test_rewriting_a_base_criterion_is_refused(self):
        for field in ("look_for", "name", "group", "id"):
            problems = self.check({field: "new text"})
            hits = [p for p in problems if f"`{field}`" in p]
            self.assertEqual(len(hits), 1, (field, problems))
            self.assertIn("arpah.merit", hits[0])

    def test_replacing_a_whole_base_group_is_refused(self):
        child = {"extends": "agencies/arpa-h.yaml", "name": "C", "rfa_context": "X.",
                 "criteria_drop": [{"id": "arpah.merit", "drop_reason": "divided"}],
                 "criteria": [{"name": "TA1", "max": 50, "look_for": "x", "section": "*",
                               "group": "Criterion 1: Overall Scientific and Technical Merit"}]}
        all_problems = dc.extends_check("agencies/arpa-h.yaml")(child)
        problems = [p for p in all_problems if "beside" in p]
        self.assertEqual(len(problems), 1)
        self.assertIn("arpah.merit", problems[0])
        self.assertFalse(any("remove its entry" in p for p in all_problems), all_problems)

    def test_dropped_points_are_not_refilled_in_a_group_without_keep(self):
        # Row D2: a drop lowers the group; it frees no points for new criteria.
        child = {"extends": "agencies/nsf.yaml", "name": "C", "rfa_context": "X.",
                 "criteria_drop": [{"id": "nsf.im-resources", "drop_reason": "scored elsewhere"}],
                 "criteria": [{"name": "New", "max": 7, "look_for": "x", "section": "*",
                               "group": "Intellectual Merit"}]}
        problems = dc.extends_check("agencies/nsf.yaml")(child)
        self.assertTrue(any("new group" in p and "Intellectual Merit" in p
                            for p in problems), problems)
        self.assertFalse(any("beside" in p for p in problems), problems)

    def test_dropping_a_group_without_refilling_it_passes(self):
        child = {"extends": "agencies/arpa-h.yaml", "name": "C", "rfa_context": "X.",
                 "criteria_drop": [{"id": "arpah.contribution", "drop_reason": "scored elsewhere"}],
                 "section_totals": {M: 50, C: 30}, "total_points": 80}
        self.assertEqual(dc.extends_check("agencies/arpa-h.yaml")(child), [])

    def sub(self, override=None):
        child = {"extends": "agencies/arpa-h.yaml", "name": "C", "rfa_context": "X.",
                 "criteria": [{"name": "TA1", "max": 30, "look_for": "x", "section": "*",
                               "group": "Criterion 1: Overall Scientific and Technical Merit"}]}
        if override is not None:
            child["criteria_override"] = {"arpah.merit": override}
        return dc.extends_check("agencies/arpa-h.yaml")(child)

    def test_base_with_sub_criteria_keeps_its_keep_points(self):
        self.assertEqual(self.sub({"max": 20}), [])
        self.assertEqual(self.sub({"max": 20, "sections": ["4"]}), [])

    def test_other_shares_are_refused(self):
        for override in ({"max": 1}, {"max": 35}, None):
            problems = [p for p in self.sub(override) if "keep: 20" in p]
            self.assertEqual(len(problems), 1, override)
            self.assertIn("arpah.merit", problems[0])

    def test_keep_does_not_bind_without_sub_criteria(self):
        child = {"extends": "agencies/arpa-h.yaml", "name": "C", "rfa_context": "X.",
                 "criteria_override": {"arpah.merit": {"max": 45, "points_basis": "published",
                                                       "source": "q"}},
                 "section_totals": {M: 45, C: 30, T: 20}, "total_points": 95}
        self.assertEqual(dc.extends_check("agencies/arpa-h.yaml")(child), [])

    def test_arpa_h_base_sets_keep(self):
        base = cl.load_raw(cl.CONFIGS_DIR / "agencies/arpa-h.yaml")
        self.assertEqual({c["id"]: c.get("keep") for c in base["criteria"]},
                         {"arpah.merit": 20, "arpah.capabilities": 12,
                          "arpah.contribution": 8})

    def test_check_base_validates_keep(self):
        cfg = {"name": "B", "models": ["a", "b"], "criteria": [
            {"id": "b.x", "section": "*", "name": "X", "max": 10, "look_for": "x",
             "group": "G", "keep": 12}]}
        errors, _ = dc.check_base(cfg)
        self.assertTrue(any("keep" in e for e in errors), errors)
        cfg["criteria"][0]["keep"] = 4
        errors, _ = dc.check_base(cfg)
        self.assertFalse(any("keep" in e for e in errors), errors)

    def test_max_below_one_is_refused(self):
        self.assertTrue(any("at least 1" in p for p in self.check({"max": 0})))


M = "Criterion 1: Overall Scientific and Technical Merit"
C = "Criterion 2: Proposer's Capabilities and/or Related Experience"
T = "Criterion 3: Potential Contribution to the ARPA-H Mission"
BASE_TOTALS = {M: 50, C: 30, T: 20}


def arpa_child(overrides=None, drops=None, criteria=None, totals=None, total=None):
    child = {"extends": "agencies/arpa-h.yaml", "name": "C", "rfa_context": "X."}
    if overrides:
        child["criteria_override"] = overrides
    if drops:
        child["criteria_drop"] = [{"id": d, "drop_reason": "not scored"} for d in drops]
    if criteria:
        child["criteria"] = [{"name": n, "max": m, "group": g, "look_for": "x",
                              "section": "*"} for n, g, m in criteria]
    if totals is not None:
        child["section_totals"] = totals
    if total is not None:
        child["total_points"] = total
    return child


class TestPointsRules(unittest.TestCase):
    """One test per row of the case table for a config that extends a base:
    a group's points come from the base and never change because of how the
    group is divided."""

    def problems(self, child):
        return [p for p in dc.extends_check("agencies/arpa-h.yaml")(child)
                if "points" in p or "keep" in p or "`max`" in p or "total" in p]

    def test_b1_unchanged_group_passes(self):
        self.assertEqual(self.problems(arpa_child()), [])

    def test_b2_published_figure_passes(self):
        ov = {"arpah.contribution": {"max": 25, "points_basis": "published", "source": "q"}}
        child = arpa_child(overrides=ov, totals=dict(BASE_TOTALS, **{T: 25}), total=105)
        self.assertEqual(self.problems(child), [])

    def test_b3_unpublished_change_without_sub_criteria_is_refused(self):
        child = arpa_child(overrides={"arpah.contribution": {"max": 8}})
        problems = self.problems(child)
        self.assertTrue(any("arpah.contribution" in p and "20" in p for p in problems),
                        problems)

    def test_c1_keep_with_sub_criteria_passes(self):
        child = arpa_child(overrides={"arpah.merit": {"max": 20}},
                           criteria=[("TA1", M, 15), ("TA2", M, 15)])
        self.assertEqual(self.problems(child), [])

    def test_c2_other_share_with_sub_criteria_is_refused(self):
        child = arpa_child(overrides={"arpah.merit": {"max": 1}},
                           criteria=[("TA1", M, 25), ("TA2", M, 24)])
        self.assertTrue(any("keep: 20" in p for p in self.problems(child)))

    def test_c3_published_figure_with_sub_criteria_is_refused_for_now(self):
        ov = {"arpah.merit": {"max": 30, "points_basis": "published", "source": "q"}}
        child = arpa_child(overrides=ov, criteria=[("TA1", M, 10), ("TA2", M, 10)])
        self.assertTrue(any("not yet supported" in p
                            for p in dc.extends_check("agencies/arpa-h.yaml")(child)))

    def test_sub_criteria_must_fill_the_group_exactly(self):
        child = arpa_child(overrides={"arpah.merit": {"max": 20}},
                           criteria=[("TA1", M, 15), ("TA2", M, 10)])
        problems = self.problems(child)
        self.assertTrue(any(M in p and "50" in p and "45" in p for p in problems),
                        problems)

    def test_f1_dropping_one_of_several_lowers_the_group(self):
        # The NSF base has five criteria per group.
        child = {"extends": "agencies/nsf.yaml", "name": "C", "rfa_context": "X.",
                 "criteria_drop": [{"id": "nsf.im-resources", "drop_reason": "x"}],
                 "section_totals": {"Intellectual Merit": 43, "Broader Impacts": 50},
                 "total_points": 93}
        check = dc.extends_check("agencies/nsf.yaml")
        self.assertEqual(check(child), [])
        child["section_totals"] = {"Intellectual Merit": 50, "Broader Impacts": 50}
        child["total_points"] = 100
        self.assertTrue(any("Intellectual Merit" in p and "43" in p for p in check(child)))

    def test_f2_dropping_a_whole_group_removes_it(self):
        totals = {M: 50, C: 30}
        child = arpa_child(drops=["arpah.contribution"], totals=totals, total=80)
        self.assertEqual(self.problems(child), [])

    def test_f2_stale_group_total_is_refused(self):
        child = arpa_child(drops=["arpah.contribution"])
        problems = self.problems(child)
        self.assertTrue(any(T in p for p in problems), problems)

    def test_section_total_cannot_follow_a_division(self):
        # pc1's mistake, then the total reset to match it.
        child = arpa_child(overrides={"arpah.contribution": {"max": 8}},
                           totals=dict(BASE_TOTALS, **{T: 8}), total=88)
        problems = self.problems(child)
        self.assertTrue(any(T in p and "20" in p for p in problems), problems)

    def test_total_points_must_equal_the_groups(self):
        child = arpa_child(total=90)
        self.assertTrue(any("total_points" in p and "100" in p
                            for p in self.problems(child)))

    def test_fix_total_leaves_an_extending_config_alone(self):
        text = ("extends: agencies/arpa-h.yaml\nname: C\ntotal_points: 100\n"
                "criteria_override:\n  arpah.contribution: {max: 8}\n")
        self.assertEqual(dc.fix_total(text), (text, None))


NSF_TOTALS = {"Intellectual Merit": 50, "Broader Impacts": 50}


def nsf_child(criteria=None, totals=None, total=None, section_groups=None):
    child = {"extends": "agencies/nsf.yaml", "name": "C", "rfa_context": "X."}
    if criteria:
        child["criteria"] = []
        for n, g, m, sec in criteria:
            c = {"name": n, "max": m, "look_for": "x", "section": sec}
            if g is not None:
                c["group"] = g
            child["criteria"].append(c)
    if totals is not None:
        child["section_totals"] = totals
    if total is not None:
        child["total_points"] = total
    if section_groups is not None:
        child["section_groups"] = section_groups
    return child


class TestGroupRules(unittest.TestCase):
    """Rows D2 and E1-E5 of the case table."""

    def check(self, child):
        return dc.extends_check("agencies/nsf.yaml")(child)

    def test_d2_adding_to_a_group_without_keep_is_refused(self):
        # nsf-24-597's shape: solicitation criteria added to the NSF groups.
        child = nsf_child(criteria=[("Evaluation", "Intellectual Merit", 10, "*")],
                          totals={"Intellectual Merit": 60, "Broader Impacts": 50},
                          total=110)
        problems = self.check(child)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("new group", problems[0])
        self.assertIn("Intellectual Merit", problems[0])
        self.assertIn("keep", problems[0])

    def test_d2_seen_through_section_groups(self):
        child = nsf_child(criteria=[("Evaluation", None, 10, "4.1")],
                          section_groups={"4": "Intellectual Merit"},
                          totals={"Intellectual Merit": 60, "Broader Impacts": 50},
                          total=110)
        self.assertTrue(any("new group" in p for p in self.check(child)))

    def test_d2_base_criteria_still_keep_their_points(self):
        child = nsf_child(criteria=[("Evaluation", "Intellectual Merit", 10, "*")])
        child["criteria_override"] = {"nsf.im-creative": {"max": 5}}
        self.assertTrue(any("nsf.im-creative" in p and "must stay 10" in p
                            for p in self.check(child)))

    def test_e1_new_group_raises_the_total(self):
        child = nsf_child(
            criteria=[("Evaluation", "Solicitation-specific criteria", 6, "*"),
                      ("Professional development", "Solicitation-specific criteria", 4, "*")],
            totals=dict(NSF_TOTALS, **{"Solicitation-specific criteria": 10}), total=110)
        self.assertEqual(self.check(child), [])

    def test_e1_total_must_include_the_new_group(self):
        child = nsf_child(
            criteria=[("Evaluation", "Solicitation-specific criteria", 10, "*")],
            totals=dict(NSF_TOTALS, **{"Solicitation-specific criteria": 10}))
        self.assertTrue(any("total_points must be 110" in p for p in self.check(child)))

    def test_e2_new_group_needs_a_section_total(self):
        child = nsf_child(criteria=[("Evaluation", "Solicitation-specific criteria", 10, "*")],
                          total=110)
        problems = self.check(child)
        self.assertTrue(any("add 'Solicitation-specific criteria': 10" in p
                            for p in problems), problems)

    def test_e3_new_group_criteria_must_sum_to_its_total(self):
        child = nsf_child(criteria=[("Evaluation", "Solicitation-specific criteria", 10, "*")],
                          totals=dict(NSF_TOTALS, **{"Solicitation-specific criteria": 15}),
                          total=115)
        self.assertTrue(any("sum to 10, not 15" in p for p in self.check(child)))

    def test_e4_ungrouped_criterion_is_refused(self):
        child = nsf_child(criteria=[("Evaluation", None, 10, "4.1")],
                          totals=dict(NSF_TOTALS, Ungrouped=10), total=110)
        self.assertTrue(any("Evaluation" in p and "give it a `group`" in p
                            for p in self.check(child)))

    def test_e5_stale_section_total_is_refused(self):
        child = nsf_child(totals=dict(NSF_TOTALS, **{"Leadership": 10}), total=110)
        self.assertTrue(any("'Leadership'" in p and "remove" in p
                            for p in self.check(child)))

    def test_advice_follows_whether_the_base_sets_keep(self):
        nsf = {"extends": "agencies/nsf.yaml", "name": "C", "rfa_context": "X.",
               "criteria_override": {"nsf.im-creative": {"look_for": "new"}}}
        msg = [p for p in self.check(nsf) if "`look_for`" in p][0]
        self.assertIn("new group", msg)
        self.assertNotIn("beside", msg)
        arpa = {"extends": "agencies/arpa-h.yaml", "name": "C", "rfa_context": "X.",
                "criteria_override": {"arpah.merit": {"look_for": "new"}}}
        msg = [p for p in dc.extends_check("agencies/arpa-h.yaml")(arpa)
               if "`look_for`" in p][0]
        self.assertIn("beside", msg)
        self.assertIn("keep: 20", msg)

    def test_replacing_a_keep_less_group_points_to_a_new_group(self):
        ids = ["nsf.im-advance-knowledge", "nsf.im-creative", "nsf.im-plan",
               "nsf.im-qualifications", "nsf.im-resources"]
        child = nsf_child(criteria=[("Mine", "Intellectual Merit", 50, "*")])
        child["criteria_drop"] = [{"id": i, "drop_reason": "x"} for i in ids]
        msg = [p for p in self.check(child) if "drops every base" in p][0]
        self.assertIn("new group", msg)
        self.assertNotIn("beside", msg)

    def test_extend_prompt_sends_added_criteria_to_a_new_group(self):
        _, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        flat = " ".join(extend.split())
        self.assertIn("has no `keep`", flat)
        self.assertIn("in a new group", flat)
        self.assertIn("raises `total_points`", flat)


class TestDropsFlagged(unittest.TestCase):
    CHILD = ("extends: agencies/nih-research.yaml\nname: C\nrfa_context: X.\n"
             "criteria_drop:\n"
             "  - {id: nih.environment, source: 'Reviewers will consider Factors 1, 2 and 3'}\n"
             "  - {id: nih.investigators, drop_reason: scored in the cost volume}\n")

    def test_criteria_drops_lists_each_with_its_reason(self):
        self.assertEqual(dc.criteria_drops(self.CHILD), [
            ("nih.environment", "Reviewers will consider Factors 1, 2 and 3"),
            ("nih.investigators", "scored in the cost volume")])
        self.assertEqual(dc.criteria_drops("name: x\n"), [])
        self.assertEqual(dc.criteria_drops(": : bad"), [])

    def test_notes_name_every_drop(self):
        with tempfile.TemporaryDirectory() as d:
            notes = dc.write_outputs(Path(d) / "c.yaml", self.CHILD, "n", "m")
            body = notes.read_text()
        self.assertIn("## Base criteria dropped", body)
        self.assertIn("- nih.environment: Reviewers will consider", body)
        self.assertIn("- nih.investigators: scored in the cost volume", body)

    def test_prompt_keeps_criteria_without_a_separate_score(self):
        _, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        self.assertIn("receives no separate score still applies",
                      " ".join(extend.split()))



class TestReviseKeepsContextMarks(unittest.TestCase):
    def test_losing_a_context_mark_is_a_change(self):
        old = {"name": "C", "unverified_context": ["statement 2"]}
        self.assertTrue(dc.non_mapping_changes(old, {"name": "C"}))
        self.assertEqual(dc.non_mapping_changes({"name": "C"}, old), [])



class TestRankingRule(unittest.TestCase):
    def test_both_prompts_tie_chosen_weights_to_the_ranking(self):
        draft, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        for prompt in (draft, extend):
            self.assertIn("never gets more points than one ranked higher",
                          " ".join(prompt.split()))

    def test_doe_base_lists_its_standard_appendices(self):
        cfg = yaml.safe_load(
            (cl.CONFIGS_DIR / "agencies" / "doe-science.yaml").read_text())
        self.assertIn("Data Management and Sharing Plan", cfg["required_elements"])
        self.assertNotIn("Transparency of Foreign Connections",
                         cfg["required_elements"])



class TestUnscoredCriteriaRule(unittest.TestCase):
    def test_both_prompts_keep_unscored_criteria_judged_from_the_application(self):
        draft, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        for prompt in (draft, extend):
            flat = " ".join(prompt.split())
            self.assertIn("Keep those judged from the application itself", flat)
            self.assertIn("below that of every scored criterion", flat)



class TestFixTotal(unittest.TestCase):
    def crit(self, name, mx, basis):
        return (f"  - {{section: '1', name: {name}, max: {mx}, look_for: x, "
                f"points_basis: {basis}, source: q}}\n")

    def test_all_ours_total_is_set_to_the_sum(self):
        text = ("name: C\n# kept comment\ntotal_points: 100\ncriteria:\n"
                + self.crit("A", 60, "ours") + self.crit("B", 50, "ours"))
        new, note = dc.fix_total(text)
        self.assertIn("total_points: 110", new)
        self.assertIn("# kept comment", new)
        self.assertIn("was 100", note)

    def test_published_weights_leave_the_mismatch_flagged(self):
        text = ("name: C\ntotal_points: 100\ncriteria:\n"
                + self.crit("A", 60, "published") + self.crit("B", 50, "ours"))
        self.assertEqual(dc.fix_total(text), (text, None))

    def test_matching_or_absent_total_is_left_alone(self):
        text = "name: C\ntotal_points: 110\ncriteria:\n" + self.crit("A", 110, "ours")
        self.assertEqual(dc.fix_total(text), (text, None))
        text = "name: C\ncriteria:\n" + self.crit("A", 110, "ours")
        self.assertEqual(dc.fix_total(text), (text, None))

    def test_ask_for_config_does_not_retry_for_the_total(self):
        reply = ("```yaml\nname: C\nmodels: [a, b]\ntotal_points: 100\ncriteria:\n"
                 + self.crit("A", 60, "ours") + self.crit("B", 50, "ours") + "```")
        prompts = []
        chat = scripted([reply], prompts)
        text, _, warnings, _ = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(len(prompts), 1)
        self.assertIn("total_points: 110", text)
        self.assertTrue(any("total_points set to 110" in w for w in warnings))


class TestShortContextQuote(unittest.TestCase):
    def test_six_word_sentence_passes_for_context_only(self):
        import trace_check as tc
        sol = "Distinctive Features: Applications must not include preliminary data. The focus"
        child = {"rfa_context": "Applications must not include preliminary data.",
                 "rfa_context_sources": [
                     {"says": "Applications must not include preliminary data.",
                      "source": "Applications must not include preliminary data."}]}
        self.assertEqual(tc.check_trace(child, sol).errors, [])
        child = {"criteria": [{"name": "A", "max": 5, "points_basis": "ours",
                               "source": "Applications must not include preliminary data."}]}
        self.assertTrue(tc.check_trace(child, sol).errors)



class TestExcludeExample(unittest.TestCase):
    def test_excluded_example_is_not_attached_but_its_models_are(self):
        draft, _, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        prompt = dc.draft_user_prompt(draft, [("sol.pdf", "SOLICITATION")],
                                      dc.EXAMPLES, "SCHEMA",
                                      excluded=["arpa-h-igor.yaml"])
        self.assertNotIn("=== FILE: arpa-h-igor.yaml ===", prompt)
        self.assertIn("=== FILE: cdc-ip-26-0102.yaml ===", prompt)
        self.assertIn("`arpa-h-igor.yaml` is not attached", prompt)
        self.assertIn("UVARC_GenAI_API", prompt)
        # nothing of the IGoR rubric leaks through the note
        self.assertNotIn("Digital twins of disease", prompt)

    def test_default_attaches_all_examples(self):
        draft, _, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        prompt = dc.draft_user_prompt(draft, [("sol.pdf", "S")], dc.EXAMPLES, "SCHEMA")
        for p in dc.EXAMPLES:
            self.assertIn(f"=== FILE: {p.name} ===", prompt)
        self.assertNotIn("is not attached", prompt)



class TestTemplateAndPatternRules(unittest.TestCase):
    def test_prompts_use_the_template(self):
        draft, revise, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        self.assertIn("proposal template", " ".join(draft.split()))
        self.assertIn("proposal template", " ".join(extend.split()))



class TestFitCap(unittest.TestCase):
    DOC = "# 1 Aims\n" + "a" * 30000 + "\n\n# 2 Plan\nShort.\n"

    def run_fit(self, cfg_text):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.md"
            p.write_text(self.DOC)
            return dc.fit_cap(cfg_text, p)

    def test_cap_and_context_raised_to_fit_the_largest_section(self):
        cfg = ("name: C\ncriteria:\n"
               "  - {section: \"1\", name: A, max: 5, look_for: x}\n")
        text, note = self.run_fit(cfg)
        loaded = yaml.safe_load(text)
        self.assertEqual(loaded["max_section_chars"], 32000)
        self.assertNotIn("num_ctx", loaded)  # the default 16384 holds 32000 chars
        self.assertIn("raised from 14000 to 32000", note)

    def test_fit_cap_reads_listed_sections(self):
        doc = "# 1 Aims\n" + "a" * 20000 + "\n\n# 2 Plan\n" + "b" * 9000 + "\n"
        cfg = ("name: C\ncriteria:\n"
               "  - {sections: [\"1\", \"2\"], group: G, name: A, max: 5, look_for: x}\n")
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.md"
            p.write_text(doc)
            text, note = dc.fit_cap(cfg, p)
        # the largest single section (20000), not the 29000 sum
        self.assertEqual(yaml.safe_load(text)["max_section_chars"], 20000)

    def test_a_small_context_is_raised_too(self):
        cfg = ("name: C\nnum_ctx: 8192\ncriteria:\n"
               "  - {section: \"1\", name: A, max: 5, look_for: x}\n")
        text, note = self.run_fit(cfg)
        self.assertEqual(yaml.safe_load(text)["num_ctx"], 16384)
        self.assertIn("num_ctx raised from 8192", note)

    def test_whole_document_criteria_do_not_raise_the_cap(self):
        cfg = ("name: C\ncriteria:\n"
               "  - {section: \"*\", group: G, name: A, max: 5, look_for: x}\n"
               "  - {section: \"2\", name: B, max: 5, look_for: x}\n")
        text, note = self.run_fit(cfg)
        self.assertIsNone(note)
        self.assertEqual(text, cfg)


class TestTocLinksAreNotHeadings(unittest.TestCase):
    def test_pattern_skips_a_contents_link(self):
        from proposal_reviewer import parse_sections
        doc = ("[TA3. Interop procedures](#ta3)\n\n# 1 Aims\nText.\n"
               "**TA3. Interop procedures**\nReal TA3 text.\n")
        secs = parse_sections(doc, [{"pattern": r"^[#*\s\[]*TA3\.\s", "id": "4.3"}])
        self.assertEqual(secs["4.3"]["body"], "Real TA3 text.")

    def test_pattern_skips_a_wrapped_contents_link(self):
        from proposal_reviewer import parse_sections
        doc = ("[TA3. Interop procedures \\*\\*3 pages\n[12](#_Toc1)](#_Toc1)\n\n"
               "# 1 Aims\nText.\n**TA3. Interop procedures**\nReal TA3 text.\n")
        secs = parse_sections(doc, [{"pattern": r"^[#*\s\[]*TA3\.\s", "id": "4.3"}])
        self.assertEqual(secs["4.3"]["body"], "Real TA3 text.")

    def test_underlined_heading_still_matches(self):
        from proposal_reviewer import parse_sections
        doc = "[4. Technical Plan]{.underline}\nPlan text.\n"
        secs = parse_sections(doc, [{"pattern": r"^[#*\s\[]*4\.\s*Technical Plan", "id": "4"}])
        self.assertEqual(secs["4"]["body"], "Plan text.")



class TestArpaHBase(unittest.TestCase):
    def test_detects_an_iso_and_not_a_darpa_baa(self):
        iso = ("ARPA-H-SOL-26-144 Innovative Solutions Opening ... listed in descending "
               "order of importance. Criterion 2: Proposer's Capabilities and/or "
               "Related Experience. ARPA-H mission.")
        self.assertEqual(dc.detect_sponsor(iso)[0], "agencies/arpa-h.yaml")
        baa = ("DARPA Broad Agency Announcement HR001126S0001. Advanced Research "
               "Projects Agency ... descending order of importance. Proposer's "
               "Capabilities and/or Related Experience.")
        self.assertNotEqual(dc.detect_sponsor(baa)[0], "agencies/arpa-h.yaml")

    def test_base_points_follow_the_ranking(self):
        import config_loader
        base = config_loader.load_config(config_loader.CONFIGS_DIR / "agencies/arpa-h.yaml")
        maxes = [c["max"] for c in base["criteria"]]
        self.assertEqual(maxes, sorted(maxes, reverse=True))
        self.assertEqual(sum(maxes), base["total_points"])


class TestSectionHeadings(unittest.TestCase):
    """The model picks heading lines; code writes the patterns."""

    def test_pattern_from_bold_heading(self):
        from proposal_reviewer import parse_sections
        text = "# 1 Aims\nx\n**TA3. Interop procedures**\nbody\n"
        p = dc.build_heading_pattern("**TA3. Interop procedures**", text)
        self.assertIsNotNone(p)
        self.assertFalse(p.endswith("$"))
        self.assertTrue(p.startswith(r"^[#*\s\[]*"))
        secs = parse_sections(text, [{"pattern": p, "id": "4.3"}])
        self.assertEqual(secs["4.3"]["body"], "body")

    def test_underlined_and_markdown_headings(self):
        from proposal_reviewer import parse_sections
        text = "[4. Technical Plan]{.underline}\nplan\n## Risk Mitigation\nrisk\n"
        p = dc.build_heading_pattern("[4. Technical Plan]{.underline}", text)
        q = dc.build_heading_pattern("## Risk Mitigation", text)
        secs = parse_sections(text, [{"pattern": p, "id": "4"}, {"pattern": q, "id": "5"}])
        self.assertEqual(secs["4"]["body"], "plan")
        self.assertEqual(secs["5"]["body"], "risk")

    def test_contents_entry_skipped(self):
        from proposal_reviewer import parse_sections
        text = ("[TA3. Interop procedures \\*\\*3\n[12](#_Toc1)](#_Toc1)\n\n"
                "**TA3. Interop procedures**\nbody\n")
        p = dc.build_heading_pattern("**TA3. Interop procedures**", text)
        self.assertIsNotNone(p)
        secs = parse_sections(text, [{"pattern": p, "id": "4.3"}])
        self.assertEqual(secs["4.3"]["body"], "body")

    def test_dotted_contents_line_skipped(self):
        text = "TA3. Interop procedures ........ 12\n**TA3. Interop procedures**\nbody\n"
        self.assertIsNotNone(dc.build_heading_pattern("**TA3. Interop procedures**", text))

    def test_earlier_duplicate_lengthens(self):
        from proposal_reviewer import parse_sections
        head = ("**TA3. Interop procedures and the long tail of a heading that "
                "runs past sixty characters**")
        text = ("# 1 Aims\nTA3. Interop procedures and the long tail of a heading "
                "that runs\nmore\n" + head + "\nbody\n")
        p = dc.build_heading_pattern(head, text)
        self.assertIsNotNone(p)
        self.assertIn("characters", p)
        secs = parse_sections(text, [{"pattern": p, "id": "4.3"}])
        self.assertEqual(secs["4.3"]["body"], "body")

    def test_short_label_used_when_it_is_enough(self):
        head = ("**TA3. Interop procedures and the long tail of a heading that "
                "runs past sixty characters**")
        p = dc.build_heading_pattern(head, "# 1 Aims\n" + head + "\nbody\n")
        self.assertNotIn("characters", p)

    def test_earlier_identical_line_is_unmatchable(self):
        text = "TA3. Interop\nmore\n**TA3. Interop**\nbody\n"
        self.assertIsNone(dc.build_heading_pattern("**TA3. Interop**", text))

    def test_line_differing_only_in_whitespace_matches(self):
        # Models copy a heading line with its whitespace normalized: a double
        # space becomes one, a non-breaking space or a tab a plain space.
        from proposal_reviewer import parse_sections
        cases = [("##  PROJECT SUMMARY (field 7)", "## PROJECT SUMMARY (field 7)"),
                 ("**APPENDIX 4: DATA PLAN\xa0**", "**APPENDIX 4: DATA PLAN **"),
                 ("**APPENDIX\t3: EQUIPMENT**", "**APPENDIX 3: EQUIPMENT**")]
        for in_draft, copied in cases:
            with self.subTest(in_draft=in_draft):
                text = "# 1 Aims\nx\n" + in_draft + "\nbody\n"
                p = dc.build_heading_pattern(copied, text)
                self.assertIsNotNone(p)
                secs = parse_sections(text, [{"pattern": p, "id": "A"}])
                self.assertEqual(secs["A"]["body"], "body")
                cfg = {"section_headings": [{"line": copied, "id": "A"}]}
                self.assertEqual(dc.section_heading_problems(cfg, text), [])

    def test_whitespace_does_not_excuse_other_differences(self):
        text = "# 1 Aims\nx\n##  PROJECT SUMMARY (field 7)\nbody\n"
        self.assertIsNone(dc.build_heading_pattern("## PROJECT SUMMARY (field 8)", text))

    def test_earlier_line_differing_only_in_whitespace_is_unmatchable(self):
        text = "TA3.  Interop\nmore\n**TA3. Interop**\nbody\n"
        self.assertIsNone(dc.build_heading_pattern("**TA3. Interop**", text))

    def test_unmatchable_is_reported_by_id(self):
        text = "# 1 Aims\nx\n"
        self.assertIsNone(dc.build_heading_pattern("**Secret Plan Words**", text))
        cfg = {"section_headings": [{"line": "**Secret Plan Words**", "id": "4.3"}]}
        problems = dc.section_heading_problems(cfg, text)
        self.assertEqual(len(problems), 1)
        self.assertIn("id '4.3'", problems[0])
        self.assertNotIn("Secret", problems[0])
        self.assertNotIn("Plan", problems[0])

    def test_good_entries_raise_no_problem(self):
        text = "# 1 Aims\n**TA3. Interop**\nbody\n"
        cfg = {"section_headings": [{"line": "**TA3. Interop**", "id": "4.3"}]}
        self.assertEqual(dc.section_heading_problems(cfg, text), [])
        self.assertEqual(dc.section_heading_problems({"name": "x"}, text), [])

    def test_entry_missing_line_or_id_is_reported(self):
        text = "**TA3. Interop**\nbody\n"
        cfg = {"section_headings": [{"id": "4.3"}, {"line": "**TA3. Interop**"}, "x"]}
        problems = dc.section_heading_problems(cfg, text)
        self.assertEqual(len(problems), 3)
        self.assertTrue(all("`line` and `id`" in p for p in problems))
        self.assertFalse(any("Interop" in p for p in problems))

    def test_section_headings_is_a_mapping_key(self):
        self.assertIn("section_headings", dc.MAPPING_KEYS)
        old = {"name": "P", "criteria": []}
        new = dict(old, section_headings=[{"line": "x", "id": "1"}])
        self.assertEqual(dc.non_mapping_changes(old, new), [])

    def test_apply_rewrites_text(self):
        from proposal_reviewer import parse_sections
        draft = "# 1 Aims\nx\n**TA3. Interop procedures**\nbody\n"
        cfg_text = ("name: P  # the program\n"
                    "# patterns we wrote by hand\n"
                    "heading_patterns:\n"
                    "  - {pattern: '^Old', id: \"9\"}\n"
                    "section_headings:\n"
                    "  - line: \"**TA3. Interop procedures**\"\n"
                    "    id: \"4.3\"\n"
                    "criteria: []\n")
        out = dc.apply_section_headings(cfg_text, draft)
        self.assertNotIn("section_headings", out)
        self.assertIn("# the program", out)
        self.assertIn("# patterns we wrote by hand", out)
        self.assertIn("'^Old'", out)
        cfg = yaml.safe_load(out)
        self.assertEqual(cfg["heading_patterns"][0], {"pattern": "^Old", "id": "9"})
        self.assertEqual(cfg["heading_patterns"][1]["id"], "4.3")
        self.assertEqual(cfg["criteria"], [])
        secs = parse_sections(draft, cfg["heading_patterns"])
        self.assertEqual(secs["4.3"]["body"], "body")

    def test_apply_creates_heading_patterns(self):
        draft = "**TA1. Twins**\nbody\n"
        cfg_text = ("name: P\nsection_headings:\n- line: '**TA1. Twins**'\n  id: 4.1\n\n"
                    "# criteria follow\ncriteria: []\n")
        out = dc.apply_section_headings(cfg_text, draft)
        cfg = yaml.safe_load(out)
        self.assertNotIn("section_headings", cfg)
        self.assertEqual([h["id"] for h in cfg["heading_patterns"]], ["4.1"])
        self.assertIn("# criteria follow", out)
        self.assertEqual(cfg["criteria"], [])

    def test_apply_appends_to_a_flow_list(self):
        draft = "**TA1. Twins**\nbody\n"
        cfg_text = ("name: P\nheading_patterns: [{pattern: '^Old', id: '9'}]\n"
                    "section_headings: [{line: '**TA1. Twins**', id: '4.1'}]\n")
        cfg = yaml.safe_load(dc.apply_section_headings(cfg_text, draft))
        self.assertEqual([h["id"] for h in cfg["heading_patterns"]], ["9", "4.1"])
        self.assertNotIn("section_headings", cfg)

    def test_apply_quotes_an_apostrophe(self):
        import re
        draft = "# 1 Aims\nx\n**TA2. The Proposer's Plan**\nbody\n"
        cfg_text = ("name: P\nsection_headings:\n"
                    "  - {line: \"**TA2. The Proposer's Plan**\", id: \"4.2\"}\n")
        out = dc.apply_section_headings(cfg_text, draft)
        cfg = yaml.safe_load(out)
        pat = cfg["heading_patterns"][0]["pattern"]
        self.assertEqual(pat, dc.build_heading_pattern("**TA2. The Proposer's Plan**", draft))
        self.assertTrue(re.search(pat, "**TA2. The Proposer's Plan**"))
        again = yaml.safe_load(yaml.safe_dump(cfg))
        self.assertEqual(again, cfg)

    def test_revise_check_uses_the_replys_stop_marker(self):
        whole = "# 1 Aims\nx\n# Appendix\n**TA9. Extra**\nbody\n"
        old = {"name": "P", "criteria": [], "stop_marker": "Appendix"}
        check = dc.revise_validator(old, whole, old["stop_marker"])
        entry = [{"line": "**TA9. Extra**", "id": "9"}]
        self.assertEqual(len(check(dict(old, section_headings=entry))), 1)
        moved = dict(old, stop_marker="Nowhere", section_headings=entry)
        self.assertEqual(check(moved), [])
        self.assertEqual(dc.draft_for_reply(moved, whole, "Appendix"), whole)

    def test_draft_for_reply_falls_back_to_the_old_marker(self):
        whole = "a\n# Appendix\nb\n"
        bad = {"extends": "agencies/no-such-base.yaml", "stop_marker": "Nowhere"}
        self.assertEqual(dc.draft_for_reply(bad, whole, "Appendix"), "a\n")
        self.assertEqual(dc.draft_for_reply(None, whole, "Appendix"), "a\n")

    def test_apply_leaves_other_configs_alone(self):
        cfg_text = "name: P   # note\nheading_patterns:\n  - {pattern: '^A', id: '1'}\n"
        self.assertEqual(dc.apply_section_headings(cfg_text, "A\n"), cfg_text)


class TestMapWithSections(unittest.TestCase):
    """--revise maps a criterion with `sections`; the split into parts is gone."""
    PARENT = {"name": "Merit", "section": "*", "group": "G", "max": 40,
              "points_basis": "ours", "source": "Q", "look_for": "all"}

    def part(self, name, section, mx):
        return {"name": name, "section": section, "group": "G", "max": mx,
                "points_basis": "ours", "source": "Q", "look_for": "x",
                "parent": "Merit"}

    def test_split_parts_refused_now(self):
        old = {"name": "C", "criteria": [self.PARENT]}
        new = {"name": "C", "criteria": [self.part("Merit: TA1", "4.1", 25),
                                         self.part("Merit: TA2", "4.2", 15)]}
        problems = dc.non_mapping_changes(old, new)
        self.assertIn("criterion 'Merit' was removed", problems)
        self.assertIn("criterion 'Merit: TA1' was added", problems)
        self.assertIn("criterion 'Merit: TA2' was added", problems)

    def test_a_new_drop_is_a_change(self):
        old = {"extends": "agencies/arpa-h.yaml", "name": "P"}
        new = dict(old, criteria_drop=[{"id": "arpah.merit", "drop_reason": "x"}])
        self.assertEqual(dc.non_mapping_changes(old, new), ["`criteria_drop` was added"])

    def test_sections_change_allowed(self):
        old = {"name": "C", "criteria": [self.PARENT]}
        mapped = {k: v for k, v in self.PARENT.items() if k != "section"}
        mapped["sections"] = ["1", "2"]
        self.assertEqual(dc.non_mapping_changes(old, {"name": "C", "criteria": [mapped]}),
                         [])
        old = {"extends": "agencies/nsf.yaml", "name": "P"}
        new = dict(old, criteria_override={"b.x": {"sections": ["1", "2"]}})
        self.assertEqual(dc.non_mapping_changes(old, new), [])

    def test_section_groups_is_a_mapping_change(self):
        old = {"name": "C", "section_groups": {"1": "G"}}
        new = {"name": "C", "section_groups": {"1": "G", "4": "G"}}
        self.assertEqual(dc.non_mapping_changes(old, new), [])

    def test_bad_rows(self):
        report = (
            "Config: P\n"
            " section  found   words    chars  criterion\n"
            "       1    yes     120      700  Aims (/10)\n"
            "       9     NO       0        0  Overall plan (/20)\n"
            "     4.1    yes    5000    30000  Merit (/40) [1/2]  ⚠ TRUNCATED\n"
            "     4.2    yes     300     1800  Merit (/40) [2/2]\n"
            "\nModel calls per model: 4\n"
            "  Merit: 2 sections in 2 calls\n")
        self.assertEqual(dc.bad_rows(report),
                         ["Overall plan: section 9 NO", "Merit: section 4.1 TRUNCATED"])
        self.assertEqual(dc.bad_rows("Model calls per model: 1\n"), [])

    def test_bad_rows_include_unread_sections(self):
        report = ("       1    yes     120      700  Aims (/10)\n"
                  "\nModel calls per model: 1\n"
                  "\nSections no criterion reads: ['10', '5']\n")
        self.assertEqual(dc.bad_rows(report), [
            "section 10: no criterion reads it; map it, or list it in unscored_sections",
            "section 5: no criterion reads it; map it, or list it in unscored_sections"])

    def test_unread_sections_beside_a_whole_document_criterion_are_not_bad(self):
        report = "\nSections no criterion reads (whole-document criteria aside): ['5']\n"
        self.assertEqual(dc.bad_rows(report), [])

    def test_model_written_pattern_that_misses_its_heading_is_refused(self):
        draft = "# 1 Aims\nx\n## TA1. Digital twins\nbody\n"
        old = {"name": "P", "criteria": []}
        check = dc.revise_validator(old, draft, None)
        bad = dict(old, heading_patterns=[{"pattern": r"^TA1\. Digital", "id": "4.1"}])
        problems = check(bad)
        self.assertEqual(len(problems), 1)
        self.assertIn("heading_patterns entry for id '4.1'", problems[0])
        self.assertIn("section_headings", problems[0])
        self.assertNotIn("Digital", problems[0])
        good = dict(old, heading_patterns=[{"pattern": r"^#+\s*TA1\. Digital", "id": "4.1"}])
        self.assertEqual(check(good), [])

    def test_pattern_whose_first_match_is_body_text_is_refused(self):
        draft = "# 1 Aims\nThe TA1 team will build it.\n## TA1. Digital twins\nbody\n"
        old = {"name": "P", "criteria": []}
        check = dc.revise_validator(old, draft, None)
        problems = check(dict(old, heading_patterns=[{"pattern": "TA1", "id": "4.1"}]))
        self.assertEqual(len(problems), 1)
        self.assertIn("not a heading line", problems[0])

    def test_broken_pattern_for_a_section_found_by_number_is_let_pass(self):
        # A pattern that misses is harmless when the parser finds the section by
        # its number anyway; refusing it could leave the revision no usable reply.
        draft = "# 1 Aims\nx\n# 3. Gantt Chart Timeline\ny\n"
        old = {"name": "P", "criteria": []}
        check = dc.revise_validator(old, draft, None)
        reply = dict(old, heading_patterns=[{"pattern": "^Gantt Chart Timeline", "id": "3"}])
        self.assertEqual(check(reply), [])

    def test_unchanged_patterns_are_not_rechecked(self):
        draft = "# 1 Aims\nx\n"
        old = {"name": "P", "criteria": [],
               "heading_patterns": [{"pattern": "^Nowhere$", "id": "9"}]}
        check = dc.revise_validator(old, draft, None)
        self.assertEqual(check(dict(old)), [])

    def test_revise_prompt_names_unscored_sections_and_forbids_own_patterns(self):
        _, revise, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        flat = " ".join(revise.split())
        self.assertIn("unscored_sections", flat)
        self.assertIn("Do not write `heading_patterns` yourself", flat)

    def test_drafting_prompts_map_spanning_criteria_with_sections(self):
        draft, revise, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        for prompt in (draft, extend):
            flat = " ".join(prompt.split())
            self.assertIn("lists them in `sections`", flat)
            self.assertIn('`section: "*"`', flat)
            self.assertNotIn("its own criterion and section", flat)

    def test_extend_prompt_keeps_base_criteria_whole(self):
        _, _, extend = dc.load_prompts(dc.PROMPT_DOC.read_text())
        flat = " ".join(extend.split())
        self.assertIn("Add sub-criteria beside a broad base criterion", flat)
        self.assertNotIn("divided into sub-criteria", flat)
        self.assertNotIn("or `look_for`", flat)
        self.assertIn("never its `look_for`", flat)
        self.assertIn("compare the base criterion and its sub-criteria together", flat)
        self.assertIn("set the base criterion's `max` to its `keep` value", flat)

    def _shared(self, base_max, shares):
        crits = "".join(
            f"""  - section: "*"
    name: "Merit part {i}"
    max: {m}
    group: "Criterion 1: Overall Scientific and Technical Merit"
    look_for: "x"
    source: "q"
    points_basis: ours
""" for i, m in enumerate(shares))
        text = ("extends: agencies/arpa-h.yaml\nname: t\n"
                f"criteria_override:\n  arpah.merit:\n    max: {base_max}\n"
                "criteria:\n" + crits)
        cfg = cl.resolve_extends(yaml.safe_load(text))
        return dc.check_config(cfg)

    def test_shared_criterion_keeps_its_group_total(self):
        errors, warnings = self._shared(20, [12, 10, 8])
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_shared_criterion_short_of_its_points_warns(self):
        errors, warnings = self._shared(20, [12, 10, 6])
        self.assertEqual(errors, [])
        self.assertTrue(any("Overall Scientific" in w and "sum to 48" in w
                            for w in warnings), warnings)

    def test_revise_prompt_is_short(self):
        _, revise, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
        flat = " ".join(revise.split())
        self.assertIn("section_headings", flat)
        self.assertIn("sections:", flat)
        self.assertIn('id: "4.10"', flat)
        for gone in ("parent:", "split into section-mapped parts",
                     "must sum to the parent", "max_section_chars / 4"):
            self.assertNotIn(gone, flat)
        text = " ".join(dc.revise_user_prompt(revise, "DRY", "name: x", [], "S").split())
        self.assertNotIn("replaced by parts", text)
        self.assertIn("`sections`", text)
        self.assertIn("`section_headings`", text)

    def test_unquoted_id_is_a_problem(self):
        text = "# 1 Aims\n**TA3. Interop**\nbody\n"
        cfg = {"section_headings": [{"line": "**TA3. Interop**", "id": 4.1}]}
        problems = dc.section_heading_problems(cfg, text)
        self.assertEqual(len(problems), 1)
        self.assertIn("quote", problems[0])
        self.assertIn("4.1", problems[0])


REVISE_OLD = """\
name: "P"
models: ["uva:Kimi K2.5", "uva:Kimi K2.5"]
section_totals:
  "Approach": 30
criteria:
  - section: "1"
    name: "Aims"
    max: 10
    look_for: "Clear aims."
    group: "Approach"
  - section: "*"
    name: "Overall"
    max: 20
    look_for: "Coherent plan."
    group: "Approach"
"""
REVISE_DRAFT = "# 1 Aims\nWe aim high.\n# 2 Plan\nWe plan well.\n"


class TestReviseRetry(unittest.TestCase):
    """After the reply is built, a dry run with bad rows earns one more call."""

    def reply(self, overall):
        return ("```yaml\n" + REVISE_OLD.replace('section: "*"', overall) + "```\nnotes")

    def run_revise(self, replies):
        prompts = []
        chat = scripted(replies, prompts)
        with tempfile.TemporaryDirectory() as d:
            cfg_path, draft = Path(d) / "p.yaml", Path(d) / "draft.md"
            cfg_path.write_text(REVISE_OLD)
            draft.write_text(REVISE_DRAFT)
            argv = ["draft_config.py", "--revise", str(cfg_path), "--proposal", str(draft)]
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(dc.providers, "make_chat_fn", return_value=chat), \
                    mock.patch.object(dc.providers, "load_dotenv"), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                dc.main()
            return prompts, yaml.safe_load(cfg_path.read_text()), out.getvalue()

    def test_revise_retries_once_on_bad_rows(self):
        prompts, written, _ = self.run_revise([
            self.reply('section: "9"'), self.reply('sections: ["1", "2"]'),
            self.reply('section: "8"')])
        self.assertEqual(len(prompts), 2)
        self.assertIn("The previous reply left these rows unresolved:", prompts[1])
        self.assertIn("Overall: section 9 NO", prompts[1])
        self.assertNotIn("unresolved", prompts[0])
        self.assertEqual(written["criteria"][1]["sections"], ["1", "2"])

    def test_retry_carries_the_first_reply_and_its_dry_run(self):
        prompts, _, _ = self.run_revise([
            self.reply('section: "9"'), self.reply('sections: ["1", "2"]')])
        retry = prompts[1]
        self.assertIn('section: "9"', retry)                 # the first reply's config
        self.assertIn("Overall (/20)", retry)                # its dry-run rows
        first_row = [l for l in retry.splitlines() if "Overall (/20)" in l]
        self.assertTrue(any(re.match(r"^ *9 +NO +", l) for l in first_row), first_row)
        self.assertLess(retry.index('section: "9"'),
                        retry.index("The previous reply left these rows unresolved:"))
        self.assertIn("Overall: section 9 NO", retry)
        # The original config and its dry run (section "*") are replaced.
        self.assertNotIn('section: "*"', retry.split("=== FILE:")[0])
        self.assertFalse([l for l in retry.splitlines()
                          if re.match(r"^ *\* +yes +", l)])
        self.assertEqual(retry.count("The previous reply left these rows"), 1)
        self.assertIn("previous reply", retry)

    def test_no_retry_when_rows_are_clean(self):
        prompts, written, _ = self.run_revise([self.reply('section: "2"'),
                                               self.reply('section: "9"')])
        self.assertEqual(len(prompts), 1)
        self.assertEqual(written["criteria"][1]["section"], "2")

    def test_keeps_the_better_reply_and_never_asks_a_third_time(self):
        prompts, written, _ = self.run_revise([
            self.reply('section: "9"'), self.reply('sections: ["8", "7"]'),
            self.reply('section: "2"')])
        self.assertEqual(len(prompts), 2)
        self.assertEqual(written["criteria"][1]["section"], "9")

    def test_a_tie_keeps_the_second_reply(self):
        prompts, written, _ = self.run_revise([
            self.reply('section: "9"'), self.reply('section: "8"'),
            self.reply('section: "2"')])
        self.assertEqual(len(prompts), 2)
        self.assertEqual(written["criteria"][1]["section"], "8")


REQ_SOL = ("Proposals must describe the technical risks. Teams will take part in the "
           "connect-a-thon. Use 11-point font.\n")
REQ_LIST = ("Here is the list:\n1. Describe the technical risks \"technical risks\"\n"
            "2. Take part in the connect-a-thon\n3. Use 11-point font\n"
            "4. Name a project manager\n5. Give a budget justification\n")
REQ_CONFIG = REVISE_OLD.replace('"Clear aims."', '"Clear aims and the technical risks."')


def audit_reply(*entries):
    return "```yaml\n" + "".join(entries) + "```"


A_R1 = "- item: R1\n  scored_by: Aims\n  words: \"the technical risks\"\n"
A_R2 = "- item: R2\n  not_scored: \"missing from the configuration\"\n"
A_R3 = "- item: R3\n  not_scored: \"submission format\"\n"
A_R4 = "- item: R4\n  scored_by: Overall\n  words: \"a named project manager\"\n"
A_R5 = "- item: R5\n  not_scored: \"scored from a separate document\"\n"


class TestRequirementsInDraft(unittest.TestCase):
    """main() drafting with the requirement list and its audit, on a fake model
    that answers by which step is calling it."""

    def run_draft(self, list_reply=REQ_LIST, audits=(), extra_args=(), template=None,
                  template_positional=False):
        calls = []
        audits = list(audits)

        def chat(model, system, user, timeout=None, num_ctx=None):
            calls.append((system, user))
            if system == dc.requirements.LIST_SYSTEM:
                return list_reply
            if system == dc.requirements.AUDIT_SYSTEM:
                return audits.pop(0)
            return "```yaml\n" + REQ_CONFIG + "```\ndrafting notes"

        with tempfile.TemporaryDirectory() as d:
            sol, cfg_path = Path(d) / "sol.txt", Path(d) / "p.yaml"
            sol.write_text(REQ_SOL)
            argv = ["draft_config.py", str(sol), "--out", str(cfg_path), "--no-base",
                    *extra_args]
            if template is not None:
                tp = Path(d) / "template.md"
                tp.write_text(template)
                argv += ["--template", str(tp)]
                if template_positional:
                    argv.insert(2, str(tp))
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(dc.providers, "make_chat_fn", return_value=chat), \
                    mock.patch.object(dc.providers, "load_dotenv"), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                dc.main()
            notes = cfg_path.with_name("p.notes.md").read_text()
        return calls, notes, err.getvalue()

    def kinds(self, calls):
        return ["list" if s == dc.requirements.LIST_SYSTEM else
                "audit" if s == dc.requirements.AUDIT_SYSTEM else "draft"
                for s, _ in calls]

    def test_list_goes_to_drafting_and_every_item_is_in_the_notes(self):
        calls, notes, err = self.run_draft(
            audits=[audit_reply(A_R1, A_R2, A_R3, A_R4, A_R5)])
        kinds = self.kinds(calls)
        self.assertEqual(kinds[0], "list")
        self.assertEqual(kinds[-1], "audit")
        draft_prompt = calls[kinds.index("draft")][1]
        self.assertIn(dc.requirements.DRAFT_NOTE, draft_prompt)
        self.assertIn("R2. Take part in the connect-a-thon", draft_prompt)
        self.assertIn("## Requirements", notes)
        self.assertIn("Scored: 1. Not scored: 3. To check: 1. Not accounted for: 0.",
                      notes)
        self.assertIn("R4. Name a project manager", notes)
        self.assertIn("not in Overall's look_for", notes)
        self.assertIn("check: requirements: 3 not scored, 1 to check, "
                      "0 not accounted for, of 5", err)

    def test_missing_items_are_asked_for_once_more(self):
        calls, notes, _ = self.run_draft(
            audits=[audit_reply(A_R1, A_R2, A_R3), audit_reply(A_R4, A_R5)])
        audits = [u for s, u in calls if s == dc.requirements.AUDIT_SYSTEM]
        self.assertEqual(len(audits), 2)
        self.assertIn("R4. Name a project manager", audits[1])
        self.assertNotIn("R1. Describe", audits[1])
        self.assertIn("Not accounted for: 0.", notes)

    def test_still_missing_after_the_second_call_is_listed(self):
        _, notes, err = self.run_draft(
            audits=[audit_reply(A_R1, A_R2, A_R3), audit_reply(A_R4)])
        self.assertIn("### Not accounted for\n\n- R5. Give a budget justification",
                      notes)
        self.assertIn("1 not accounted for", err)

    def test_unreadable_audit_leaves_every_item_unaccounted(self):
        _, notes, _ = self.run_draft(audits=["no list", "still no list"])
        self.assertIn("Not accounted for: 5.", notes)
        self.assertIn("The audit was incomplete: the audit reply had no readable list",
                      notes)
        self.assertIn("The unreadable audit reply is in p.audit.txt.", notes)

    def test_short_list_drafts_without_it(self):
        calls, notes, err = self.run_draft(list_reply="1. Only one item\n")
        self.assertNotIn("audit", self.kinds(calls))
        draft_prompt = calls[self.kinds(calls).index("draft")][1]
        self.assertNotIn(dc.requirements.DRAFT_NOTE, draft_prompt)
        self.assertIn("could not be made: the model returned 1 numbered item(s)", notes)
        self.assertIn("No list from the model: the model returned 1 numbered item(s)", err)

    TEMPLATE = "# Technical Plan\nDescribe it.\n# Risk Mitigation and Alternative Approaches\n"

    def test_template_headings_join_the_list_word_for_word(self):
        calls, notes, err = self.run_draft(template=self.TEMPLATE, audits=[audit_reply(
            A_R1, A_R2, A_R3, A_R4, A_R5,
            "- item: R6\n  not_scored: \"missing\"\n",
            "- item: R7\n  not_scored: \"missing\"\n")])
        draft_prompt = calls[self.kinds(calls).index("draft")][1]
        self.assertIn('R7. The proposal template asks for a section: "Risk Mitigation '
                      'and Alternative Approaches"', draft_prompt)
        self.assertIn("=== FILE: solicitation (template.md) ===", draft_prompt)
        self.assertIn('- R7. The proposal template asks for a section: "Risk '
                      'Mitigation and Alternative Approaches"', notes)
        self.assertIn("7 items, 2 of them template headings", err)

    def test_template_given_twice_is_read_once(self):
        calls, _, _ = self.run_draft(template=self.TEMPLATE, template_positional=True,
                                     audits=[audit_reply(A_R1)] * 2)
        draft_prompt = calls[self.kinds(calls).index("draft")][1]
        self.assertEqual(draft_prompt.count("=== FILE: solicitation (template.md) ==="), 1)

    def test_template_items_stay_when_the_model_list_fails(self):
        calls, notes, _ = self.run_draft(
            list_reply="nothing", template=self.TEMPLATE,
            audits=[audit_reply("- item: R1\n  not_scored: \"x\"\n",
                                "- item: R2\n  not_scored: \"x\"\n")])
        self.assertIn("audit", self.kinds(calls))
        self.assertIn('R1. The proposal template asks for a section: "Technical Plan"',
                      notes)
        self.assertIn("the items above are the template's headings only", notes)

    def test_template_without_headings_is_noted(self):
        _, notes, err = self.run_draft(template="Plain prose only.\n",
                                       audits=[audit_reply(A_R1, A_R2, A_R3, A_R4, A_R5)])
        self.assertIn("no section headings were found in the template", notes)
        self.assertIn("no section headings were found", err)

    def test_no_requirements_flag_skips_both_calls(self):
        calls, notes, _ = self.run_draft(extra_args=["--no-requirements"])
        self.assertEqual(set(self.kinds(calls)), {"draft"})
        self.assertNotIn("## Requirements", notes)


class TestReviseKeepsDraftingNotes(unittest.TestCase):
    def test_revise_adds_to_the_notes(self):
        chat = scripted([TestReviseRetry.reply(self, 'sections: ["1", "2"]')])
        with tempfile.TemporaryDirectory() as d:
            cfg_path, draft = Path(d) / "p.yaml", Path(d) / "draft.md"
            cfg_path.write_text(REVISE_OLD)
            draft.write_text(REVISE_DRAFT)
            notes = Path(d) / "p.notes.md"
            notes.write_text("# Notes from m on p.yaml\n\n## Requirements\n\nR1 kept\n")
            argv = ["draft_config.py", "--revise", str(cfg_path), "--proposal", str(draft)]
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(dc.providers, "make_chat_fn", return_value=chat), \
                    mock.patch.object(dc.providers, "load_dotenv"), \
                    contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                dc.main()
            body = notes.read_text()
        self.assertTrue(body.startswith("# Notes from m on p.yaml"))
        self.assertIn("R1 kept", body)
        self.assertIn("\n---\n\n# Revision notes from ", body)
        self.assertLess(body.index("R1 kept"), body.index("# Revision notes"))

    def test_draft_replaces_old_notes(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "c.yaml"
            out.with_name("c.notes.md").write_text("old draft notes")
            np = dc.write_outputs(out, GOOD, "new", "m")
            self.assertNotIn("old draft notes", np.read_text())


if __name__ == "__main__":
    unittest.main()
