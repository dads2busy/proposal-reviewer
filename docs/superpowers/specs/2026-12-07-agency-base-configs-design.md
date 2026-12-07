# Agency base configs and a traced rubric: design

_2026-12-07_

## Why

The config decides whether a review is any use: a wrong criterion, a miscopied point
value or a bad section mapping produces a confident report about the wrong rubric.
Today `draft_config.py` asks a model to write the whole config from the solicitation
and three unrelated example configs, and two steps stay manual: a person checks the
rubric against the solicitation, and the section mapping is fixed against the draft.

Most of what a config holds is not specific to the solicitation. NSF, NIH, DOE and
DoD CDMRP apply standard review criteria and publish standard proposal outlines and
templates; the large foundations publish standing proposal guidelines. A solicitation
mostly adds to that: extra criteria, program context, page limits, required phrases.

## Goal

Given only the solicitation file the sponsor released, produce a config that can be
used without a person reading it, except for items the script flags.

## Non-goals

- Fetching solicitations by NOFO number or URL. The user downloads the file.
- Calibrating scores against funded proposals. Possible later; not here.
- Changing how the engine scores (the 0-to-`max` points model stays; see Points).
- Bases for every sponsor. The first set is listed below; others fall back to
  today's path.

## Anti-goals

- A config that looks trusted but holds a criterion the solicitation does not have,
  or a point value it does not publish. The trace check exists to prevent this.
- Agency or foundation knowledge baked into `proposal_reviewer.py`. The engine learns
  only how to merge two YAML files; everything about a sponsor lives in `configs/`.
- Sending a draft to a commercial provider. Unchanged: config drafting reads only the
  public solicitation, and still runs on UVA's service or local Ollama.

## Approaches considered

- **A. Base configs that a solicitation config extends (chosen).** A config may name a
  base with `extends:`; the engine merges them. The model writes only what the
  solicitation adds or changes, so it never retypes the standard criteria and cannot
  miscopy them. Cost: a small, generic merge in the engine.
- **B. Bases as prompt material only.** No engine change; the model receives the base
  as its lead example and writes a full config. It re-copies the standard criteria
  every time, and a trace check catches a garbled quote but not a correct quote
  attached to the wrong criterion or `max`.
- **C. Fixed templates with blanks.** The model returns a small JSON object and a
  script assembles the YAML. Most deterministic, but it breaks on solicitations that
  restructure the rubric, which DoD BAAs and foundation calls often do.

The user chose A.

## Design

### 1. `extends` in the engine

A config may carry `extends: agencies/nsf.yaml` (path relative to `configs/`). The
engine loads the base, then the solicitation config, and merges:

- Scalars and mappings (`reviewer_role`, `rfa_context`, `stop_marker`, `providers`,
  `section_groups`, `section_totals`, `max_section_chars`, ...): the solicitation value
  replaces the base value. `rfa_context` is the exception: the two are concatenated,
  base first, so the agency framing survives a program-specific summary.
