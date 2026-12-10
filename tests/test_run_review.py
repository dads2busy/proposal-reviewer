"""run_review.sh asks config_loader.py two questions about a config; test the same
command line the script runs."""
import os
import site
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LOADER = REPO / "config_loader.py"

BASE = """\
name: Base
providers:
  uva: {kind: openai, base_url: "https://example.org/api/", api_key_env: K}
criteria:
  - {id: a, section: "1", name: A, max: 3, look_for: la}
"""


def run(*args):
    return subprocess.run([sys.executable, str(LOADER), *args],
                          capture_output=True, text=True)


class TestLoaderCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, name, text):
        p = self.dir / name
        p.write_text(text)
        return str(p)

    def test_uva_provider_found_in_base(self):
        own = self.write("own.yaml", BASE)
        self.assertEqual(run("--has-provider", "uva", own).returncode, 0)
        none = self.write("none.yaml", "name: X\ncriteria: []\n")
        self.assertEqual(run("--has-provider", "uva", none).returncode, 1)

    def test_uva_provider_found_through_extends(self):
        agencies = REPO / "configs" / "agencies"
        made = not agencies.exists()
        agencies.mkdir(exist_ok=True)
        base = agencies / "zz-test-base.yaml"
        base.write_text(BASE)
        try:
            child = self.write("child.yaml",
                               "name: C\nextends: agencies/zz-test-base.yaml\n")
            self.assertEqual(run("--has-provider", "uva", child).returncode, 0)
        finally:
            base.unlink()
            if made:
                agencies.rmdir()

    def test_unverified_trace_refused(self):
        cfg = self.write("u.yaml", BASE + "  - {id: b, section: '2', name: B, max: 2,"
                         " look_for: lb, trace: unverified}\n")
        r = run("--unverified", cfg)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.split("\n")[0], "B")

    def test_no_unverified_passes(self):
        cfg = self.write("ok.yaml", BASE)
        r = run("--unverified", cfg)
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_non_mapping_yaml_exits_2(self):
        cfg = self.write("list.yaml", "- a\n- b\n")
        for flag in (["--unverified"], ["--has-provider", "uva"]):
            r = run(*flag, cfg)
            self.assertEqual(r.returncode, 2)
            self.assertIn("not a mapping", r.stderr)

    def test_config_error_exits_2(self):
        cfg = self.write("bad.yaml", "name: C\nextends: agencies/nope.yaml\n")
        for flag in (["--unverified"], ["--has-provider", "uva"]):
            r = run(*flag, cfg)
            self.assertEqual(r.returncode, 2)
            self.assertIn("base config not found", r.stderr)


SCRIPT = REPO / "run_review.sh"
PROPOSAL = "# 1 Aims\nWe will study the thing in depth.\n"
CFG = """\
name: Gate test
models: ["gemma3:27b", "qwen2.5:32b"]
criteria:
  - {id: a, section: "1", name: Aims, max: 5, look_for: la}
  - {id: m, section: "9", name: Missing, max: 5, look_for: lm}
  - {id: u, section: "1", name: Weak, max: 5, look_for: lu, trace: unverified}
  - {id: v, section: "1", name: Shaky, max: 5, look_for: lv, trace: unverified}
"""


