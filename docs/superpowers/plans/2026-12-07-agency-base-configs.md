# Agency Base Configs and Traced Rubric Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn a released solicitation file into a usable config by extending a committed per-sponsor base, with every model-written criterion traced to a verbatim quote of the solicitation.

**Architecture:** A new `config_loader.py` merges an `extends:` base into a solicitation config; every YAML load site goes through it. A new `trace_check.py` normalizes solicitation text and verifies quotes and point values. `draft_config.py` detects the sponsor, sends a with-base prompt, runs the trace check, and marks failures `trace: unverified`, which `run_review.sh` refuses without `--force`. Eight base configs live in `configs/agencies/`.

**Tech Stack:** Python 3 stdlib + PyYAML, `unittest`, bash.

**Spec:** `docs/superpowers/specs/2026-12-07-agency-base-configs-design.md`

## Global Constraints

- Engine and scripts stay stdlib plus PyYAML.
- No commercial model provider anywhere. Drafting reads only the public solicitation; `models`/`providers` in bases are copied from `configs/arpa-h-igor.yaml`.
- Configs without `extends` behave as now; the three example configs and `uva-kimi-example.yaml` stay unchanged and keep passing `check_config`.
- The engine knows nothing about any sponsor: it only merges YAML. Sponsor knowledge lives in `configs/agencies/` and the detection table in `draft_config.py`.
- `source` quotes: 8 to 60 words, verbatim from the solicitation.
- `points_basis` is one of `published`, `split`, `ours`.
- Agency PDFs and solicitations are never committed; quotes in configs and test fixtures are short excerpts.
- Prose in docs, comments and YAML follows the user's writing rules: no em dashes, no intensifiers (precisely, clearly, simply, crucially, ...).
- Tests: `python -m unittest discover -s tests` must stay green after every task.

## Review Focus

1. A config outside the repo (e.g. `~/reviews/x.yaml`) with `extends: agencies/nsf.yaml`, run from any cwd: the base resolves against the repo's `configs/`, not the cwd or the config's folder. Test in Task 1.
2. Solicitation text from `pdftotext` containing ligatures (`ﬁ`), non-breaking spaces, a page header inside a quoted sentence, or a word hyphenated across lines: a correct quote still passes. Tests in Task 3.
3. The model overrides or drops a base criterion id that does not exist: an error naming the valid ids, which earns the retry. Test in Task 1 (loader) and Task 4 (retry carries it).
4. The model copies a base criterion into its own `criteria` as well: the merged config has two criteria with the same `name`, which is an error. Test in Task 2.
5. A `source` that is short and generic ("Intellectual Merit") and so matches anywhere: rejected by the 8-word minimum. Test in Task 3.

---

### Task 1: Config loader with `extends`

**Files:**
- Create: `config_loader.py`
- Modify: `proposal_reviewer.py:754` (load via `load_config`), `proposal_reviewer.py:584` (`dry_run` prints the base)
- Test: `tests/test_config_loader.py`

**Interfaces:**
- Produces:
  - `config_loader.CONFIGS_DIR: Path` (= repo `configs/`)
  - `class ConfigError(Exception)`
  - `load_config(path: str | Path) -> dict`: reads YAML; if it has `extends`, loads `CONFIGS_DIR / extends` and returns `merge_configs(base, child)`. The merged dict keeps `extends`.
  - `merge_configs(base: dict, child: dict) -> dict`
  - `load_raw(path) -> dict` (plain `yaml.safe_load`, `{}` for empty)

Merge rules (from spec section 1):
- scalars and mappings: child replaces base; `rfa_context`: `base + "\n\n" + child` when both present.
- `criteria`: base criteria (each must have `id`), minus `criteria_drop` ids, with `criteria_override[id]` applied field by field, then child `criteria` appended. `criteria_drop` is a list of mappings `{id, source}` or `{id, drop_reason}`.
- `keywords`, `heading_patterns`, `required_elements`: base list + child list; `heading_patterns_replace: true` uses the child's alone.
- The merge keys `criteria_drop`, `criteria_override`, `heading_patterns_replace` are removed from the merged result.
- Errors (`ConfigError`): base file missing; base has its own `extends`; base criterion without `id`; duplicate base ids; unknown id in drop or override (message lists valid ids).