- `criteria`: base criteria carry an `id` (e.g. `nsf.im.potential`). The solicitation
  config may give `criteria_drop: [ids]`, `criteria_override: {id: {fields}}` (partial,
  field-by-field), and `criteria` (new criteria, appended after the base's). An unknown
  id in drop or override is an error.
- `keywords`, `heading_patterns`, `required_elements`: base list first, solicitation
  list appended. `heading_patterns` order matters (first match wins), so appended
  solicitation patterns are checked after the base's; a solicitation needing to
  replace them sets `heading_patterns_replace: true`.
- One level only: a base may not itself `extends`. A missing base file is an error
  raised before any model call, and `--dry-run` prints which base was merged.

`id` and `source` (below) are ignored by scoring. Configs without `extends` behave
as now, so the three existing configs need no change.

### 2. The first set of bases

Under `configs/agencies/`:

| Base | Built from |
|---|---|
| `nsf.yaml` | PAPPG merit review criteria (Intellectual Merit, Broader Impacts, five elements each) and the Project Description requirements, including the required Broader Impacts heading |
| `nih-research.yaml` | NIH Simplified Review Framework for research project grants (R01, R21, R03, ...) and the Research Strategy outline (Specific Aims, Significance, Innovation, Approach) |
| `doe-science.yaml` | DOE Office of Science merit review criteria (10 CFR 605) and its standard narrative outline |
| `dod-cdmrp.yaml` | The standing structure of CDMRP program announcements and their General Application Instructions |
| `gates.yaml` | Gates Foundation published proposal guidance, including Grand Challenges calls |
| `simons.yaml` | Simons Foundation published application guidance |
| `sloan.yaml` | Sloan Foundation proposal guidelines |
| `rwjf.yaml` | RWJF call-for-proposals structure and its usual selection-criteria section |

Each base holds: `reviewer_role`, agency framing for `rfa_context`, the standard
criteria with `id`, `look_for` written from the agency's own language, a `source`
quote and weights (see Points), `heading_patterns` for the agency's standard outline,
standard `keywords` (e.g. NSF's "Broader Impacts" heading), `stop_marker` for the
standard references heading, and `models`/`providers` copied from `arpa-h-igor.yaml`.

Foundation bases will be thinner: foundations publish less standard review language,
and much of the rubric comes from the individual call. A foundation base may hold no
criteria at all, only outline, framing and role, and that is acceptable.

The header comment of each base records the documents it was built from: title,
URL, version or effective date, and the date retrieved. Bases are researched and
written once, reviewed once by a person (the user), and committed. They are
re-checked when the agency revises its documents (e.g. a new PAPPG).

NIH mechanisms outside research project grants (K, F, T, P) use different criteria
and are not covered by `nih-research.yaml`; they fall back.

### 3. Points

The engine stays on 0-to-`max` points. Where a sponsor publishes points, the config
uses them. Where it does not (NSF, NIH's 1-to-9 overall impact scale, most
foundations), the base fixes weights once that follow the sponsor's stated emphasis,
with a comment saying the weights are ours, as `arpa-h-igor.yaml` does. Each
criterion records which applies:

    points_basis: published   # or: ours

### 4. Detecting the sponsor

`draft_config.py` extracts the solicitation text, then picks a base by deterministic
patterns on the first pages: solicitation numbers (`NSF \d\d-\d{3}`, `PAR-\d\d-`,
`RFA-[A-Z]{2}-`, `DE-FOA-`, `HT9425-` and CDMRP program names) and foundation names.
The patterns live in one table in `draft_config.py`. A number prefix alone is not
enough, because the prefixes reach further than the bases (`PAR-`/`RFA-` also cover
K, F, T and P announcements; `DE-FOA-` covers every DOE office, including the Genesis
FOA in `doe-genesis-16a.yaml`). Detection has two stages (builder's call, recorded
here): the prefix or name proposes a base, and a confirming test must also pass: an
R-series activity code for `nih-research`, "Office of Science" plus a citation of the
merit review criteria for `doe-science`, a CDMRP program name for `dod-cdmrp`, the
PAPPG merit review criteria for `nsf`. If none matches, more than one matches, or the
confirming test fails, it falls back to today's full-config path. The model is also
told it may drop a base criterion the solicitation does not use, with a traced
`source` or `drop_reason`. `--base NAME` and `--no-base`
override detection. The chosen base, and why, is printed.

### 5. What the model writes

With a base, the prompt sends: the solicitation, the base, the schema, and one
example of an extending config. The model returns only the extending config:
`extends`, `name`, `rfa_context` for this program, `criteria_drop`/`criteria_override`
where the solicitation changes a standard criterion, new `criteria` for
solicitation-specific ones (e.g. NSF "additional solicitation-specific review
criteria"), `keywords`, `required_elements`, and length settings if the
solicitation's limits differ from the base.

Without a base, it writes a full config as today, with the trace fields required.
The prompt text stays in `docs/new-config-prompt.md` between `---` lines; the
with-base prompt is a third block there.

### 6. The trace check

Every criterion the model writes (new criteria and overrides) must carry `source:`,
a verbatim passage of the solicitation, 8 to 60 words. `draft_config.py` checks each
one against the solicitation text after normalizing both: case folded, whitespace
collapsed, soft hyphens and end-of-line hyphenation joined, curly quotes and dashes
mapped to ASCII. Rules:

- A `source` that does not occur in the normalized solicitation is an error.
- A criterion with `points_basis: published` must have its `max` appear as a number
  inside its `source`. Otherwise it is an error. Where the sponsor publishes
  percentages ("Criterion 1 (50%)", common at DOE and CDMRP), the percentage counts
  and `total_points` is 100 (builder's call).
- A published criterion split into narrower ones carries `points_basis: split` and
  `parent:` naming the published criterion. Each piece quotes the parent's passage;
  the pieces' `max` values must sum to the published figure, which must appear in
  that passage (builder's call).
- Matching tolerates PDF layout (builder's call): besides the normalization above, a
  `source` also passes if its word sequence appears in order with at most a few
  intervening tokens such as a page header or a split table cell. The tolerance is set
  by testing against real solicitations from each sponsor in the first set.
- `criteria_drop` entries need a `source` too (the passage that justifies dropping),
  or a `drop_reason: scored from a separate volume` that names a document the
  solicitation mentions.

Errors trigger the existing one-retry loop that names the problem. If they remain,
the config is still written, with the failing items listed in `.notes.md` and printed
as `check:` lines; the user reads only those.

Failures stay visible after drafting (user's decision): each failing item is marked
`trace: unverified` in the YAML. `run_review.sh` refuses to submit a config whose
merged form holds any such mark, naming the items, until the user fixes them (and
removes the mark) or passes `--force`. The engine itself ignores the key.

Weights the model chooses (`points_basis: ours` on new or overridden criteria) are
also flagged (user's decision): they are listed in `.notes.md` and printed as
`check:` lines for the user to glance at once per new config. They do not block a run. Base criteria are not traced against
the solicitation (they come from the agency documents and were reviewed once).

### 7. Section mapping without the draft

Bases carry `heading_patterns` for the sponsor's standard outline, so a draft that
follows the template maps without seeing it. `--proposal` stays optional for the
dry run, and `run_review.sh` already dry-runs before every submission, which catches
a draft that departs from the template.

`--revise` on an extending config (builder's call): it sends the model the merged
config, the dry run and the headings, and writes back only the extending file. It may
add `heading_patterns`, set `heading_patterns_replace`, or write `criteria_override`
entries that change only `section`; such mapping-only overrides need no `source`.

## Constraints

- Engine stays stdlib plus PyYAML; the merge is plain dict/list code.
- `check_config` must accept every example config and every base (tests enforce it),
  and must run on the merged config, not the extending file alone.
- Bases are committed; agency PDFs are not. Quotes in `source` are short.
- Docs to update: `writing-configs.md` (new keys, merge rules), README "Creating a
  config", `docs/new-config-prompt.md`, CLAUDE.md architecture list.

- `check_config` on a base alone runs with relaxed rules (a foundation base may have no
  criteria); the full rules apply to the merged config (builder's call).
- `run_review.sh` checks for the `uva` provider in the merged config, not the raw YAML,
  since the provider may be declared only in the base (builder's call).

## Left to the builder

- Exact merge code and where it sits in `proposal_reviewer.py`.
- Exact detection regexes, once the base research shows real solicitation numbers.
- The example extending config used in the prompt (an NSF one is a reasonable pick).
- Test layout, following the existing `unittest` and fake-transport style.
- Whether to convert `arpa-h-igor.yaml` or the others to bases (not required).
