# Multi-section criteria and code-written heading patterns

Status: approved choices recorded 2026-12-07; awaiting review of the document.

## Why

The goal is a drafted config that maps every criterion to the text a reviewer
would read, with as little hand repair as possible, for any sponsor.

The work of 2026-12-07 on the IGoR proposal reached that goal step by step, but
each step fixed one failure seen in one run, and the next run failed elsewhere.
The fixes were the truncation gate, criterion splits and then base-criterion
splits, a four-step revise prompt, tolerant heading patterns and then a rule
against a trailing `$`, wider heading lines, the stop-marker heading rule, empty
parent sections, contents-link skipping (twice) and automatic cap fitting.

Nearly every failure came from asking the model to do mechanical work:

- writing regular expressions for headings (a pattern that missed a bold
  heading, one that ended in `$` before markup, one that matched a
  table-of-contents entry);
- splitting a criterion into parts, which means dividing points, copying the
  quote, group and basis onto each part, and keeping the sum;
- choosing numbers such as the section cap.

The deterministic parts have worked from the first try: sponsor detection, the
trace check, the dry run, the submission gates and cap fitting.

The split exists because a criterion can read only one section. That limit is
not specific to ARPA-H. Whole-document criteria (`section: "*"`) appear in the
NSF base (6), the DOE Office of Science base (5), the NIH base (3), the ARPA-H
base (3) and `doe-genesis-16a.yaml` (4). Since the truncation gate, `run_review.sh`
refuses each of these on a proposal longer than the cap, and an NSF Project
Description (15 pages, about 45,000 characters) is longer than the default cap.

## Goals

1. A criterion can read several sections. The model's job becomes listing them.
2. The model names headings; code writes the patterns that find them.
3. The split machinery is removed, along with the prompt text that exists only
   for it.
4. Existing configs load and score as they do today.
5. The design is tested on more than one proposal before it is called done.

## Non-goals

- Changing how a single-section criterion is scored or reported.
- Changing the trace check, the bases' criteria and weights, or sponsor
  detection.
- Scoring attachments the narrative does not contain (biosketches, cost volumes).

## Anti-goals

- A design that is right for IGoR and wrong elsewhere. Acceptance includes
  proposals other than SPIRALE.
- Draft text in the dry run. Dry-run output and logs are what we read in a
  Claude session; draft text is not. Section ids printed there must stay
  numbers or ids from the config, never heading text taken from the draft.
- More prompt rules. The revise prompt should end shorter than it is now.

## Constraints

- Drafts never reach a commercial provider. Heading lines go only to the
  drafting model (UVA or local Ollama), as now.
- The engine stays standard library plus PyYAML.
- `run_review.sh` keeps its gates; their grep patterns keep matching the dry-run
  rows.

## Approaches considered

**A. Keep splitting (status quo).** A criterion that spans sections is replaced by
parts, one per section, each with its own points. It works, as the last IGoR run
showed, but every part repeats the parent's quote, group and basis, the parts must
sum, a base criterion needs a `criteria_drop` entry to be split, and each of these
is a rule the model can break. Rejected: it is the source of most of the
complexity.

**B. Criteria read several sections; per-section scores combine (chosen).** One
criterion, one quote, one `max`. The mapping lists sections. The engine asks the
model once per section and combines the scores. Nothing is copied, and the points
cannot fail to sum.

**C. Concatenate the listed sections into one call.** Simplest to score, but the
sections a broad criterion spans (four technical areas in IGoR, about 115,000
characters) exceed any workable context window, so it would need B as a fallback.
Rejected as the main mechanism. It stays possible later as an optimization when
the listed sections fit the cap together.

For heading names:

**D. Engine gives unnumbered headings ids made from their titles.** Rejected: the
ids would carry draft heading text into the dry run and into committed configs.

**E. The model picks heading lines; code writes the patterns (chosen).** The
model returns the heading line as it appears in the attached list and the id it
should get. Code builds an escaped, markup-tolerant pattern and checks that its
first match in the draft is that line.

## Design

### 1. `sections` on a criterion

A criterion may give `sections` instead of `section`:

```yaml
- id: arpah.merit
  name: "Criterion 1: Overall Scientific and Technical Merit"
  max: 50
  group: "Criterion 1: Overall Scientific and Technical Merit"
  sections: ["4.0", "4.1", "4.2", "4.3", "4.4", "4.5", "5", "10", "11"]
```

or, with relative weights:

```yaml
  sections: {"4.1": 2, "4.2": 2, "4.3": 2, "4.4": 2, "5": 1}
```

Rules:

- `section` and `sections` are exclusive. `section: "*"` stays valid.
- A list means equal weights. In the mapping form the values are relative
  weights, positive numbers; they need not sum to anything.
