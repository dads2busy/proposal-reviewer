"""Drafting checks configs/ for a config that names the same solicitation number.

Cases (the full table, each tested below):
  numbers in the solicitation   configs naming one   --force   result
  none                          -                    -         drafts; says it could not check
  some                          none                 -         drafts
  some                          one or more          no        stops before any model call, lists them
  some                          one or more          yes       drafts; lists them
A drafted config starts with "# Solicitation: ..." so a later draft finds it, and
--revise keeps that line when the model's reply leaves it out.
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import draft_config as dc
from test_draft_config import REQ_CONFIG, REQ_SOL, REVISE_DRAFT, REVISE_OLD, scripted


class TestSolicitationNumbers(unittest.TestCase):
    def test_each_sponsor_format(self):
        cases = {
            "DE-FOA-0003612": "DE-FOA-0003612",
            "Program Solicitation NSF 25-545": "NSF 25-545",
            "NSF25-545": "NSF25-545",
            "PA-25-301": "PA-25-301",
            "PAR-26-104": "PAR-26-104",
            "RFA-CA-26-001": "RFA-CA-26-001",
            "HT942526PRMRPDA": "HT942526PRMRPDA",
            "HT9425-26-PRMRP-DA": "HT9425-26-PRMRP-DA",
            "CDC-RFA-IP-26-0102": "CDC-RFA-IP-26-0102",
        }
        for text, number in cases.items():
            self.assertEqual(dc.solicitation_numbers(f"Notice {text} for X"), [number], text)

    def test_none_found(self):
        self.assertEqual(dc.solicitation_numbers("Innovative Solutions Opening, IGoR"), [])

    def test_pappg_number_is_not_a_solicitation(self):
        self.assertEqual(dc.solicitation_numbers("See the PAPPG (NSF 24-1)."), [])

    def test_same_number_written_two_ways_is_listed_once(self):
        self.assertEqual(
            dc.solicitation_numbers("HT9425-26-PRMRP-DA ... HT942526PRMRPDA ... DE-FOA-0003600"),
            ["HT9425-26-PRMRP-DA", "DE-FOA-0003600"])


class TestConfigsNaming(unittest.TestCase):
    def test_finds_configs_by_number_and_skips_bases_and_backups(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "agencies").mkdir()
            (root / "a.yaml").write_text("# DE-FOA-0003612 (Genesis), Focus Area C\nname: x\n")
            (root / "b.yaml").write_text('name: "DOE DE-FOA-0003612 Genesis 16A"\n')
            (root / "c.yaml").write_text('name: "CDC-RFA-IP-26-0102"\n')
            (root / "agencies" / "doe.yaml").write_text("# DE-FOA-0003612\n")
            (root / "a.yaml.bak").write_text("# DE-FOA-0003612\n")
            found = dc.configs_naming(["DE-FOA-0003612"], root)
        self.assertEqual(sorted(p.name for p in found), ["a.yaml", "b.yaml"])

    def test_matches_the_number_written_another_way(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "dmd.yaml").write_text("# Solicitation: HT9425-26-PRMRP-DA\n")
            found = dc.configs_naming(["HT942526PRMRPDA"], Path(d))
        self.assertEqual([p.name for p in found], ["dmd.yaml"])

    def test_nothing_found(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.yaml").write_text("name: x\n")
            self.assertEqual(dc.configs_naming(["DE-FOA-0003612"], Path(d)), [])
            self.assertEqual(dc.configs_naming([], Path(d)), [])


class TestSolicitationLine(unittest.TestCase):
    def test_line(self):
        self.assertEqual(dc.solicitation_line(["DE-FOA-0003612", "NSF 25-545"]),
                         "# Solicitation: DE-FOA-0003612, NSF 25-545\n")
        self.assertEqual(dc.solicitation_line([]), "")

    def test_revise_carries_the_line_when_the_reply_drops_it(self):
        old = "# Solicitation: DE-FOA-0003612\nname: x\n"
        self.assertEqual(dc.carry_solicitation_line(old, "name: y\n"),
                         "# Solicitation: DE-FOA-0003612\nname: y\n")

    def test_revise_leaves_a_reply_that_kept_it(self):
        old = "# Solicitation: DE-FOA-0003612\nname: x\n"
        new = "# Solicitation: DE-FOA-0003612\nname: y\n"
        self.assertEqual(dc.carry_solicitation_line(old, new), new)

    def test_revise_of_a_config_without_the_line(self):
        self.assertEqual(dc.carry_solicitation_line("name: x\n", "name: y\n"), "name: y\n")


NUMBERED_SOL = "Funding Opportunity DE-FOA-0009999\n\n" + REQ_SOL


class TestDraftingChecksConfigs(unittest.TestCase):
    """Through main(), with configs/ replaced by a temporary directory."""

    def run_draft(self, sol_text, existing=None, extra_args=()):
        calls = []

        def chat(model, system, user, timeout=None, num_ctx=None):
            calls.append(system)
            return "```yaml\n" + REQ_CONFIG + "```\ndrafting notes"

        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as cfgs:
            if existing:
                (Path(cfgs) / "old.yaml").write_text(existing)
            sol, out_path = Path(d) / "sol.txt", Path(d) / "p.yaml"
            sol.write_text(sol_text)
            argv = ["draft_config.py", str(sol), "--out", str(out_path), "--no-base",
                    "--no-requirements", *extra_args]
            err = io.StringIO()
            code = None
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(dc.config_loader, "CONFIGS_DIR", Path(cfgs)), \
                    mock.patch.object(dc.providers, "make_chat_fn", return_value=chat), \
                    mock.patch.object(dc.providers, "load_dotenv"), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                try:
                    dc.main()
                except SystemExit as e:
                    code = e.code
            written = out_path.read_text() if out_path.exists() else None
        return calls, written, err.getvalue(), code

    def test_no_number_drafts_and_says_it_could_not_check(self):
        calls, written, err, code = self.run_draft(REQ_SOL)
        self.assertIsNone(code)
        self.assertTrue(calls)
        self.assertIn("No solicitation number found", err)
        self.assertFalse(written.startswith("# Solicitation:"))

    def test_number_without_a_config_drafts_and_records_the_number(self):
        calls, written, err, code = self.run_draft(NUMBERED_SOL, existing="name: other\n")
        self.assertIsNone(code)
        self.assertTrue(written.startswith("# Solicitation: DE-FOA-0009999\n"))

    def test_existing_config_stops_before_any_model_call(self):
        calls, written, err, code = self.run_draft(
            NUMBERED_SOL, existing="# Solicitation: DE-FOA-0009999\nname: old\n")
        self.assertEqual(calls, [])
        self.assertIsNone(written)
        self.assertIsInstance(code, str)
        self.assertIn("old.yaml", code)
        self.assertIn("DE-FOA-0009999", code)
        self.assertIn("--force", code)

    def test_force_drafts_anyway_and_lists_them(self):
        calls, written, err, code = self.run_draft(
            NUMBERED_SOL, existing="# Solicitation: DE-FOA-0009999\nname: old\n",
            extra_args=["--force"])
        self.assertIsNone(code)
        self.assertTrue(calls)
        self.assertIn("old.yaml", err)
        self.assertTrue(written.startswith("# Solicitation: DE-FOA-0009999\n"))


class TestReviseKeepsTheLine(unittest.TestCase):
    def test_line_survives_a_revise(self):
        reply = "```yaml\n" + REVISE_OLD.replace('section: "*"', 'sections: ["1", "2"]') + "```\nn"
        with tempfile.TemporaryDirectory() as d:
            cfg_path, draft = Path(d) / "p.yaml", Path(d) / "draft.md"
            cfg_path.write_text("# Solicitation: DE-FOA-0009999\n" + REVISE_OLD)
            draft.write_text(REVISE_DRAFT)
            argv = ["draft_config.py", "--revise", str(cfg_path), "--proposal", str(draft)]
            with mock.patch.object(sys, "argv", argv), \
                    mock.patch.object(dc.providers, "make_chat_fn",
                                      return_value=scripted([reply])), \
                    mock.patch.object(dc.providers, "load_dotenv"), \
                    contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                dc.main()
            self.assertTrue(cfg_path.read_text().startswith("# Solicitation: DE-FOA-0009999\n"))


if __name__ == "__main__":
    unittest.main()
