# Documentation site for proposal-reviewer (design)

Date: 2026-12-10. Approach chosen by the user: A (the site becomes the manual).

## Intent

UVA researchers who review their own proposals with this tool now learn it from an
825-line README, a walkthrough and three practice-kit READMEs. A website, built like
the Social Data Commons site (`~/git/Social-Data-Commons/docsite`, MkDocs Material,
deployed to GitHub Pages), should take a researcher from "I have a draft" to "I have
read my report" in the order they do it, and let them find one answer ("what does ★
mean?") without reading the whole manual.

## Audience

UVA researchers running reviews on their own proposals: comfortable with a terminal
and Rivanna, not developers of this tool. People deciding whether to adopt it and
developers extending it are secondary; they get an About page and a Development page.

## Goals

- One copy of each fact. The site is the manual; the README shrinks to a short
  description, the quick-start commands and a link to the site.
- Pages follow the researcher's sequence: get access and install, practice, make a
  config, run a review, read the report, know what a review can and cannot tell you.
- Reference pages for lookup: script options, model choices, UVA access, config
  keys, troubleshooting by error message.
- A landing page in the SDC style (hero, task blocks).
- Built with `mkdocs build --strict` in CI and deployed to GitHub Pages on push.

## Non-goals

- API reference generated from docstrings (`mkdocstrings`): the audience runs
  scripts, it does not import modules.
- Versioned docs, a custom domain, analytics.

## Anti-goals (a failure even if the site builds)

- Two copies of the same fact (the site and the README, or a page and a kit README).
- Moving or reshaping a file a script reads: `draft_config.py` parses
  `docs/new-config-prompt.md` (between its `---` lines) and sends
  `.claude/rules/writing-configs.md` to the model.
- Any real proposal text, real report, or real score on the public site. Only the
  fictional practice kits and the IGoR walkthrough's existing public content
  (commands, dry-run output, file names) may appear.

## Approaches considered

- **A. Site is the manual; README shrinks** (chosen). One-time rewrite into
  task pages; afterwards each fact has one home.
- B. README stays whole; site pages include README sections by marker. No rewrite,
  but pages follow the README's top-to-bottom order and cross-page anchors break.
- C. A script splits the README into pages at build time. Least writing; page
  boundaries follow headings and break when a heading changes.

## Decisions

- **Tooling, as SDC:** MkDocs with the Material theme, `docs_dir: docsite`, the SDC
  feature list (tabs, sections, indexes, top, code copy, search suggest/highlight),
  light/dark palette, `extra.css`, markdown extensions admonition, attr_list,
  md_in_html, details, superfences (with mermaid), highlight, inlinehilite,
  snippets, toc with permalinks.
- **Files that stay where they are, included by snippet:** the three kit READMEs
  (`examples/*/README.md`), `docs/walkthrough-igor.md`, `docs/new-config-prompt.md`,
  `.claude/rules/writing-configs.md`. Snippets use `base_path: ["."]` and
  `check_paths: true` so a moved file fails the build.
- **Links inside included files** must resolve both on GitHub and on the site. They
  point to site URLs (`https://dads2busy.github.io/proposal-reviewer/...`) when
  they target the manual, and stay relative only when they target a file beside
  them that the site also includes at the same relative position, or a file on
  GitHub (absolute GitHub URL).
- **Messages in scripts** that say "see README.md" (`run_review.sh`,
  `setup_rivanna.sh`, `proposal_reviewer.py` docstring) point to the site page.
- **Deploy:** `.github/workflows/docs.yml` as SDC's, triggered by changes under
  `docsite/`, `mkdocs.yml`, the included files and the workflow; dependencies in
  `docsite/requirements.txt` (pinned `mkdocs-material`), installed with pip, so the
  repo needs no `pyproject.toml`. Enabling Pages ("Source: GitHub Actions") is a
  repository setting the user turns on.
- **CLAUDE.md** keeps `@README.md` and gains a line that the user manual is in
  `docsite/` and that every fact has one home there.

## Site map