- [ ] **Step 1: Write the failing tests** in `tests/test_config_loader.py`, using a temp dir patched in as `CONFIGS_DIR`:
  - `test_no_extends_is_plain_load`: result equals `yaml.safe_load` of the file.
  - `test_child_scalar_wins` and `test_rfa_context_concatenates`: `"BASE\n\nCHILD"`.
  - `test_criteria_drop_override_append`: base ids `a,b,c`; drop `b`; override `c: {max: 9}`; child adds `d` → names `[a, c, d]`, `c.max == 9`, `c.look_for` unchanged.
  - `test_unknown_override_id_lists_valid_ids`: `ConfigError` whose message contains `a, b, c`.
  - `test_lists_append_and_heading_replace`.
  - `test_base_may_not_extend` and `test_missing_base_is_error`.
  - `test_extends_resolves_against_configs_dir_not_cwd` (Review Focus 1): child in another temp dir, `os.chdir` elsewhere, load succeeds.
  - `test_example_configs_load_unchanged`: each of the four existing configs loads equal to its raw YAML.
- [ ] **Step 2:** Run `python -m unittest tests.test_config_loader -v`. Expected: FAIL, `No module named 'config_loader'`.
- [ ] **Step 3:** Implement `config_loader.py` per the interfaces above.
- [ ] **Step 4:** In `proposal_reviewer.main`, replace the `yaml.safe_load` at line 754 with `load_config(args.config)`, exiting with the message on `ConfigError`. In `dry_run`, after the `Config:` line, print `Base: <extends>` when `cfg.get("extends")`.
- [ ] **Step 5:** Run `python -m unittest discover -s tests`. Expected: all PASS.
- [ ] **Step 6:** Add the new keys and merge rules to `.claude/rules/writing-configs.md` (Schema section: `extends`, `id`, `criteria_drop`, `criteria_override`, `heading_patterns_replace`). Commit:

```bash
git add config_loader.py proposal_reviewer.py tests/test_config_loader.py .claude/rules/writing-configs.md
git commit -m "feat: let a config extend a base config"
```

### Task 2: Checks on merged configs and bases; `run_review.sh` reads the merged config

**Files:**
- Modify: `draft_config.py` (`check_config`, new `check_base`, YAML loads at lines 273, 415, 469 go through the loader)
- Modify: `run_review.sh:98-106` (provider check), new unverified-trace check after it
- Test: `tests/test_draft_config.py`, `tests/test_run_review.py` (new; runs the embedded Python check via a small helper, see Step 4)

**Interfaces:**
- Consumes: `config_loader.load_config`, `merge_configs`, `load_raw`, `ConfigError`.
- Produces:
  - `check_config(cfg: dict) -> (errors, warnings)` now also errors on duplicate criterion `name`s and on a criterion `points_basis` not in the allowed set (when present).
  - `check_base(cfg: dict) -> (errors, warnings)`: like `check_config` but `criteria` may be absent or empty; every criterion needs `id`; ids unique; no `extends`.
  - `merged_from_text(text: str) -> dict`: `yaml.safe_load` then, if `extends`, `merge_configs(load_raw(CONFIGS_DIR/extends), child)`. Used wherever `draft_config` parsed model YAML.
  - `config_loader.unverified_criteria(cfg: dict) -> list[str]`: names of criteria with `trace == "unverified"`.

- [ ] **Step 1: Write failing tests**:
  - `test_duplicate_criterion_names_is_error` (Review Focus 4).
  - `test_bad_points_basis_is_error`.
  - `test_check_base_allows_no_criteria`, `test_check_base_needs_ids`.
  - `test_ask_for_config_checks_merged`: a fake chat reply that is a child with `extends` to a temp base; `check_config` sees the base's criteria (no "criteria is missing" error).
  - `test_unverified_criteria_lists_names`.
  - `tests/test_run_review.py::test_uva_provider_found_in_base` and `test_unverified_trace_refused`: run `python3 -c` with the same snippet `run_review.sh` uses (move the snippet into `config_loader.py` as `python3 config_loader.py --has-provider uva CONFIG` and `--unverified CONFIG`, exit status 0/1, so the shell and the test call the same code).
