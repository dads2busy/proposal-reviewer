"""The documentation site: every page is in the nav, every nav entry exists, every
included file exists, and the prose has no em dashes. The build itself
(`mkdocs build --strict`) runs in CI; these checks need only PyYAML."""
import re
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "docsite"


class _Loader(yaml.SafeLoader):
    """mkdocs.yml may hold `!!python/name:` tags; read them as plain strings."""


_Loader.add_multi_constructor("tag:yaml.org,2002:python/",
                              lambda loader, suffix, node: None)


def nav_pages():
    cfg = yaml.load((REPO / "mkdocs.yml").read_text(), Loader=_Loader)
    out = []

    def walk(items):
        for item in items:
            if isinstance(item, str):
                out.append(item)
            else:
                for v in item.values():
                    walk(v) if isinstance(v, list) else out.append(v)
    walk(cfg["nav"])
    return [p for p in out if not p.startswith("http")]


def prose(text):
    """Text outside fenced code blocks (``` or ~~~, three or more)."""
    return re.sub(r"^((?:`{3,}|~{3,})).*?^\1", "", text, flags=re.S | re.M)


@unittest.skipUnless((REPO / "mkdocs.yml").exists(), "no docs site yet")
class TestDocsite(unittest.TestCase):
    def test_every_page_is_in_the_nav_and_every_nav_entry_exists(self):
        listed = set(nav_pages())
        on_disk = {str(p.relative_to(SITE)) for p in SITE.rglob("*.md")}
        self.assertEqual(sorted(on_disk - listed), [], "pages missing from nav")
        self.assertEqual(sorted(listed - on_disk), [], "nav entries with no page")

    def test_no_em_dashes_in_prose(self):
        hits = [str(p.relative_to(REPO)) for p in SITE.rglob("*.md")
                if "—" in prose(p.read_text())]
        self.assertEqual(hits, [])

    def test_every_included_file_exists(self):
        missing = []
        for p in SITE.rglob("*.md"):
            for target in re.findall(r'--8<--\s+"([^"]+)"', p.read_text()):
                if not (REPO / target.split(":")[0]).is_file():
                    missing.append(f"{p.name}: {target}")
        self.assertEqual(missing, [])

    def test_a_page_with_its_own_title_does_not_include_another(self):
        """A snippet that starts at a `# ` line gives the page a second H1."""
        doubled = []
        for p in SITE.rglob("*.md"):
            text = p.read_text()
            has_h1 = re.search(r"^# ", text, re.M)
            # A snippet inside a fence is shown as text, so its `#` is no heading.
            for target in re.findall(r'--8<--\s+"([^"]+)"', prose(text)):
                path, _, start = target.partition(":")
                lines = (REPO / path).read_text().splitlines()
                first = lines[int(start.split(":")[0]) - 1 if start else 0]
                if has_h1 and first.startswith("# "):
                    doubled.append(f"{p.name}: {target}")
        self.assertEqual(doubled, [])


if __name__ == "__main__":
    unittest.main()
