# Multi-section Criteria Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a criterion read several sections (scored per batch, combined by weighted mean), let code write heading patterns from heading lines the model picks, and remove the split machinery.

**Architecture:** One helper (`criterion_sections`) turns `section`/`sections` into weighted section ids; everything that reads a criterion's section (scoring, dry run, cap fitting, grouping, digest) goes through it. Scoring packs a criterion's sections into batches that fit `max_section_chars`, makes one model call per batch, and combines. In `draft_config.py`, the revise pass returns `section_headings` that code converts to `heading_patterns`, and the split code goes.

**Tech Stack:** Python 3 standard library plus PyYAML; `unittest`; bash (`run_review.sh`).

**Spec:** `docs/superpowers/specs/2026-12-07-multi-section-criteria-design.md`

## Global Constraints

- The engine is stdlib-only except PyYAML.
- Drafts never reach a commercial provider. Heading lines go only to the drafting model (UVA or local Ollama).
- The dry run prints section ids, never heading text taken from the draft.
- `section` and `sections` are exclusive on the merged criterion; `"*"` may not appear in `sections`; `group` is required when `sections` has more than one entry.
- A list in `sections` means equal weights; in the mapping form the values are positive relative weights.
- Combined score = weighted mean of per-batch scores, each out of the criterion's full `max`, rounded half up to a whole point.
- A missing section scores 0 and keeps its weight; an unparsed batch drops out of the mean and is flagged "N of M sections unparsed"; all batches unparsed gives 0 with the `UNPARSED MODEL OUTPUT` justification.
- `run_review.sh` gate patterns (`^ *[^ ]+ +NO +` and `TRUNCATED`) must keep matching dry-run rows.
- Existing configs load and score as before; a single-`section` criterion's model prompt is unchanged byte for byte.
- Tests: `python3 -m unittest discover -s tests > /tmp/t.log 2>&1; rc=$?` and check `rc`; never pipe the test run through `tail` in an `&&` chain.
- Work on a branch, merge to main locally with `--ff-only`, push, delete the branch. No pull requests.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Prose in docs and fixtures: no em dashes; no intensifiers (see the user's global writing rules).
- Never read a proposal draft or a `compliance_report_*` file into a Claude session; dry-run output and logs are safe.

## Correction to the spec

The spec says an NSF Project Description (about 45,000 characters) exceeds the
cap. It exceeds the default cap (14,000), but the NSF, NIH and DOE bases set
`max_section_chars: 64000`, so a typical NSF or NIH proposal does not truncate a
whole-document criterion. The motivation still holds for proposals with
appended material (SPIRALE is 305,000 characters after its stop marker) and for
drafted configs without a base. Task 8 therefore tests the NSF and NIH fixtures
at realistic length and does not require them to truncate; the pass condition
is every criterion found and nothing truncated.

## Review Focus

1. A base `"*"` criterion remapped by a child `criteria_override` setting `sections`: the merged criterion holds `sections` only and loads (Task 1).
2. A `sections` list naming the same id twice, or a mapping with a zero, negative or non-numeric weight: a load error naming the criterion, not a silent zero (Task 1).
3. Every listed section missing: score 0, no model call, and the result counts as missing for the recommendation ranking (Task 2).
4. A `section_headings` line that occurs first in the table of contents, or only there: the pattern skips the contents line, or the entry is reported by id and no pattern is written (Task 5).
5. An existing single-section config: the user prompt sent to the model is identical to today's (Task 2).

---

## File Structure

- `config_loader.py`: merge exclusivity, `section_errors()`.
- `proposal_reviewer.py`: `criterion_sections()`, `section_batches()`, `combine_parts()`, scoring loop, per-model report, digest, combined-report flag, dry run.
- `draft_config.py`: config checks, `fit_cap`, heading-pattern builder, revise flow (retry on bad rows), removal of split code.
- `trace_check.py`: `MAPPING_KEYS` gains `sections`.
- `docs/new-config-prompt.md`: revise block rewritten; split text removed.
- `configs/agencies/nih-research.yaml`, `configs/agencies/doe-science.yaml`, `configs/agencies/arpa-h.yaml`: mappings and comments.
- `README.md`, `.claude/rules/writing-configs.md`, `CLAUDE.md`: docs.
- `examples/nsf-practice/`, `examples/nih-practice/`: fictional proposals.
- Tests: `tests/test_sections.py`, `tests/test_config_loader.py`, `tests/test_draft_config.py`, `tests/test_run_review.py`, new `tests/test_multi_section.py`.

---

### Task 1: `sections` in the config schema

**Files:**
- Modify: `config_loader.py` (`merge_configs`, `load_config`)
- Modify: `proposal_reviewer.py` (add `criterion_sections`; `resolve_group`)
- Modify: `draft_config.py` (`_check`: the `section` requirement and `"*"` group rule)
- Modify: `trace_check.py:28` (`MAPPING_KEYS`)
- Test: `tests/test_multi_section.py` (new), `tests/test_config_loader.py`

**Interfaces:**
- Produces: `proposal_reviewer.criterion_sections(crit: dict) -> list[tuple[str, float]]`. `{"section": "1.2"}` gives `[("1.2", 1.0)]`; `{"section": "*"}` gives `[("*", 1.0)]`; a list gives each id with weight `1.0`; a mapping gives each id with `float(weight)`, in the mapping's order.
- Produces: `config_loader.section_errors(crit: dict, label: str) -> list[str]`, empty when valid.
- Produces: `trace_check.MAPPING_KEYS == {"section", "sections", "group"}`.

- [ ] **Step 1: Write failing tests** in `tests/test_multi_section.py`:

```python
class TestCriterionSections(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(pr.criterion_sections({"section": "1.2"}), [("1.2", 1.0)])
        self.assertEqual(pr.criterion_sections({"sections": ["4.1", "4.2"]}),
                         [("4.1", 1.0), ("4.2", 1.0)])
        self.assertEqual(pr.criterion_sections({"sections": {"4.1": 2, "5": 1}}),
                         [("4.1", 2.0), ("5", 1.0)])

class TestSectionErrors(unittest.TestCase):
    def test_rules(self):
        E = config_loader.section_errors
        self.assertTrue(E({"section": "1", "sections": ["2"]}, "C"))
        self.assertTrue(E({"sections": ["*", "2"], "group": "G"}, "C"))
        self.assertTrue(E({"sections": ["1", "2"]}, "C"))            # no group
        self.assertTrue(E({"sections": ["1", "1"], "group": "G"}, "C"))
        for w in (0, -1, "x", True):
            self.assertTrue(E({"sections": {"1": w, "2": 1}, "group": "G"}, "C"))
        self.assertEqual(E({"sections": ["1"]}, "C"), [])
        self.assertEqual(E({"sections": ["1", "2"], "group": "G"}, "C"), [])
```

and in `tests/test_config_loader.py`:

```python
def test_override_sections_replaces_base_star(self):
    # base criterion `section: "*"`; child override sets `sections`
    merged = config_loader.merge_configs(BASE_WITH_STAR, {
        "name": "C", "criteria_override": {"b.x": {"sections": ["2", "3"]}}})
    c = next(c for c in merged["criteria"] if c["id"] == "b.x")
    self.assertNotIn("section", c)
    self.assertEqual(c["sections"], ["2", "3"])

def test_override_section_replaces_base_sections(self): ...  # the reverse

def test_load_config_rejects_bad_sections(self):
    # a config file with sections: ["1", "1"] raises ConfigError naming the criterion
```

- [ ] **Step 2: Run** `python3 -m unittest tests.test_multi_section tests.test_config_loader`. Expected: FAIL (`criterion_sections` and `section_errors` not defined).

- [ ] **Step 3: Implement.**
  - `merge_configs`: when an override sets `sections`, pop the criterion's `section` before `update`; when it sets `section`, pop `sections`.
  - `section_errors(crit, label)`: the rules in the test. Messages name `label`.
  - `load_config`: after `resolve_extends`, collect `section_errors` for every criterion (label = `name` or `id`) and raise `ConfigError` with all of them joined by newlines.
  - `_check` in `draft_config.py`: require one of `section`/`sections` (replacing `section` in the required-key loop) and add `section_errors(c, label)`.
  - `resolve_group`: when there is no `group`, use the first id of `criterion_sections(crit)`.
  - `MAPPING_KEYS` gains `"sections"`.

- [ ] **Step 4: Run the whole suite** (command in Global Constraints). Expected: OK.

- [ ] **Step 5: Commit** `feat: criteria may list several sections`.

---

### Task 2: Scoring across sections

**Files:**
- Modify: `proposal_reviewer.py` (`ask_model`, `review_with_model`, `build_recommendation_digest`)
- Test: `tests/test_multi_section.py`

**Interfaces:**
- Consumes: `criterion_sections` (Task 1), `get_body(sections, full_text, sid)`.
- Produces: `section_batches(crit, sections, full_text, max_chars) -> list[dict]`. Each batch: `{"ids": [str], "weight": float, "title": str, "body": str, "found": bool}`. Found sections are packed in listed order while the joined text (each section preceded by its title line, joined by a blank line) stays within `max_chars`; a section over the cap is a batch alone; a missing section is a batch alone with `found: False`, `body: ""`. A single-`section` criterion gives one batch whose `title` and `body` are exactly what `get_body` returns today.
- Produces: `combine_parts(crit, parts) -> dict`. Each part: the `ask_model` result plus `ids`, `weight`, `missing: bool`. Returns `{"awarded", "max", "strengths", "gaps", "justification", "parts"}`. With one part, it returns that part's `awarded`, `strengths`, `gaps` and `justification` unchanged (no prefixes), so single-section output is as today.
- Produces: `ask_model(..., note="")`. When `note` is non-empty it is added to the user prompt on its own line before `PROPOSAL SECTION`; when empty the prompt is unchanged.
- Produces: an unparsed `ask_model` result carries `"unparsed": True`.

- [ ] **Step 1: Write failing tests** with a fake `chat_fn` that returns JSON scores keyed by which section text it sees:

```python
def test_single_section_prompt_unchanged(self):
    # capture the user prompt for {"section": "1"} before and after: equal to
    # the string built by today's ask_model (build it in the test from the same
    # template) and contains no "assessed across"

def test_weighted_mean_and_rounding(self):
    # sections {"1": 2, "2": 1}; fake scores 10 and 5 of max 10 -> (20+5)/3 = 8.33 -> 8
    # sections ["1", "2"]; scores 7 and 8 of 10 -> 7.5 -> 8 (half up)

def test_missing_section_keeps_weight(self):
    # sections ["1", "9"], 9 absent; score 10 for "1" -> 5; one model call only;
    # gaps include "Section 9 not found in proposal."

def test_all_missing_counts_as_missing(self):
    # awarded 0, no call, is_missing_result(result) is True

def test_unparsed_part_drops_out(self):
    # parts: "1" scores 6 of 10, "2" unparsed -> awarded 6; justification
    # contains "1 of 2 sections unparsed"
    # all unparsed -> awarded 0 and justification starts "UNPARSED MODEL OUTPUT"

def test_batching(self):
    # max_chars 100; sections A (40 chars), B (40), C (150), D (30):
    # batches [A,B], [C], [D]; weights summed per batch

def test_note_names_the_other_sections(self):
    # for a 2-batch criterion the prompt contains "assessed across" and the
    # other batch's ids

def test_strengths_and_gaps_prefixed(self):
    # multi-part result items start with "§1: " / "§2: "

def test_digest_section_lists_ids(self):
    # build_recommendation_digest gives section "4.1, 4.2" for sections ["4.1", "4.2"]
```

- [ ] **Step 2: Run** `python3 -m unittest tests.test_multi_section`. Expected: FAIL.

- [ ] **Step 3: Implement** `section_batches`, `combine_parts`, the `note` and `unparsed` additions, and use them in `review_with_model`: one `ask_model` call per found batch, none for missing batches. The note text: `This criterion is assessed across several parts of the proposal; this part is §{ids}. The other parts (§{others}) are scored separately. Judge how well this part addresses what it should carry of the criterion, and do not mark it down for what belongs in the others.` Rounding: `int(x + 0.5)`. Per-model report: the criterion heading carries the combined score; for more than one part, one line per part `- §{ids}: {awarded}/{max}` (add ` (unparsed)` or ` (not found)`), then strengths and gaps. Digest `section`: `", ".join(ids)` over `criterion_sections`.

- [ ] **Step 4: Run the whole suite.** Expected: OK.

- [ ] **Step 5: Commit** `feat: score a criterion across its sections`.

---

### Task 3: Dry run, cap fitting and gates

**Files:**
- Modify: `proposal_reviewer.py` (`dry_run`)
- Modify: `draft_config.py` (`fit_cap`)
- Test: `tests/test_multi_section.py`, `tests/test_run_review.py`

**Interfaces:**
- Consumes: `criterion_sections`, `section_batches` (Tasks 1, 2).
- Produces: dry-run rows, one per criterion-section pair. Single-section rows keep today's format. Multi-section rows end ` (/{max}) [{i}/{n}]`. After the table: `Model calls per model: {N}`, and one line per multi-section criterion `  {name}: {n} sections in {k} calls`.

- [ ] **Step 1: Write failing tests:**

```python
def test_dry_run_rows_per_pair(self):
    # config with sections ["1", "9"]: two rows, the "9" row matches
    # re.compile(r"^ *[^ ]+ +NO +") (run_review.sh's gate)

def test_dry_run_truncated_row(self):
    # one listed section over max_section_chars: its row ends with "⚠ TRUNCATED"

def test_dry_run_counts_calls(self):
    # "Model calls per model: " line equals the number of batches over all criteria

def test_unread_accounts_for_lists(self):
    # sections listed only via `sections` do not appear in "Sections no criterion reads"

def test_fit_cap_reads_listed_sections(self):
    # fit_cap raises the cap to hold the largest single listed section, not their sum
```

and in `tests/test_run_review.py`, one submit test with a `sections` config whose second section is missing: refused with "found no section".

- [ ] **Step 2: Run** them. Expected: FAIL.

- [ ] **Step 3: Implement** in `dry_run` and `fit_cap` through `criterion_sections` and `section_batches`. The dry run prints ids only.

- [ ] **Step 4: Run the whole suite.** Expected: OK.

- [ ] **Step 5: Commit** `feat: dry run and cap fitting understand listed sections`.

---

### Task 4: Attachment-based criteria and base mappings

**Files:**
- Modify: `proposal_reviewer.py` (`build_combined`)
- Modify: `draft_config.py` (`_check`: accept a boolean `attachment_based`)
- Modify: `configs/agencies/nih-research.yaml`, `configs/agencies/doe-science.yaml`, `configs/agencies/arpa-h.yaml`
- Test: `tests/test_multi_section.py`, `tests/test_bases.py`

**Interfaces:**
- Produces: criterion key `attachment_based: true`. The combined report's per-criterion row appends ` (attachment-based)` to the criterion name.

- [ ] **Step 1: Write failing tests:**

```python
def test_attachment_based_flag_in_combined(self):
    # build_combined row for a criterion with attachment_based: true contains
    # "(attachment-based)"; without it, unchanged

def test_nih_factor3_mapped(self):
    # load agencies/nih-research.yaml: nih.investigators and nih.environment
    # have sections ["nih.approach"] and attachment_based true; no criterion "*"

def test_doe_attachment_criteria_mapped(self):
    # agencies/doe-science.yaml: doe.personnel and doe.resources have
    # attachment_based true and sections; no criterion "*"
```

- [ ] **Step 2: Run** them. Expected: FAIL.

- [ ] **Step 3: Implement** the flag, then edit the bases:
  - NIH: `nih.investigators` and `nih.environment` get `sections: ["nih.approach"]` (replacing `section: "*"`) and `attachment_based: true`. Update the Factor 3 comment to say why.
  - DOE: by the same reasoning as the NIH decision, `doe.personnel` and `doe.resources` get `sections: ["doe.methods", "doe.timetable"]` and `attachment_based: true`; `doe.merit-innovation` and `doe.merit-likelihood` get `sections: ["doe.background", "doe.objectives", "doe.methods"]`. This extends the user's NIH decision to DOE; list it in the final report to the user.
  - ARPA-H: keep `"*"`; rewrite the SECTION MAPPING comment to say the solicitation config maps each criterion with a `criteria_override` setting `sections`.
  - NSF: unchanged (the Project Description is free-form).

- [ ] **Step 4: Run the whole suite.** Expected: OK.

- [ ] **Step 5: Commit** `feat: attachment-based flag; NIH and DOE bases map their criteria`.

---

### Task 5: Heading patterns written by code

**Files:**
- Modify: `draft_config.py`
- Test: `tests/test_draft_config.py`

**Interfaces:**
- Consumes: `proposal_reviewer._toc_link(lines, i)`, `cut_at_stop_marker`.
- Produces: `build_heading_pattern(line: str, text: str) -> str | None`. Strips `#`, `*`, `[`, `]{.underline}` and surrounding space from `line` to get the label; tries the label's words up to 60 characters, then all its words; pattern is `^[#*\s\[]*` + the escaped words joined by `\s+`, no `$`. Returns the first pattern whose first match in `text`, over lines that are not contents lines (`_toc_link`) and do not contain `....`, is the line equal (after `.strip()`) to `line.strip()`; else `None`.
- Produces: `section_heading_problems(cfg: dict, text: str) -> list[str]`, one problem per entry with no pattern, naming the id only: `section_headings entry for id {id!r}: no pattern finds that line first; pick a line from the attached heading list`.
- Produces: `apply_section_headings(config_text: str, text: str) -> str`. Removes the top-level `section_headings` block from the text and adds one `heading_patterns` entry per heading (flow style, `{pattern: '...', id: "..."}`), appending to an existing `heading_patterns` list or creating one. Edits the text; does not re-dump the YAML, so comments survive.
- `MAPPING_KEYS` in `draft_config.py` gains `"section_headings"`.

- [ ] **Step 1: Write failing tests:**

```python
def test_pattern_from_bold_heading(self):
    text = "# 1 Aims\nx\n**TA3. Interop procedures**\nbody\n"
    p = dc.build_heading_pattern("**TA3. Interop procedures**", text)
    self.assertIsNotNone(p)
    self.assertFalse(p.endswith("$"))
    secs = parse_sections(text, [{"pattern": p, "id": "4.3"}])
    self.assertEqual(secs["4.3"]["body"], "body")

def test_contents_entry_skipped(self):
    text = "[TA3. Interop procedures \\*\\*3\n[12](#_Toc1)](#_Toc1)\n\n**TA3. Interop procedures**\nbody\n"
    # pattern's first non-contents match is the bold line

def test_earlier_duplicate_lengthens(self):
    # a body line "TA3. Interop" before the heading "**TA3. Interop procedures and more**":
    # the short label fails, the full label succeeds

def test_unmatchable_is_reported_by_id(self):
    # line not in the text -> build returns None; section_heading_problems names
    # "id '4.3'" and does not include the line's words

def test_apply_rewrites_text(self):
    # config text with a comment, `section_headings` and an existing
    # heading_patterns list -> result has no section_headings, the comment, the
    # old pattern and the new one, and parses as YAML
```

- [ ] **Step 2: Run** them. Expected: FAIL.

- [ ] **Step 3: Implement** the three functions and wire them into the revise flow in `main`: the `validate` closure returns `non_mapping_changes(...) + section_heading_problems(parsed, full_text)`, and after `ask_for_config` returns, `text = apply_section_headings(text, full_text)` before `fit_cap`. `full_text` is the draft text after the stop marker, as `run_dry_run` computes it.

- [ ] **Step 4: Run the whole suite.** Expected: OK.

- [ ] **Step 5: Commit** `feat: code writes heading patterns from lines the model picks`.

---

### Task 6: Remove the split; shorter revise; retry on bad rows

**Files:**
- Modify: `draft_config.py`, `docs/new-config-prompt.md`, `README.md`, `.claude/rules/writing-configs.md`, `CLAUDE.md`
- Test: `tests/test_draft_config.py`

**Interfaces:**
- Consumes: Task 5's functions; `run_dry_run`.
- Produces: `bad_rows(report: str) -> list[str]`: each dry-run table row that shows `NO` in the found column or ends with `⚠ TRUNCATED`, as `"{criterion name}: section {id} {NO|TRUNCATED}"`.

- [ ] **Step 1: Write failing tests:**

```python
def test_split_parts_refused_now(self):
    # a revise reply that replaces a criterion with two parts naming it as parent
    # -> "criterion ... was removed" and "... was added" problems

def test_sections_change_allowed(self):
    # old criterion section "*", new sections ["1", "2"] with group -> no problems
    # new criteria_override {"b.x": {"sections": [...]}} -> no problems

def test_bad_rows(self):
    # a report with one NO row and one TRUNCATED row -> two entries, names and ids

def test_revise_retries_once_on_bad_rows(self):
    # fake chat: first reply maps a criterion to a missing section, second fixes
    # it; main(--revise) calls the model twice and writes the second; a third
    # bad reply is not requested

def test_revise_prompt_is_short(self):
    _, revise, _ = dc.load_prompts(dc.PROMPT_DOC.read_text())
    flat = " ".join(revise.split())
    self.assertIn("section_headings", flat)
    self.assertIn("sections:", flat)
    for gone in ("parent:", "split into section-mapped parts", "must sum to the parent"):
        self.assertNotIn(gone, flat)
```

- [ ] **Step 2: Run** them. Expected: FAIL.

- [ ] **Step 3: Implement.**
  - Delete `_split_basis`, `_split_parts`, `_base_splits`, `_drop_ids` and their use in `non_mapping_changes`; the `criteria_drop` key returns to the generic "changed" rule. Delete `TestReviseSplit` and `TestBaseSplit`.
  - Revise prompt (`docs/new-config-prompt.md`, revise block): two steps, (1) name unnumbered headings a criterion needs with `section_headings: [{line, id}]`, copying the line from the attached list; (2) give each criterion the sections it reads with `section` or `sections` (on a base criterion, through `criteria_override`), using "Sections no criterion reads" to cover the proposal and leaving out references and front matter. Remove the split paragraphs, the tolerant-pattern advice (code writes patterns now) and the cap step (code fits it). Update `revise_user_prompt`'s closing sentence to name `sections` and `section_headings` and drop "replaced by parts".
  - Retry: after the revised text is built, dry-run it; if `bad_rows` is non-empty, call `ask_for_config` once more with the same prompt plus `The previous reply left these rows unresolved:` and the rows; keep the reply with fewer bad rows (ties keep the second).
  - Docs: README step 3 of "Creating a config" and the `--revise` paragraph; `writing-configs.md` (`sections`, `attachment_based`, `section_headings`; remove split text under `parent`); CLAUDE.md "Known gotchas" truncation bullet (`--revise` maps a `"*"` criterion with `sections`).

- [ ] **Step 4: Run the whole suite.** Expected: OK.

- [ ] **Step 5: Commit** `refactor: map criteria with sections; remove the split`.

---

### Task 7: Fictional NSF and NIH proposals, and every config dry-runs

**Files:**
- Create: `examples/nsf-practice/proposal.md`, `examples/nsf-practice/README.md`
- Create: `examples/nih-practice/proposal.md`, `examples/nih-practice/README.md`
- Test: `tests/test_bases.py`

**Interfaces:**
- Produces: two fictional proposals for tests and acceptance.

- [ ] **Step 1: Write the NSF proposal** for the NSF STEM K-12 solicitation (NSF 25-545): a Project Description of about 15 pages (40,000 to 48,000 characters) in markdown with `#` headings, including a "Broader Impacts" heading and a "Results from Prior NSF Support" heading, then `# References Cited`. Fictional institution and people; README says so, as `examples/igor-practice/README.md` does. Follow the global writing rules.

- [ ] **Step 2: Write the NIH proposal** for the parent R01 (PA-25-301): Specific Aims (1 page) and a Research Strategy of about 12 pages (32,000 to 38,000 characters) with Significance, Innovation and Approach headings, plus a short paragraph on the team and the environment inside Approach, then `# References`. Fictional; README as above.

- [ ] **Step 3: Write the test** in `tests/test_bases.py`:

```python
def test_every_config_dry_runs(self):
    # for every configs/*.yaml and configs/agencies/*.yaml: load_config, then
    # dry_run against examples/igor-practice/proposal.md (or the NSF/NIH fixture
    # for their bases) without raising; the NIH base against the NIH fixture and
    # the NSF base against the NSF fixture print no NO and no TRUNCATED row
```

- [ ] **Step 4: Run the whole suite.** Expected: OK.

- [ ] **Step 5: Commit** `test: fictional NSF and NIH proposals; every config dry-runs`.

---

### Task 8: Acceptance on Rivanna

**Files:** none committed (outputs in `~/draft-tests/` on Rivanna).

Run each in a detached tmux session on a login node, with logs in `~/draft-tests/`; read only dry-run and log output.

- [ ] **Step 1: Merge and pull.** Merge the branch to main, push, `git pull` on Rivanna.
- [ ] **Step 2: SPIRALE.** Draft from IGoR Appendices A, C and C.1 with `--exclude-example arpa-h-igor.yaml --proposal SPIRALE_review_input.md`, then one `--revise`. Pass: no `NO` or `TRUNCATED` row, sections 4.0 to 4.5, 10 and 11 read, `Model calls per model:` at most 25.
- [ ] **Step 3: Practice kit.** The same draft and revise against `examples/igor-practice/proposal.md`; then `run_review.sh` with the drafted config and with `configs/arpa-h-igor.yaml`, each `--outdir ~/reviews/practice-<name>`. Pass: the drafted total within 10 percent of the hand config's, as a share of each total, and every weakness in the practice kit's answer key among the drafted run's priority gaps. The practice proposal is fictional, so its reports may be read.
- [ ] **Step 4: NSF and NIH.** Draft from `~/draft-tests/nsf25545.txt` against `examples/nsf-practice/proposal.md`, and from `~/draft-tests/pa25301.txt` against `examples/nih-practice/proposal.md`, each with `--proposal` and one `--revise`. Pass: every criterion found, nothing truncated.
- [ ] **Step 5: Report** each pass or failure to the user with the dry-run rows, including the DOE mapping choice from Task 4.
