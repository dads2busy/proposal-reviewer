# Proposals in several files

The engine reviews one file. When a submission puts scored material in several
files, such as a narrative, a budget justification and a data management plan,
`merge_proposal.py` merges them into one:

```bash
module load miniforge
python merge_proposal.py NARRATIVE.docx Budget_Justification.pdf DMP.docx \
    --out merged.md --config configs/<short-name>.yaml
```

The first file is the narrative and is kept as it is. Each attachment becomes a
numbered section that continues the narrative's numbering, titled from its file
name: after a narrative that ends at section 8, the budget justification above
becomes `# 9. Budget Justification` and the plan `# 10. DMP`. The script prints the
number each file got. Headings inside an attachment become bold lines, so each
attachment stays one section. With `--config`, the attachments go before the
config's `stop_marker`, where they are scored. Without it they go at the end, where
that cut would drop them, so the script warns; merge again with `--config` once the
config exists. `run_review.sh` always passes it.
It reads `.docx`, `.pdf`, `.md`, `.txt`, `.tex` and `.xlsx` (each sheet becomes a
table).

`run_review.sh` does this for you when it is given several files before the config:

```bash
bash run_review.sh NARRATIVE.docx Budget_Justification.pdf DMP.docx \
    configs/<short-name>.yaml
```

It writes `NARRATIVE_merged.md` beside the narrative, or in `--outdir`, and
reviews that file; the reports go beside it.

An attachment is scored only by a criterion that reads its section, for example
`section: "9"`. [Drafting a config](config.md) with `--proposal merged.md` maps the sections,
and the dry run lists any section that no criterion reads. A config that names
section numbers depends on the order of the files, so list them in the same order
every time.

If an attachment's section does not hold all of it, the script prints a warning.
This happens when a line in it matches one of the config's `heading_patterns`;
check that section in the dry run.

The merge copies each attachment whole. A long attachment can exceed
`max_section_chars`, which the dry run flags as `⚠ TRUNCATED`. It does not read
content that a spreadsheet encodes as cell colours, such as Gantt bars. The IGoR
proposal needed both, so it uses its own `build_review_input.py`, kept beside the
proposal; the [real IGoR example](../practice/real-example.md) shows it.
