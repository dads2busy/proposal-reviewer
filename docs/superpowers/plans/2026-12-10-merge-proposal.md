# Merge proposal files Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A general `merge_proposal.py`, and `run_review.sh` accepting several proposal files.

**Architecture:** `merge_proposal.py` imports `extract_text`, `parse_sections` and a new
`stop_marker_pos` from `proposal_reviewer.py`, so its insertion point and section check
match the engine. `run_review.sh` calls it before the dry run.

**Tech Stack:** Python stdlib + PyYAML, bash, unittest.

**Spec:** docs/superpowers/specs/2026-12-10-merge-proposal-design.md

## Global Constraints

- Engine and new script: stdlib-only except PyYAML.
- One-file `run_review.sh` behaviour unchanged.
- Prose: no em dashes, no intensifiers.

## Review Focus

- Narrative with no numbered headings: attachments start at section 1 (test in Task 2).
- Plain-text attachment line `1.2 Scope` would start a section: neutralized (Task 2).
- Config `heading_patterns` matching an attachment line: warning printed (Task 2).
- `--out` equal to an input file: refused before writing (Task 2).
- Attachment path missing in `run_review.sh`: dies before merging (Task 3).

---

### Task 1: `stop_marker_pos` in the engine

**Files:** Modify `proposal_reviewer.py` (`cut_at_stop_marker`); Test `tests/test_extraction.py`

**Produces:** `stop_marker_pos(text: str, stop_marker: str | None) -> int | None`: the
index `cut_at_stop_marker` cuts at, or None when there is no marker in the text.
`cut_at_stop_marker` becomes `text[:pos]` when pos is not None.

- [ ] Test: heading line wins over an earlier mention; plain mention used otherwise; None when absent.
- [ ] Implement, run `python -m unittest discover -s tests`, commit.

### Task 2: `merge_proposal.py`

**Files:** Create `merge_proposal.py`; Test `tests/test_merge_proposal.py`

**Produces:** CLI `merge_proposal.py FILE... --out OUT.md [--config CFG]`, exit 0 on
success; `merge(paths: list[Path], cfg: dict | None) -> tuple[str, list[dict]]`
returning the merged text and one record per file (`name`, `words`, `section`).

Tests (md/txt inputs; xlsx built with `zipfile` in the test):
- [ ] narrative `# 1.`..`# 3.` + two attachments → headings `# 4. ...`, `# 5. ...`, and `parse_sections` returns sections 4 and 5 with the attachment bodies.
- [ ] attachment with `# 1. Intro` and a column-0 `1.2 Scope` line → both become `**...**`; section 4 holds the whole attachment.
- [ ] config `stop_marker: "# 9. References"` → attachments precede that heading; `cut_at_stop_marker` on the result keeps them.
- [ ] no config → attachments appended at end.
- [ ] narrative without numbered headings → first attachment is `# 1.`.
- [ ] xlsx with a shared string, an inline string and a number → Markdown table rows; `|` escaped.
- [ ] unsupported suffix, missing file, `--out` equal to an input, fewer than 2 files → non-zero exit with a message, nothing written.
- [ ] heading_pattern matching an attachment line → stderr warning naming the attachment.
- [ ] Implement, run tests, commit.

### Task 3: `run_review.sh` with several files

**Files:** Modify `run_review.sh`; Test `tests/test_run_review.py`

- [ ] Tests (existing stub harness; sbatch stub saves stdin): two files → `proposal_merged.md` exists beside the first, the job script names it; `--outdir D` → merged file in D; missing attachment → dies, no sbatch; one file → no merged file.
- [ ] Implement: last positional = config; >1 file merged after the environment block with `--config`; usage text updated. Run tests, commit.

### Task 4: Docs

**Files:** `README.md`, `docs/walkthrough-igor.md`, `CLAUDE.md`
- [ ] Rewrite "Proposals in several files"; mention several files in quick start step 4/5 and `run_review.sh` usage; walkthrough notes the general script. Humanizer pass. Commit.
