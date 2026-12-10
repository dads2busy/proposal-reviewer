# Merging a proposal's files for review (short design)

Approved 2026-12-10.

## Intent

The engine reviews one file. IGoR's `build_review_input.py` merged three proposal
files, but it is specific to that proposal (Gantt bars read from cell fills, a
digest of ARPA-H task tables). Other users mostly have a narrative plus short
attachments (budget justification, data management plan). They need a general
merge that anyone can run, and `run_review.sh` should run it when given several
files.

Non-goals: digesting long attachments, reading schedules encoded as cell
colours. The IGoR script stays in the IGoR folder.

## Approaches

1. Plain merge: convert each file, give each attachment a numbered top-level
   heading, place attachments before the config's `stop_marker`. Chosen by the user.
2. Plain merge plus per-proposal plug-ins for structured files. Rejected: the
   expected inputs are short attachments.
3. Teach the engine to read several files. Rejected: every tool (dry run,
   `draft_config.py --proposal`, the review) would need it, and the merged file
   is something a person can open and check.

## Design

`merge_proposal.py NARRATIVE ATTACHMENT... --out MERGED.md [--config CONFIG]`

- Reads `.docx .pdf .md .txt .tex` with the engine's `extract_text`, and `.xlsx`
  with the standard library (each sheet a Markdown table).
- The first file is the narrative, kept as it is.
- Each attachment gets `# N. <title from file name>`, N continuing after the
  narrative's highest top-level section number (1 when it has none).
- Headings inside an attachment (Markdown `#` lines, and plain-text numbered lines
  the parser would take as headings) become bold lines, so they fold into the
  attachment's section.
- With `--config`, attachments go where the engine would cut at `stop_marker`, so
  they are scored; otherwise they are appended.
- After merging, it parses the result as the engine would (with the config's
  `heading_patterns`) and warns when an attachment's section is missing or
  shorter than the attachment, such as when a heading pattern matches a line in it.
- Prints each file's word count and section number.

`run_review.sh FILE... CONFIG [options]`: the last positional argument is the
config. With several files it writes `<first-stem>_merged.md` beside the first
file (or in `--outdir`) and dry-runs and submits that. One file behaves as before.

Docs: README "Proposals in several files", the quick start, the walkthrough and
`CLAUDE.md`. The user maps attachment sections in the config (`draft_config.py
--proposal` on the merged file lists sections no criterion reads).

## Left to the builder

Exact warning wording; title cleanup from file names; xlsx cell types beyond
shared strings, inline strings and numbers.
