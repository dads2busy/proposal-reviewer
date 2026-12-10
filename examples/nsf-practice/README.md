# Practice proposal: a fictional NSF STEM K-12 project

`proposal.md` is an invented Project Description for the NSF STEM K-12 program
(solicitation NSF 25-545). The project (Creek Signals, a middle school unit on
watershed data with an AI data partner), the university, the school district, the
nature center, the people, the data, the award numbers and most of the references
are made up. A few references are to published work in the learning sciences.

It follows the PAPPG layout that the NSF base config expects: free-form sections
with `#` headings, a section headed `Broader Impacts` on its own line, a section
headed `Results from Prior NSF Support`, and a final `# References Cited` that the
config's `stop_marker` cuts off. The Project Description is about 41,000 characters,
roughly 15 pages. It works with `configs/agencies/nsf.yaml` unchanged, and the
repo's tests use it to check that base.

## Dry run

From the repo:

    python proposal_reviewer.py examples/nsf-practice/proposal.md \
        --config configs/agencies/nsf.yaml --dry-run

All ten criteria should show `found: yes` and none `⚠ TRUNCATED`. The five
Intellectual Merit criteria read the whole Project Description (`*`); the five
Broader Impacts criteria read the `nsf.bi` section. `nsf.prior` is listed among the
sections no criterion reads, which is expected: the base maps it only so that it
ends the Broader Impacts section.

To review it, follow exercise 1 of the [IGoR practice kit](https://dads2busy.github.io/proposal-reviewer/practice/igor/)
with this proposal and config:

    bash run_review.sh examples/nsf-practice/proposal.md configs/agencies/nsf.yaml \
        --outdir ~/reviews/practice-nsf

## Known weaknesses

These were written into the proposal. On 2026-12-09 we reviewed it three times,
UVA only (Kimi, four samples per review, under the scoring scale used since that
day): twice with `configs/agencies/nsf.yaml`
and once with a config drafted from NSF 25-545, which added no criteria to the
base. The last column says how many of the three reports flag each weakness.

| Weakness | Where | Flagged |
|---|---|---|
| No comparison group, so the design describes change within the unit but cannot estimate its effect (the proposal says so) | Analysis | 3 of 3 |
| The adapted assessment has no reliability evidence yet | Data sources | 3 of 3 |
| The server for the AI partner is provided free for two years; Year 3 is not covered | Project Team and Resources | 3 of 3 |
| Advisory board members are described by role, not named | Evaluation | 0 of 3 |
| The practice guide has no measure of its own use | Broader Impacts | 3 of 3 |
| Two of three PIs have no prior NSF support to report | Results from Prior NSF Support | 3 of 3 |

Totals were 73 to 78 of 100 across the twelve samples. Within a review, a
criterion's four samples were at most 2 points apart, except two criteria in the
review with the drafted config, which were 3 apart.