| Tab | Page | Source |
|---|---|---|
| Home | `index.md`: hero, four blocks (Get started, Practice, Run a review, Read your report), one paragraph on why drafts stay at UVA | new |
| Get started | `get-started/index.md`: what you need (RC account, allocation, RC GenAI), API key, install | README quick start 1-2, setup_rivanna reference |
| Practice | `practice/index.md` (which kit to use); `practice/igor.md`, `nih.md`, `nsf.md` | snippet of each kit README |
| Guide | `guide/config.md`: existing config check, drafting, checking the rubric and requirements, fixing the mapping, committing | README quick start 4, "Creating a config" |
| | `guide/several-files.md` | README "Proposals in several files" |
| | `guide/run.md`: run_review.sh, choosing models, following the job, interactive tmux/ijob, detaching | README quick start 5, "Running a review on HPC" |
| | `guide/report.md`: the report files and sections, the scoring scale, hybrid totals | README quick start 6, "What the report contains" |
| | `guide/limits.md`: what a review can and cannot tell you, run-to-run noise, revisions | README "What a review can and cannot tell you" |
| Walkthrough | `walkthrough/igor.md` | snippet of `docs/walkthrough-igor.md` |
| Reference | `reference/commands.md`: run_review.sh, setup_rivanna.sh, proposal_reviewer.py, draft_config.py, merge_proposal.py options | README "Command options", script headers |
| | `reference/uva-access.md`: where the API answers, retries, outages | README "UVA RC GenAI access" |
| | `reference/models.md`: backends, Ollama on HPC, running on a Mac, PDF output | README reference sections |
| | `reference/config-keys.md`: writing a config by hand + snippet of writing-configs.md | README "Writing a config by hand" |
| | `reference/drafting-prompt.md` | snippet of `docs/new-config-prompt.md` |
| | `reference/troubleshooting.md`: each user-facing error message and its fix | collected from scripts and README |
| | `reference/other-tools.md`: page_reducer.py; development and tests | README "Other tools", "Development" |
| About | `about/index.md`: the no-commercial-provider rule, how the ensemble works (one mermaid diagram of the pipeline), lineage | CLAUDE.md core invariant, README intro |

## The README afterwards

About 40 lines: what the tool does (two paragraphs), a link to the site, the
quick-start commands without explanation (clone, setup, practice, draft config,
run_review.sh), and a "Development" line pointing to the site's reference page and
CLAUDE.md.

## Writing rules

Every page goes through the humanizer pass and the overconfident-wording check: no
em dashes, no intensifiers, plain verbs. Page text is moved from the README and
edited for its new place, not rewritten from scratch; numbers and dates stay as
the README has them.

## Answers to the builder check

- **The IGoR walkthrough** holds commands, file names and dry-run output (criteria,
  sections, word counts), no scores, report text or draft text. It is already public
  in this repository and is included as it is.
- **The repo is public**, so Pages works on the free plan, at
  `https://dads2busy.github.io/proposal-reviewer/`. The repo name is not changing.
- **Anchor map:** the site map above fixes each page's path. The plan lists, for
  every link into the README today, the page (and heading) it moves to. Pages use
  the README's headings where they move whole, so their anchors match.
- **Included files keep their own H1:** a page that is only a snippet has no other
  heading, so the included H1 is the page title. `docs/new-config-prompt.md` is
  shown inside a fenced `text` block (a snippet inside a fence), so its `---`
  lines, braces and fences are shown and not rendered. No markers are added to
  files a script reads.
- **Links inside included files:** links to the manual and to sibling kits become
  absolute site URLs; links to repo files (a kit's `proposal.md`) become absolute
  GitHub URLs. On GitHub these work once the site is deployed, so the site is
  deployed before the README shrinks. `--strict` checks only relative links, which
  then appear only in `docsite/` pages.
- **One home for overlapping topics:** `guide/run.md` owns choosing the models (the
  table and when to use each); `reference/models.md` owns installing and running each
  backend. `guide/report.md` owns the hybrid-totals caveat and the scoring scale.
  `reference/uva-access.md` owns the access table. `reference/commands.md` owns every
  option list; the guide pages show only the commands a step needs and link there.
- **Script messages** name the page URL, for example
  `see https://dads2busy.github.io/proposal-reviewer/guide/config/`. No test asserts
  on these strings today.
- **Dependencies:** pip and `docsite/requirements.txt`, Python 3.12 in CI. The
  workflow's `paths:` lists `docsite/**`, `mkdocs.yml`, `examples/*/README.md`,
  `docs/walkthrough-igor.md`, `docs/new-config-prompt.md`,
  `.claude/rules/writing-configs.md` and the workflow file.

## Decisions by the user (2026-12-10)

- **No real-proposal scores on the site.** The README's numbers from real drafts
  (IGoR hybrid totals 66 and 81.5; DOE Genesis commercialization 3, 6 and 8 of 15;
  a DOE criterion at 9.5, 11.5 and 12; "12 and 12, and another 10 and 9") are replaced
  with practice-kit numbers that make the same point. The point of the DOE
  revision example (a criterion scores 0 until it is mapped to the section that
  holds the fix) stays, described without numbers. Since the README shrinks, these
  numbers leave it too.
- **`docs/Proposal Reviewer.pptx` is left out** of the site and stays untracked.

## Left to the builder

- Palette and fonts (a UVA navy/orange palette is a reasonable default).
- Wording of the landing page and the Practice overview.
- The troubleshooting list's grouping.
- Whether an included file needs a short site-only lead paragraph above the snippet.
