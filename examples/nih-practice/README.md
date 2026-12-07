# Practice proposal: a fictional NIH R01

`proposal.md` is an invented Specific Aims page and Research Strategy for an NIH
research project grant under the parent R01 announcement, Clinical Trial Not
Allowed (PA-25-301). The project (the effect of rural pharmacy closures on
medication adherence in older adults with hypertension), the university, the
data network, the people, the preliminary results and most of the references are
made up. One reference, on difference-in-differences methods, is to published work.

It follows the outline that the NIH base config expects: a `# Specific Aims`
section, then `# Significance`, `# Innovation` and `# Approach` headings, each on a
line of its own, with a short paragraph on the team and the environment inside
Approach, and a final `# References` that the config's `stop_marker` cuts off. The
Research Strategy is about 33,000 characters, roughly 12 pages. It works with
`configs/agencies/nih-research.yaml` unchanged, and the repo's tests use it to check
that base.

## Dry run

From the repo:

    python proposal_reviewer.py examples/nih-practice/proposal.md \
        --config configs/agencies/nih-research.yaml --dry-run

All eight criteria should show `found: yes` and none `⚠ TRUNCATED`. The two Factor
3 criteria (investigators and environment) read the Approach section, since the
biosketches and facilities document are not part of the review input. `nih.aims` is
listed among the sections no criterion reads, which is expected: the base maps it so
that it does not fold into Significance, but scores nothing from it.

To review it, follow exercise 1 of the [IGoR practice kit](../igor-practice/README.md)
with this proposal and config:

    bash run_review.sh examples/nih-practice/proposal.md configs/agencies/nih-research.yaml \
        --outdir ~/reviews/practice-nih

## Known weaknesses

These were written into the proposal. We have not yet run a full review of it, so
the table does not say which of them a review catches.

| Weakness | Where |
|---|---|
| Innovation is modest, and the section says so | Innovation |
| No power estimate for the blood pressure analysis in the linked subset | Aim 2 |
| The linked health records come from one region | Aim 2 |
| Team and environment get one short paragraph, with no mention of the Tri-River network's agreement to take part | Team and environment |
| Sex is reported but no biological variable is considered beyond it | Aim 1 |