class TestSubmitGates(unittest.TestCase):
    """Run run_review.sh itself with `module` and `sbatch` stubbed, in --ollama mode
    (no UVA call), so each gate before submission can be seen to refuse or pass."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        home = self.dir / "home"
        (home / ".local" / "bin").mkdir(parents=True)
        ollama = home / ".local" / "bin" / "ollama"
        ollama.write_text("#!/bin/sh\n")
        ollama.chmod(ollama.stat().st_mode | stat.S_IXUSR)
        lib = home / ".ollama/models/manifests/registry.ollama.ai/library"
        for d, f in (("gemma3", "27b"), ("qwen2.5", "32b")):
            (lib / d).mkdir(parents=True)
            (lib / d / f).write_text("{}")
        bindir = self.dir / "bin"
        bindir.mkdir()
        self.marker = self.dir / "sbatch-called"
        sbatch = bindir / "sbatch"
        self.job = self.dir / "job.sh"
        sbatch.write_text(f"#!/bin/sh\ncat >'{self.job}'\ntouch '{self.marker}'\n"
                          "echo 4242\n")
        sbatch.chmod(sbatch.stat().st_mode | stat.S_IXUSR)
        self.home, self.bindir = home, bindir
        self.proposal = self.dir / "proposal.md"
        self.proposal.write_text(PROPOSAL)

    def submit(self, cfg_text, *flags, files=None):
        cfg = self.dir / "cfg.yaml"
        cfg.write_text(cfg_text)
        env = dict(os.environ, HOME=str(self.home),
                   PYTHONUSERBASE=site.getuserbase(),
                   PATH=f"{self.bindir}:{os.environ['PATH']}")
        names = " ".join(f'"{f}"' for f in (files or [self.proposal]))
        cmd = ('module() { :; }; export -f module; '
               f'bash "{SCRIPT}" {names} "{cfg}" --ollama '
               '--account acct ' + " ".join(flags))
        return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True,
                              env=env)

    def test_no_row_refused_without_force(self):
        r = self.submit(CFG.replace("trace: unverified", "x: 1"))
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("found no section", r.stderr)
        self.assertFalse(self.marker.exists())

    def test_listed_section_missing_refused(self):
        cfg = CFG.replace("trace: unverified", "x: 1").replace(
            '{id: m, section: "9", name: Missing,',
            '{id: m, sections: ["1", "9"], group: G, name: Missing,')
        r = self.submit(cfg)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("found no section", r.stderr)
        self.assertFalse(self.marker.exists())

    def test_no_row_submits_with_force(self):
        r = self.submit(CFG.replace("trace: unverified", "x: 1"), "--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Submitting anyway", r.stdout)
        self.assertTrue(self.marker.exists())

    def test_unverified_refused_and_every_name_indented(self):
        r = self.submit(CFG.replace('section: "9"', 'section: "1"'))
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("trace: unverified", r.stderr)
        self.assertIn("\n      Weak\n      Shaky\n", r.stdout)
        self.assertFalse(self.marker.exists())

    def test_unverified_submits_with_force(self):
        r = self.submit(CFG.replace('section: "9"', 'section: "1"'), "--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.marker.exists())


    def truncated_cfg(self):
        return (CFG.replace('section: "9"', 'section: "1"')
                .replace("trace: unverified", "x: 1")
                .replace("criteria:\n", "max_section_chars: 10\ncriteria:\n"))

    def test_truncated_refused_without_force(self):
        r = self.submit(self.truncated_cfg())
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("criteria are truncated", r.stderr)
        flat = " ".join(r.stderr.split())
        self.assertIn("with `sections`", flat)
        self.assertNotIn("split a whole-document", flat)
        self.assertFalse(self.marker.exists())

    def test_truncated_submits_with_force(self):
        r = self.submit(self.truncated_cfg(), "--force")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Submitting anyway (--force)", r.stdout)
        self.assertTrue(self.marker.exists())

    def test_untruncated_clean_config_submits(self):
        cfg = (CFG.replace('section: "9"', 'section: "1"')
               .replace("trace: unverified", "x: 1"))
        r = self.submit(cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.marker.exists())


CLEAN = (CFG.replace('section: "9"', 'section: "1"').replace("trace: unverified", "x: 1"))


class TestSeveralFiles(TestSubmitGates):
    """Several proposal files before the config are merged with merge_proposal.py,
    and the merged file is dry-run and reviewed."""

    def setUp(self):
        super().setUp()
        self.budget = self.dir / "budget.md"
        self.budget.write_text("Personnel costs are 40 percent.\n")

    def test_two_files_are_merged_and_the_merge_is_reviewed(self):
        cfg = CLEAN.replace('{id: m, section: "1"', '{id: m, section: "2"')
        r = self.submit(cfg, files=[self.proposal, self.budget])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        merged = self.dir / "proposal_merged.md"
        self.assertIn("# 2. budget", merged.read_text())
        self.assertIn(str(merged), self.job.read_text())
        self.assertIn("section 2", r.stdout)

    def test_outdir_holds_the_merged_file(self):
        out = self.dir / "reviews"
        r = self.submit(CLEAN, "--outdir", str(out), files=[self.proposal, self.budget])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((out / "proposal_merged.md").exists())
        self.assertFalse((self.dir / "proposal_merged.md").exists())

    def test_missing_attachment_refused(self):
        r = self.submit(CLEAN, files=[self.proposal, self.dir / "nope.md"])
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("nope.md", r.stderr)
        self.assertFalse(self.marker.exists())

    def test_one_file_is_not_merged(self):
        r = self.submit(CLEAN)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.dir / "proposal_merged.md").exists())
        self.assertIn(str(self.proposal), self.job.read_text())


if __name__ == "__main__":
    unittest.main()