- [ ] **Step 2:** Run `python -m unittest discover -s tests`. Expected: the new tests FAIL.
- [ ] **Step 3:** Implement the interfaces. In `ask_for_config`, replace `yaml.safe_load(text)` with `merged_from_text(text)` and treat `ConfigError` like a YAML error (one more attempt naming it; Review Focus 3).
- [ ] **Step 4:** In `run_review.sh`, replace the inline `PYEOF2` provider snippet with `python3 "$REPO/config_loader.py" --has-provider uva "$config"`. After the dry-run block, add: if `python3 "$REPO/config_loader.py" --unverified "$config"` prints names, `die` listing them with "These criteria failed the trace check (marked `trace: unverified`). Fix them, remove the mark, or pass --force." unless `force=1`, in which case echo that it submits anyway.
- [ ] **Step 5:** Run `python -m unittest discover -s tests` and `bash -n run_review.sh`. Expected: PASS, no syntax error.
- [ ] **Step 6:** Commit `feat: check merged configs; refuse unverified traces in run_review.sh`.

### Task 3: Trace check

**Files:**
- Create: `trace_check.py`
- Test: `tests/test_trace_check.py`

**Interfaces:**
- Produces:
  - `normalize(text: str) -> str`: NFKC (handles ligatures), soft hyphens removed, `-\n` joining a split word removed, curly quotes and en/em dashes to ASCII, NBSP to space, case folded, whitespace collapsed.
  - `quote_found(quote: str, norm_text: str, max_gap: int = MAX_GAP) -> bool`: true if `normalize(quote)` is a substring; otherwise true if the quote's tokens appear in order in the text's tokens with at most `max_gap` tokens between consecutive quote tokens. `MAX_GAP = 6` to start; Task 13 tunes it. Approach: index text token positions by word; for each position of the first quote token, extend greedily to the nearest next match within the gap.
  - `@dataclass TraceResult: errors: list[str]; unverified: list[str]; ours: list[str]` (`unverified` = criterion names to mark; `ours` = names with `points_basis: ours`).
  - `check_trace(child: dict, solicitation_text: str) -> TraceResult`. Checks, per spec section 6:
    - every item in child `criteria`, and every `criteria_override` entry whose keys are not a subset of `{section, group}`, has `source` of 8 to 60 words that `quote_found`;
    - `points_basis: published`: `max` appears in `source` as a number (`\b{max}\b`, a `%` after it counts);
    - `points_basis: split`: has `parent`; criteria sharing a parent sum to a number that appears in every one of their sources;
    - each `criteria_drop` entry has a found `source` or a `drop_reason`;
    - a missing `points_basis` on a child criterion is an error.
    For an override the checked `max`/`points_basis` are the override's own fields.
  - `mark_unverified(yaml_text: str, names: list[str]) -> str`: inserts a `trace: unverified` line, at the criterion's key indentation, directly after that criterion's `name:` line, so comments survive. Verifies by reloading; raises `ValueError` if a name was not marked.

- [ ] **Step 1: Write failing tests**, with short solicitation excerpts as string fixtures:
  - `test_exact_quote_found`, `test_quote_not_in_text_is_error`.
  - `test_ligature_nbsp_hyphenation_page_header` (Review Focus 2): text `"The pro-\nposal must de­scribe the ﬁnal plan.\nNSF 26-512   Page 7\nfor dissemination"`; quote `"The proposal must describe the final plan for dissemination"` passes.
  - `test_too_short_quote_is_error` (Review Focus 5): `"Intellectual Merit"` errors though it is in the text.
  - `test_too_long_quote_is_error` (61 words).
  - `test_published_max_must_appear`: source "... (up to 25 points)" with `max: 25` passes, `max: 20` errors.
  - `test_percentage_counts_as_published`: "Criterion 1 (50%)" with `max: 50` passes.
  - `test_split_sums_to_parent_figure`: two criteria, parent "Approach", maxes 15 + 10, source holds "25 points": pass; 15 + 15: error.
  - `test_mapping_only_override_needs_no_source`.
  - `test_drop_needs_source_or_reason`.
  - `test_ours_listed`.
  - `test_mark_unverified_keeps_comments`: YAML with a comment; after marking, comment present, `yaml.safe_load` shows `trace: unverified` on the named criterion only.
