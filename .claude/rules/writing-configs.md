---
description: How to author a proposal config (rubric + keywords). Load when working in configs/.
paths:
  - "configs/**"
---

# Writing a proposal config

A config is one YAML file per funding opportunity. The engine reads it; you never edit
`proposal_reviewer.py` to add a proposal.

## Schema

- `base_copied_from` (written by `draft_config.py`): `{file, sha256, copied,
  dropped}`. A drafted config that extended a base is saved with the base merged in
  and `extends` removed, so later edits to the base cannot change the rubric of a
  proposal under review. `dropped` keeps the `criteria_drop` entries. The engine
  ignores the key; `--dry-run` prints it.
- `extends` (optional): path under `configs/` of a base config, for example
  `agencies/nih-research.yaml`. The base supplies shared criteria, keywords and context; this file
  adds to or overrides it. One level only: a base may not itself extend. Merge rules:
  scalars and mappings in this file replace the base's; `rfa_context` is the base's text,
  a blank line, then this file's; `keywords`, `heading_patterns` and `required_elements`
  are the base's list followed by this file's; `criteria` is the base's criteria minus
  `criteria_drop`, with `criteria_override` applied, followed by this file's own.
  A config without `extends` loads as written. A child's `total_points` and
  `section_totals` replace the base's wholesale (mapping rule), so a child that adds or
  drops criteria sets `total_points` to the new sum and, if it sets `section_totals`,
  repeats every base group's entry with its total and adds any new group's.
- `criteria_drop` (with `extends`): list of `{id, source}` or `{id, drop_reason}`
  mappings naming base criteria to leave out, with the solicitation text or the reason.
  An unknown id is an error that lists the valid ids. `draft_config.py` lists every
  drop in `unverified_drops`, quote found or not, so a person confirms each one.
- `criteria_override` (with `extends`): map of base criterion `id` to the fields to
  replace, for example `c: {max: 9}`. Other fields of that criterion are kept. A
  drafted override may change weight and mapping fields only (`max`, `points_basis`,
  `source`, `parent`, `section`, `sections`, `attachment_based`); `draft_config.py`
  refuses one that changes `look_for`, `name`, `group` or `id`, or sets `max` below 1,
  so a base criterion's reviewed wording reaches every config.
