"""run_review.sh asks config_loader.py two questions about a config; test the same
command line the script runs."""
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


if __name__ == "__main__":
    unittest.main()