- [ ] **Step 2:** Run `python -m unittest tests.test_trace_check -v`. Expected: FAIL, no module.
- [ ] **Step 3:** Implement `trace_check.py`.
- [ ] **Step 4:** Run `python -m unittest discover -s tests`. Expected: PASS.
- [ ] **Step 5:** Document `source`, `points_basis`, `parent`, `drop_reason`, `trace` in `.claude/rules/writing-configs.md`. Commit `feat: trace each drafted criterion to the solicitation`.

### Task 4: Drafting with a base

**Files:**
- Modify: `draft_config.py` (detection table, `--base`/`--no-base`, with-base prompt, trace check, marking, notes)
- Modify: `docs/new-config-prompt.md` (third prompt block; trace rules added to the full-config prompt)
- Create: `configs/agencies/README.md` (one paragraph: what a base is, that each is reviewed once by a person, how to add one)
- Test: `tests/test_draft_config.py`

**Interfaces:**
- Consumes: Task 2 `check_config`, `check_base`, `merged_from_text`; Task 3 `check_trace`, `mark_unverified`, `TraceResult`.
- Produces:
  - `SPONSORS: list[dict]`, each `{"base": "agencies/nsf.yaml", "propose": regex, "confirm": regex, "label": str}`. Empty at the end of this task; Tasks 5 to 12 add rows.
  - `detect_sponsor(text: str, sponsors=SPONSORS) -> tuple[str | None, str]`: `propose` searched in `text[:20000]`, `confirm` in the whole text, both case-insensitive. Returns `(base, reason)` when exactly one row passes both; otherwise `(None, reason)` where reason says none matched, which rows proposed but failed to confirm, or which rows tied.
  - `load_prompts(doc_text) -> (draft, revise, extend)`: now 3 blocks, so `len(parts) == 7`.
  - `extend_user_prompt(extend_prompt, solicitation, base_path, example_child, schema_text) -> str`
  - `write_outputs(out, text, notes, model, trace: TraceResult | None = None)`: appends `## Trace check failures` (one line per error) and `## Weights we chose` (names from `trace.ours`) to the notes when non-empty.
  - CLI: `--base NAME` (e.g. `nsf`, resolved to `agencies/nsf.yaml`) and `--no-base`; mutually exclusive; ignored with `--revise`.
- The with-base prompt (third block in `docs/new-config-prompt.md`) must tell the model: return only an extending config starting `extends: <base>`; never repeat a base criterion; use `criteria_override` or `criteria_drop` (by `id`) where the solicitation changes or omits one; add solicitation-specific criteria; every written criterion and override carries `source` (8 to 60 words, verbatim) and `points_basis`; split criteria carry `parent`; drops carry `source` or `drop_reason`; then the notes table and doubts as today. The full-config prompt gains the same `source`/`points_basis` rules. The example child is an inline YAML snippet in that block extending `agencies/nsf.yaml` with one override, one drop and one added criterion.
- `ask_for_config(chat_fn, model, user_prompt, num_ctx=None, solicitation_text=None)`: when `solicitation_text` is given, trace errors join the problems that earn the retry. Returns `(text, notes, warnings, trace)`.
- After the final attempt, if `trace.unverified`, the text written is `mark_unverified(text, trace.unverified)`, and each error is printed as `  check: ...`; each `ours` name is printed as `  check: weight chosen by the model: <name>`.

- [ ] **Step 1: Write failing tests**:
  - `test_doc_holds_three_prompts` (replaces `test_doc_holds_both_prompts`).
  - `test_detect_one_match`, `test_detect_none`, `test_detect_propose_without_confirm_falls_back` (reason names the row), `test_detect_tie_falls_back`; use a local two-row table.
  - `test_extend_prompt_attaches_base_and_schema`.
  - `test_trace_errors_earn_a_retry`: fake chat returns a child whose source is not in the solicitation, then a fixed one; second is returned.
  - `test_unverified_marked_after_last_attempt`: both replies fail; written YAML carries `trace: unverified`; notes contain `## Trace check failures`.
  - `test_ours_listed_in_notes`.
  - `test_unknown_base_id_earns_retry` (Review Focus 3).