- `"*"` may not appear in `sections`.
- `group` is required when `sections` has more than one entry, as it is for
  `"*"`. `resolve_group` uses the first entry only when there is one.
- `sections` is a mapping key: `--revise` may change it, and a
  `criteria_override` may set it on a base criterion. It joins `section` and
  `group` in `trace_check.MAPPING_KEYS`.
- Exclusivity is checked on the merged criterion. When a `criteria_override`
  sets `sections`, the merge removes the base's `section`, and when it sets
  `section`, the merge removes `sections`. So a solicitation config remaps a
  base's `"*"` criterion by writing only `sections`. (Builder check: `c.update()`
  alone would leave both keys. Settled by us.)

### 2. Scoring

For each listed section the engine makes one call, as it does for a
single-section criterion, with one change to the prompt. The model is told that
the criterion is assessed across several sections, which this one is, and the
titles of the others. It should judge how well this section addresses the parts
of the criterion it carries, and not mark it down for parts that belong in the
others. Each call is scored out of the criterion's full `max`, so a model uses the
same scale whether a criterion has one section or nine.

The criterion's score is the weighted mean of the per-section scores, rounded to
the nearest whole point. A section that is not found scores 0, as a missing
section does now, and keeps its weight, so a criterion mapped to a missing
section loses points in proportion.

The criterion's strengths and gaps are the union of the per-section lists, each
item prefixed with its section id. The justification lists each section's score
and justification.

A truncated section is scored on its first `max_section_chars`, as now.

A per-section reply that cannot be parsed is left out of the mean (its weight
drops out) and flagged in both reports as "N of M sections unparsed". If every
section of a criterion is unparsed, the criterion scores 0 with the
`UNPARSED MODEL OUTPUT` justification it gets today. A malformed reply should not
look like a weak section. (Builder check. Settled by us.)

**Call count.** One call per listed section would raise the IGoR run from 16
calls per model to about 35. One Kimi pass over 16 calls has taken from 10 to 46
minutes, so at the slow rate a UVA-only run would pass the 3-hour default limit
in `run_review.sh`. To keep the count near today's, the engine packs a
criterion's listed sections into batches, in the order listed: consecutive
sections go into one call while their combined text fits `max_section_chars`. A
batch is scored as one unit, and its weight is the sum of its sections' weights.
A section larger than the cap is a batch of its own. On SPIRALE at a 64,000 cap,
the merit criterion's nine sections become about five calls. The dry run prints
the number of calls per criterion. (Builder check. Settled by us: this brings
part of approach C forward.)

Decided by the user (2026-12-07): weighted mean. The alternative, dividing `max`
into per-section shares and summing them, is the split in another form. The
weighted mean keeps one scale per criterion and makes the weights relative, so
adding a section never breaks a sum.

### 3. Reports

- **Combined report.** One row per criterion, as now, with the combined score.
  The ★ disagreement mark compares the two models' combined scores.
- **Per-model report.** The criterion heading carries the combined score; under
  it, one line per section with its score, then the section-prefixed strengths
  and gaps.
- **Recommendation digest.** Its `section` field becomes the list of ids,
  joined with commas.
- **Section subtotals.** Unchanged, since they are by group.

### 4. Dry run

One row per criterion-section pair, so the gates keep working unchanged:

```
 section  found   words    chars  criterion
     4.1    yes    4522    38033  Criterion 1: Overall ... (/50, 1 of 9)
     4.2    yes    3182    23904  Criterion 1: Overall ... (/50, 2 of 9)
```

A missing section prints `NO`, and an oversized one `⚠ TRUNCATED`, on its own
row. `run_review.sh` refuses either, as now. "Sections no criterion reads"
counts every listed section as read.

The dry run prints section ids only, never titles taken from the draft.

### 5. Heading patterns written by code

`--revise` asks the model, for each unnumbered heading it wants as a section, for
the heading line as shown in the attached heading list and the id to give it:

```yaml
section_headings:
  - {line: "**TA3. Interoperable experimental procedures**", id: "4.3"}
```

`draft_config.py` turns each entry into a `heading_patterns` entry and removes
`section_headings`:

- strip markup from the line (`#`, `**`, `[`, `]{.underline}`, surrounding
  space) to get the label;
- take the label's first words, up to 60 characters, and escape them;
- build `^[#*\s\[]*` + escaped label words, with `\s+` between words and no
  trailing `$`;
- check against the draft (after the stop marker) that the pattern's first match
  that is not a contents line is the chosen line. If it matches nothing, or first
  matches an earlier line, lengthen the label (all its words) and check again;
  if it still fails, report the entry to the model as a problem, naming the id
  only.

The config the user reads still holds plain `heading_patterns`, so the engine
and hand-written configs are unaffected. A model may still write
`heading_patterns` directly; the existing checks apply.

