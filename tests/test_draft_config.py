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
    def test_doc_holds_both_prompts(self):
        draft, revise = dc.load_prompts(dc.PROMPT_DOC.read_text())
        self.assertIn("Take the rubric from the solicitation only", draft)
        self.assertIn(dc.DRYRUN_PLACEHOLDER, revise)
        self.assertNotIn("## Follow-up", draft)

    def test_wrong_number_of_rules_is_an_error(self):
        with self.assertRaises(dc.DraftError):
            dc.load_prompts("intro\n---\nonly one prompt\n---\n")

    def test_revise_prompt_fills_in_dry_run(self):
        _, revise = dc.load_prompts(dc.PROMPT_DOC.read_text())
        text = dc.revise_user_prompt(revise, "DRYRUN-OUTPUT", "name: x",
                                     ["# 1. Intro"], "SCHEMA")
        self.assertIn("DRYRUN-OUTPUT", text)
        self.assertNotIn(dc.DRYRUN_PLACEHOLDER, text)
        self.assertIn("# 1. Intro", text)
        self.assertIn("SCHEMA", text)

    def test_draft_prompt_attaches_every_file(self):
        draft, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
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

        text, notes, warnings = dc.ask_for_config(chat, "m", "PROMPT")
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

        text, _, warnings = dc.ask_for_config(chat, "m", "PROMPT")
        self.assertEqual(warnings, [])
        self.assertIn("sum to 30", prompts[1])
        self.assertEqual(yaml.safe_load(text)["section_totals"]["Approach"], 30)

    def test_keeps_the_usable_first_reply_when_the_retry_is_worse(self):
        off = GOOD.replace('"Approach": 30', '"Approach": 25')
        replies = [f"```yaml\n{off}```", "no yaml at all"]

        def chat(model, system, user, timeout=None, num_ctx=None):
            return replies.pop(0)

        text, _, warnings = dc.ask_for_config(chat, "m", "PROMPT")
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


if __name__ == "__main__":
    unittest.main()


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
                text, _, _ = dc.ask_for_config(chat, "m", "PROMPT")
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