- Trace fields, written by `draft_config.py` and checked by `trace_check.py` against the
  solicitation (`check_trace`):
  - `source` (per criterion, also on a `criteria_override` that changes more than
    `section`, `sections` or `group`): a verbatim quote of 8 to 60 words from the solicitation,
    or a list of up to three such quotes when the criterion rests on passages in
    different places. Each quote is looked up as one continuous passage; a quote that
    joins passages fails, and the retry message says so. Ligatures, soft hyphens,
    line-break hyphenation (as a broken word or as a compound such as "high-quality")
    and page headers inside the quote's span are tolerated.
  - `points_basis`: `published` (`max` appears in `source`, a `%` after it counts),
    `split` (the sponsor gives one figure for several criteria; each needs `parent`, and
    the criteria sharing a parent sum to a figure found in every one of their sources) or
    `ours` (the sponsor gave no points; the value is our weighting, and is listed for
    review). A child criterion without it is an error.
  - `parent`: the sponsor's criterion name that a `split` criterion belongs to, for a
    sponsor that publishes one figure shared by several criteria.
  - `drop_reason`: on a `criteria_drop` entry, in place of `source`, when no quote
    supports the drop.
  - `trace: unverified`: inserted after a criterion's `name:` line by `mark_unverified`
    when its trace check failed, so the criterion can be found and fixed by hand.
    A failing `criteria_override` entry gets the same `trace: unverified` inside its
    mapping (it merges onto the criterion). A failing `criteria_drop` entry has its id
    listed in a top-level `unverified_drops: [ids]`. A failing `rfa_context`
    statement is listed in a top-level `unverified_context` ("statement N", "text
    without a source" or "all statements"). `run_review.sh` refuses a config with any
    of these (`dropped: <id>`, `rfa_context: <entry>`) until a person checks them.
  - `rfa_context_sources` (on a drafted config's own `rfa_context`): a list of
    `{says, source}`, one per statement. `says` is the statement as written in
    `rfa_context`; `source` is a 5-to-60-word verbatim quote it rests on, or a list of
    up to three (shorter
    than a criterion's 8, since both the statement and the quote must match). Together the
    `says` entries must cover `rfa_context`. The check confirms each quote is in the
    solicitation, not that the statement stays within it; the notes list each pair
    under "Program context sources" for a person to read. The engine ignores the key.
- `heading_patterns_replace` (with `extends`): `true` uses this file's `heading_patterns`
  alone instead of appending them to the base's.
- `name`: human label shown in report headers.
- `total_points`: grand total (defaults to the sum of criterion maxes if omitted).
  For a config without `extends`, `draft_config.py` resets it to that sum, with a
  `check:` line, when every criterion's weight is `points_basis: ours`; with published
  or split weights a mismatch stays a warning. For a config with `extends` it never
  resets a total: each base group keeps the base's points, changed only by a drop or a
  published figure, sub-criteria share what the base criteria leave (see `keep`), and
  `total_points` must equal the sum of `section_totals`. A drafted reply that breaks
  this is sent back.
- `reviewer_role`: persona injected into the system prompt
  (e.g. "an experienced CDC peer reviewer scoring a cooperative-agreement application").
- `models`: exactly two model refs, **different families** where the backend offers a
  choice. A bare tag (`qwen2.5:32b`) is a local Ollama model; a `provider:model` ref
  (`uva:Kimi K2.5`) resolves against `providers` below. When both slots name the same
  model the engine treats the run as single-family: it widens the second sample's
  temperature and rewrites the combined report so it claims consistency, not agreement.
- `providers` (optional): non-Ollama backends, keyed by the prefix used in `models`.

      providers:
        uva:
          kind: openai                                    # OpenAI-compatible chat API
          base_url: https://open-webui.rc.virginia.edu/api/
          api_key_env: UVARC_GenAI_API                    # NAME of an env var, never a key

  `api_key_env` names an environment variable read from the real environment or `.env`;
  a literal `api_key:` is rejected, because configs are committed and keys must not be.
  Only self-hosted or institutional endpoints belong here — never a commercial provider.
  Confirm a machine can reach one with `--check-provider`.
- `top_recommendations` (optional): number of items in the combined report's synthesized
  "Top recommendations" section. Defaults to 7.
- `synthesis_model` (optional): which model writes the synthesized recommendations.
  Defaults to the first entry in `models` (no extra pull needed). It is a post-combine
  step that reuses a reviewer model, not a third reviewer. It may carry its own
  `provider:` prefix and is resolved against its own backend, so naming a local model
  here while the ensemble runs remotely (or the reverse) works.
- `stop_marker` (optional): truncate the scored text at this string: at the first
  markdown `#` heading line holding it, or, when no heading holds it, at its first
  occurrence (so a table-of-contents link does not cut the whole proposal). `--dry-run`
  prints how much text it keeps; use it to drop references/appendices the last section would otherwise absorb.
  The keyword scan still reads the whole document, so a keyword may name an appendix.
  A criterion scored from material after the marker cannot be reviewed; list it in the
  notes rather than as a criterion.
- `heading_patterns` (optional): `[{pattern: <regex>, id: "4.1"}, ...]`. Assigns section IDs
  to headings that carry no usable number of their own, so a proposal whose outline is
  unnumbered ("TA1. Digital Twins") can still be scored section by section instead of
  collapsing to `section: "*"`. Checked before the numbered passes; TOC lines (containing
  `....`) and table-of-contents links (`[TA1. ...](#ta1)`) are skipped. Make the patterns fussy — a loose `^TA4\.` also matches subtask
  labels and padded table cells, and only the FIRST match wins, so a stray hit early in the
  document silently anchors the section in the wrong place. Verify with `--dry-run`.
- `section_headings` (written by the model during `draft_config.py --revise`, never
  kept in a saved config): `[{line: <a heading line copied from the draft>, id: "4.1"}]`.
  The script writes a `heading_patterns` entry for each line and removes the key.
  Quote each id: unquoted, `4.10` parses as the number 4.1. An entry with an unquoted
  id, or a line no pattern can find first in the draft, is sent back to the model.
  So is a `heading_patterns` entry the model writes itself whose first match is not
  a heading line, unless the parser finds that section without it.
- `unscored_sections` (optional): quoted ids of parts of the draft the solicitation
  does not score, such as references or biographical sketches (`["8", "9"]`). The dry
  run leaves them out of "Sections no criterion reads" and lists them as "Sections
  marked unscored". `draft_config.py --revise` treats any other unread section like a
  `NO` row and asks the model again, so each section is either read by a
  criterion or listed here.
- `max_section_chars` (optional): per-criterion cap on section text sent to the model.
  Defaults to 14000. Raise it when `--dry-run` flags `⚠ TRUNCATED`. `draft_config.py`
  given `--proposal` raises it (and `num_ctx`) itself to hold the largest section a
  criterion maps to, with a `check:` line; whole-document criteria are left out.
  A criterion with `sections` counts each of its sections.
- `num_ctx` (optional): Ollama context window, default 16384 tokens. Raise it *with*
  `max_section_chars` — at roughly 4 chars/token a section that fits the cap but
  overflows the window is dropped by the model instead of by us, which looks like a
  confidently wrong score rather than an error. `--dry-run` prints both and flags
  `⚠ EXCEEDS num_ctx`. 27-32B models run fine at 32768 on a 64GB machine.
- `rfa_context` (optional): text appended to every criterion prompt for shared framing.
- `required_elements` (optional): attachments this opportunity mandates that the narrative
  can only reference (e.g. `"letters of support"`). A criterion whose name/`look_for`
  mentions one is ranked as a hard compliance item, and the list is named in the synthesis
  prompt. **Declare only what the solicitation actually requires** — these phrases are fed
  to the model as things a proposal must contain, so an inherited or aspirational entry
  becomes a confidently-worded recommendation to add something nobody asked for. Omit the
  key entirely when the opportunity mandates nothing; a missing section is still flagged.
- `section_groups`: map a section-id prefix → the scored section it rolls up into.
- `section_totals`: published subtotal per scored section (drives the overall-scores table).
- `criteria`: list of scored items, each:
  - `id` (optional): stable name for the criterion. Required on every criterion of a
    base config, since `criteria_drop` and `criteria_override` refer to it.
  - `section`: numbered narrative id (`"1.2"`) OR `"*"` for whole-document. A section
    with no text of its own before its first subsection reads its subsections
    (`"7"` reads 7.1 and 7.2).
  - `sections` (in place of `section`): the criterion reads several sections. Either a
    list (`["4.1", "4.2"]`, equal weights) or a mapping of id to a positive relative
    weight (`{"4.1": 2, "4.2": 1}`). `"*"` may not appear in it. Each section, or each
    batch of consecutive sections whose text fits `max_section_chars`, is scored out
    of the criterion's full `max`, and the criterion's score is the weighted mean,
    rounded half up to a whole point. A missing section scores 0 and keeps its
    weight. A `criteria_override` that sets `sections` replaces the base criterion's
    `section`. `--dry-run` prints one row per section, tagged `[i/n]`, and the model
    calls per model.
  - `name`, `max`, `look_for` (what reviewers reward).
  - `keep` (base configs only, optional): the points the criterion keeps when a drafted
    config adds sub-criteria beside it in its group. `draft_config.py` refuses a reply
    that adds sub-criteria to the group and gives the criterion any other `max`; the
    sub-criteria share the rest. A person sets it when reviewing the base. A group
    with a base criterion that has no `keep` takes no new criteria: a drafted config
    puts the solicitation's own criteria in a new group, with its own `section_totals`
    entry, and `total_points` rises by it. Every criterion a drafted config adds must
    resolve to a group (its `group`, or its section through `section_groups`).
  - `group` (optional): overrides prefix-based grouping; **required when `section: "*"`
    or when `sections` lists more than one id**.
  - `attachment_based` (optional, `true` or `false`): the criterion rests mostly on
    attachments the engine does not read (biosketches, a facilities document), so its
    score comes from what the narrative says about them. The combined report prints
    "(attachment-based)" beside its score.
- `keywords`: deterministic regex scan. Each entry: `pattern` (a regex, matched without regard to case), `category`,
  optional `label`. Use these for exact, checkable requirements models gloss over —
  named platforms/hubs, required attachments, specific mandated phrases.

## Procedure to add a proposal

`draft_config.py` automates steps 1-4 and the mapping fixes in 6 (see
https://dads2busy.github.io/proposal-reviewer/guide/config/). Whether drafted by hand or by model, step 2
still needs a person to check the rubric against the solicitation.

1. Copy the closest existing config in `configs/` as a starting point.
2. Transcribe the RFA/NOFO scoring table into `criteria` with the exact point caps.
3. Set each `section` (or `sections`) id to match the draft's actual numbered headings.
4. Add `keywords` for the small, exact requirements (the ones worth few points but easy to miss).
5. Run `--dry-run` against the draft; confirm every criterion resolves to a found section
   with a sensible word count, and that no row is flagged `⚠ TRUNCATED`.
6. Adjust `stop_marker` / `heading_patterns` / section ids until the mapping is clean, then
   do a full run.

## Patterns by example

- `configs/cdc-ip-26-0102.yaml` — section-targeted point rubric (100 pts).
- `configs/doe-genesis-16a.yaml` — whole-document scoring with `section: "*"` + `rfa_context`.
- `configs/arpa-h-igor.yaml` — `heading_patterns` for an unnumbered outline, plus a raised
  `max_section_chars`; also shows how to weight a rubric the sponsor publishes without
  points, and how to omit a criterion scored against a document you aren't reviewing.
