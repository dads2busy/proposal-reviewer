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
       "Applicants must describe the community partners and the role each will play.")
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

    def test_no_solicitation_text_skips_trace(self):
        chat = scripted([f"```yaml\n{GOOD}```"])
        _, _, _, trace = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertIsNone(trace)

    def test_unknown_base_id_earns_retry(self):
        base = ('name: Base\nmodels: ["a", "b"]\ncriteria:\n'
                '  - {id: aims, section: "1", name: A, max: 5, look_for: la}\n')
        bad = ('name: C\nextends: agencies/b.yaml\ncriteria_override:\n'
               '  nope: {max: 9}\n')
        good = 'name: C\nextends: agencies/b.yaml\n'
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
             child["criteria"][0]["source"]])
        res = tc.check_trace(child, passage)
        self.assertEqual(res.errors, [])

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


if __name__ == "__main__":
    unittest.main()