### 6. A shorter revise pass

The revise prompt's four steps become:

1. Name the unnumbered headings that a criterion needs as sections
   (`section_headings`).
2. List, for each criterion, the sections it reads (`sections`), using
   "Sections no criterion reads" to cover the proposal and leaving out
   references and front matter.

The cap is fitted by code, as now. The split instructions, the `criteria_drop`
form for base splits and the `parent` rules for parts are removed.

After writing the revised config, `draft_config.py` dry-runs it. If any row is
`NO` or `⚠ TRUNCATED`, it asks the model once more, naming those rows (criterion
and section id), before printing the result. This repeats the existing retry for
invalid replies; it does not add a loop.

### 7. Bases

Bases keep their criteria, weights and quotes. Where a sponsor's outline is
fixed, a base may map its criteria with `sections` itself. NIH's Research
Strategy has Significance, Innovation and Approach headings in every
application, and the NIH base already has heading patterns for them. Where the
outline varies (ARPA-H, and NSF's free-form Project Description), base criteria
stay `"*"`, and the solicitation config maps them with a `criteria_override`
setting `sections`.

NIH's Factor 3 criteria (`nih.investigators`, `nih.environment`) rest mostly on
biosketches and the facilities document, which the engine does not read. Decided
by the user (2026-12-07): map them with `sections` to the parts of the Research
Strategy that discuss the team and resources, and flag their scores, in the
combined report, as resting on attachments the engine cannot see. The flag reuses
the existing `required_elements` ranking where it applies; otherwise a criterion
may carry `attachment_based: true`, which the combined report prints beside its
score.

### 8. What is removed

- `_split_parts`, `_split_basis`, `_base_splits` and their handling in
  `non_mapping_changes`.
- The split paragraphs of the revise prompt and the base-split sentences in the
  README and `writing-configs.md`.
- `parent` and `points_basis: split` stay. They describe a sponsor that publishes
  one figure for several criteria (CDMRP), which is a different case.

None of the configs in `configs/` uses a revise split, so nothing committed needs
converting.

## Testing

Unit tests, all without model calls:

- loading: `sections` as a list and as a mapping; `section` with `sections`
  rejected; `"*"` in `sections` rejected; `group` required;
- scoring: weighted mean and rounding with a fake chat function; a missing
  section scoring 0 with its weight kept; strengths and gaps prefixed;
- the per-section prompt names the other sections;
- dry run: one row per pair; gate patterns in `run_review.sh` still match;
  unread sections account for lists;
- pattern building: markup stripped, a contents line skipped, an earlier
  duplicate lengthened, an unmatchable line reported by id;
- revise: `sections` and `section_headings` accepted as mapping changes; the
  one extra retry on `NO` rows;
- existing configs: every config in `configs/` loads and dry-runs as before
  against a fixture proposal.

End-to-end acceptance on Rivanna, each a draft plus one `--revise`, with no hand
edits, judged from dry-run output only:

1. SPIRALE against IGoR (A, C, C.1), with the ARPA-H base: every criterion found,
   nothing truncated, sections 4.0 to 4.5, 10 and 11 read, and the run's call
   count per model printed by the dry run at no more than 25.
2. The practice kit's fictional IGoR proposal
   (`examples/igor-practice/proposal.md`): the same, and a UVA review whose
   scores are compared with the practice kit's answer key and with a review
   using `configs/arpa-h-igor.yaml`. Pass: the drafted config's total is within
   10 percent of the hand config's, as a share of each total, and every weakness
   the answer key names appears among the drafted run's priority gaps. (Builder
   check: the document named no tolerance. Settled by us.)
3. A fictional NSF proposal and a fictional NIH R01 proposal, written for this
   test from public solicitations (an NSF program solicitation and an NIH parent
   announcement), committed under `examples/` like the practice kit. Each is
   long enough that a whole-document criterion would truncate. Pass: every
   criterion found and nothing truncated, with the base's criteria mapped by
   `sections`.

## Left to the builder

- How the per-section justification is laid out in the per-model report.
- Whether the prompt lists the other sections by id or by title (titles go only
  to the model, which is allowed; the dry run must not print them).
- The exact wording of the per-section prompt sentence, within the meaning in
  section 2.

## Decisions

Made by the user on 2026-12-07:

1. Per-section scores combine by weighted mean (section 2).
2. Testing includes fictional NSF and NIH R01 proposals (Testing, item 3).
3. NIH Factor 3 criteria map to narrative sections, with their scores flagged as
   attachment-based (section 7).

Settled by us after the builder check, each marked where it appears: where
`section`/`sections` exclusivity is checked, how unparsed per-section replies
count, batching sections to bound the call count, and the practice-kit pass
condition.