- [ ] **Step 2:** Run `python -m unittest tests.test_draft_config -v`. Expected: new tests FAIL.
- [ ] **Step 3:** Implement. In `main`: after reading solicitation text, pick the base (`--base`, `--no-base`, else `detect_sponsor` on the joined text), print `Base: <base> (<reason>)` or `No base: <reason>; drafting a full config.`, build the matching prompt, pass `solicitation_text` to `ask_for_config`.
- [ ] **Step 4:** Run `python -m unittest discover -s tests`. Expected: PASS.
- [ ] **Step 5:** Update the README "Creating a config" section and the `draft_config.py` docstring: the sponsor is detected, the user reads only `check:` lines and the notes' two sections, `--base`/`--no-base`. Update CLAUDE.md's architecture list with `config_loader.py`, `trace_check.py`, `configs/agencies/`. Commit `feat: draft configs that extend a sponsor base`.

### Task 5: `--revise` on extending configs

**Files:**
- Modify: `draft_config.py` (`revise_user_prompt`, revise branch of `main`)
- Modify: `docs/new-config-prompt.md` (revise block: an extending config is edited only via `heading_patterns`, `heading_patterns_replace`, and mapping-only `criteria_override`)
- Test: `tests/test_draft_config.py`

**Interfaces:**
- Produces:
  - `non_mapping_changes(old: dict, new: dict) -> list[str]`: differences outside `MAPPING_KEYS = {section, group, heading_patterns, heading_patterns_replace, stop_marker, max_section_chars, num_ctx}`, counting new `criteria_override` entries as allowed only when mapping-only. Each difference is a problem that earns the retry, for extending and plain configs alike.
  - `revise_user_prompt(revise_prompt, dryrun_text, config_text, headings, schema_text, merged_text=None)`: when `merged_text` is given, it is attached as "the merged config, for reference; edit only the extending file".

- [ ] **Step 1: Write failing tests**: `test_revise_may_add_mapping_override`, `test_revise_may_not_change_max` (problem named), `test_revise_prompt_attaches_merged`.
- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement; the revise branch loads with `load_config` for the dry run and passes the old child dict to the check.
- [ ] **Step 4:** Run `python -m unittest discover -s tests`. Expected: PASS.
- [ ] **Step 5:** Commit `feat: revise the mapping of an extending config`.

### Tasks 6 to 13: one base config per sponsor

Each base is its own task, so one can be rejected without the others. They share this procedure; the table after it gives each task's specifics.

**Files (per base):**
- Create: `configs/agencies/<base>.yaml`
- Modify: `draft_config.py` (one `SPONSORS` row)
- Test: `tests/test_bases.py` (created by the first base task; each later task adds its cases)

**Interfaces:**
- Consumes: Task 2 `check_base`, `check_config`; Task 1 `merge_configs`; Task 4 `SPONSORS`, `detect_sponsor`.

- [ ] **Step 1: Research.** Read the sponsor documents listed in the table at their current versions, using the web-fetch agent. Record each document's title, URL, version or effective date, and today's date. Find two recent real solicitations from that sponsor and note their numbers and the phrase that confirms they are the kind the base covers. Download any files into the session scratchpad, never the repo.
- [ ] **Step 2: Write the failing tests** in `tests/test_bases.py`:
  - `test_<base>_passes_check_base`;
  - `test_<base>_merged_with_minimal_child_passes_check_config` (child: `extends`, `name`, and one criterion if the base has none);
  - `test_<base>_detected` and `test_<base>_not_detected_without_confirm`: short excerpts of the two real solicitations' first lines, under 200 characters each, as string fixtures;
  - a cross-base test, `test_no_other_base_claims_<base>_fixtures`.
- [ ] **Step 3:** Run `python -m unittest tests.test_bases -v`. Expected: FAIL.
- [ ] **Step 4: Write the base.** Header comment: the source documents from Step 1, and, when weights are ours, how they follow the sponsor's stated emphasis. Keys: `name`, `reviewer_role`, `rfa_context` (sponsor framing only), `models` and `providers` copied from `configs/arpa-h-igor.yaml`, `heading_patterns` for the sponsor's standard outline, `stop_marker` for its references heading, standard `keywords`, and `criteria` with `id` (prefix in the table), `look_for` in the sponsor's own words, `source` (a quote from the sponsor document), and `points_basis`. Add the `SPONSORS` row.
- [ ] **Step 5:** Run `python -m unittest discover -s tests`. Expected: PASS.
- [ ] **Step 6:** Commit `feat: add the <sponsor> base config`.

| Task | Base | Sources to read | id prefix | Confirming test | Notes |
|---|---|---|---|---|---|
| 6 | `nsf.yaml` | Current PAPPG: merit review criteria and Project Description requirements | `nsf.` | PAPPG merit review criteria cited | IM and BI, five elements each; weights ours. Required "Broader Impacts" heading as a keyword. |
| 7 | `nih-research.yaml` | NIH Simplified Review Framework notices; SF424 (R&R) Research Strategy instructions | `nih.` | R-series activity code (R01, R21, R03, R34, ...) | Factors 1 to 3; Factor 3 is not individually scored, so give it a small weight and say why. K, F, T, P must not confirm. |
| 8 | `doe-science.yaml` | 10 CFR 605 merit review criteria; a current Office of Science FOA | `doe.` | "Office of Science" and a 10 CFR 605 citation | Budget-reasonableness criterion is scored from a separate volume: leave it out with a comment. Must not claim `doe-genesis-16a`'s FOA (test). |
| 9 | `dod-cdmrp.yaml` | CDMRP General Application Instructions; two current program announcements | `cdmrp.` | A CDMRP program name (e.g. "Congressionally Directed Medical Research Programs") | Criteria vary by award mechanism: include only criteria common to both announcements read; criteria-less is acceptable. |
| 10 | `gates.yaml` | Gates Foundation proposal guidance; a Grand Challenges call | `gates.` | "Gates Foundation" or "Grand Challenges" plus a funding-call phrase | Likely criteria-less. |
| 11 | `simons.yaml` | Simons Foundation application guidance | `simons.` | "Simons Foundation" plus a funding-call phrase | Likely criteria-less. |
| 12 | `sloan.yaml` | Sloan Foundation proposal guidelines | `sloan.` | "Alfred P. Sloan Foundation" plus a proposal-guideline phrase | Likely criteria-less; outline from the guidelines. |
| 13 | `rwjf.yaml` | Two RWJF calls for proposals | `rwjf.` | "Robert Wood Johnson Foundation" and "Call for Proposals" | Selection criteria change per call: base holds framing and outline. |

### Task 14: Tune the match tolerance, run end to end, and hand the bases to the user

**Files:**
- Modify: `trace_check.py` (`MAX_GAP` only, if the data says so)
- Modify: README timing/notes if anything new is observed

- [ ] **Step 1:** For each of the eight sponsors, run `pdftotext -layout` on one real solicitation (scratchpad). Hand-pick five correct quotes from its evaluation section, including one from a table row, and run `quote_found` on each at `MAX_GAP` 0, 3, 6, 10. Record the pass counts. Set `MAX_GAP` to the smallest value that passes all 40, and add a comment with the date and the counts. Run `python -m unittest discover -s tests`; expected PASS.
- [ ] **Step 2:** On Rivanna (UVA API; see memory `uva-rc-genai-api`), run `python draft_config.py SOLICITATION.pdf --out /tmp/$USER-<base>.yaml` for one solicitation per federal base and one foundation call. Expected: `Base: agencies/<base>.yaml (...)` printed, a config written, and every `check:` line traceable to a real problem. Paste the `check:` lines and the detection line into the session; never paste a proposal draft.
- [ ] **Step 3:** Commit any `MAX_GAP` change: `fix: set the trace-match tolerance from real solicitations`.
- [ ] **Step 4:** Ask the user to review each base in `configs/agencies/` once, against the source documents named in its header, with the weights first. Record approval in each base's header comment (`Reviewed by the user on <date>`), then commit.
