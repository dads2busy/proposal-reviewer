# Practice kit: a fictional IGoR proposal

`proposal.md` is a short, invented proposal to ARPA-H's IGoR program (Intelligent
Generator of Research), written to practice the whole workflow without a real draft.
It follows the outline of IGoR's Technical and Management Proposal, so it works with
`configs/arpa-h-igor.yaml` unchanged. The project (LOOM, on acute kidney injury), the
people and the organizations are made up.

It has deliberate weaknesses, listed in the [answer key](#answer-key) below. Run the
exercises first, then compare the report with the key.

The [IGoR walkthrough](../../docs/walkthrough-igor.md) shows the same steps on a real
proposal, with the output of each command.

Before starting, finish steps 1 and 2 of the README's
[quick start](../../README.md#quick-start-uva-hpc) (API key and install). Run
everything below from the repo on a Rivanna login node:

    cd ~/git/proposal-reviewer

## Exercise 1: review with the existing config

    bash run_review.sh examples/igor-practice/proposal.md configs/arpa-h-igor.yaml \
        --outdir ~/reviews/practice

Read the dry-run table it prints before it submits: all 16 criteria should show
`found: yes`. Then follow the log with the `tail -f` command it gives you. When the
job finishes, open `~/reviews/practice/compliance_report_combined_<timestamp>.pdf`.

## Exercise 2: draft your own config from the solicitation

This is the step you will do for a real funding opportunity.

1. Download the solicitation. IGoR is ARPA-H-SOL-26-155 on
   [SAM.gov](https://sam.gov); ARPA-H's [IGoR page](https://www.arpa-h.gov/explore-funding/programs/igor)
   links to it. You need two attachments: **Appendix A** (Program and Technical
   Description) and **Appendix C** (Proposal Format and Instructions, which holds
   the evaluation criteria). Copy both to Rivanna, for example into
   `~/igor-solicitation/`.
2. Draft a config from both, checked against the practice proposal:

       module load miniforge
       python draft_config.py ~/igor-solicitation/APPENDIX*A*.pdf ~/igor-solicitation/APPENDIX*C*.pdf \
           --out configs/my-igor.yaml --proposal examples/igor-practice/proposal.md

3. Check `configs/my-igor.notes.md` against Appendix C's evaluation criteria. ARPA-H
   lists four criteria in order of importance but publishes no point values; did the
   model say how it chose the weights, and did it leave out criterion 4 (cost), which
   is judged from a separate volume?
4. Compare your config with `configs/arpa-h-igor.yaml`, which was written and checked
   by hand. Expect different wording and point splits; look for criteria one has and
   the other lacks.
5. Review the practice proposal with your config:

       bash run_review.sh examples/igor-practice/proposal.md configs/my-igor.yaml \
           --outdir ~/reviews/practice-mine

Do not commit `configs/my-igor.yaml`; it is practice.

## Exercise 3 (optional): a .docx proposal

Real proposals usually arrive as Word files. Convert the practice proposal and run
it again, to see that the result is the same:

    pandoc examples/igor-practice/proposal.md -o ~/practice-proposal.docx
    bash run_review.sh ~/practice-proposal.docx configs/arpa-h-igor.yaml --outdir ~/reviews/practice-docx

## Exercise 4 (optional): a second, independent model

After a one-time `bash setup_rivanna.sh --pull-models` (about 43 GB), add `--hybrid`
to exercise 1. The report then compares Kimi with `qwen2.5:32b`, a model from a
different family, instead of two samples of Kimi.

## Exercise 5: review a revision

A proposal is reviewed again after every revision, so the report has to show a fix
as a fix. `proposal-revised.md` is the same proposal with three of the weaknesses in
the answer key fixed, and nothing else changed:

- Section 5 adds two technical risks and a managerial one, and gives every risk a
  named alternative approach with the point at which it is used.
- Section 6 names the license (Apache 2.0), a business model, two partners with
  letters of intent, and estimates of the market and of paying subscribers.
- Section 7.2 names a project manager and a software architect, with their duties.

Review it with the same config, and compare the two reports criterion by criterion:

    bash run_review.sh examples/igor-practice/proposal-revised.md \
        configs/arpa-h-igor.yaml --outdir ~/reviews/practice-revised

On 2026-12-08 we reviewed each version twice (UVA only, so four Kimi samples per
version):

| Criterion | Max | Original | Revised |
|---|---|---|---|
| C1: Risk mitigation, contingency, and alternative approaches | 4 | 1, 1, 1, 1 | 3, 4, 4, 3 |
| C2: PI, organization, and management roles | 10 | 2, 2, 2, 2 | 7, 6, 6, 6 |
| C3: Commercialization and transition path | 6 | 1, 1, 1, 1 | 2, 3, 3, 3 |
| Total | 100 | 29, 32, 30, 29 | 38, 37, 40, 37 |

The 13 criteria that read unchanged sections moved by 0.19 points on average
between the versions, and by 0.75 at most. A change of 2 points or more on one
criterion is therefore a real change; under 1 point is noise. The samples of one
criterion, C2: Team expertise, spread over 3 points within a version, and the report
marks it ★ as unstable. The revised reports no longer flag the project manager, the
software architect, the partners or the alternative approaches, and still flag
the weaknesses left in: the related disease area, impact without figures, the
Domain-Driven Design workshop and connect-a-thon, and how TA responsibilities are
divided.

Each criterion reads only its own section. The TA3 criterion still reported no
open-source licensing, which is true of section 4.3: the license is named in
section 6. Write a fix in the section the criterion reads; the dry-run table shows
which one that is.

## Answer key

These are the weaknesses written into `proposal.md`, and what a UVA-only review with
`configs/arpa-h-igor.yaml` reported on 2026-11-30 (job finished in 15 minutes; Kimi
scored the proposal 32 and 29 out of 104 in its two samples). Your scores will differ
from run to run; expect the same main gaps to come up.

| Planted weakness | Where | Caught by |
|---|---|---|
| No second disease area for Phase III | throughout | keyword scan (`second disease area`), and the TA1 and health-impact gaps |
| No project manager or software architect named | 7.2 | keyword scan, and top recommendation 2 |
| Open-source license not named | 6 | keyword scan (`commercial-friendly license`), and the commercialization gaps |
| Commercialization without partners, numbers or a business model | 6 | scored 1/6 in both samples, with "only 'early conversations' with unspecified entities" |
| Impact claimed without figures ("transform the field") | 2 | health-impact gaps: "asserted rather than quantified" |
| No Domain-Driven Design workshop or connect-a-thon | throughout | keyword scan |
| Only two risks, with mitigations but no alternative approaches | 5 | scored 1/4, with "No alternative approaches are named for either risk" |
| Management section of three sentences | 7.2 | scored 2/10 and 1/10 |

Two results teach more than the table:

1. **Each criterion sees only its own section.** The health-impact criterion reads
   section 2, and one sample wrote that the proposal "fails to cite ... ≥10x
   experimental cycle-time improvement ... ≥85-90% inter-laboratory concordance".
   Both targets are in the proposal, in section 1. When a gap says something is
   missing, check whether it is missing from the proposal or only from the section
   that criterion reads; the dry-run table shows which section that is.
2. **Scores measure the proposal against the config's `look_for` text, which can be
   demanding.** TA1 and TA2 were written to be the strongest parts, yet TA2 scored
   2/8 in both samples, because the config asks for what Appendix A asks for: at
   least two pluggable model backends, competing deliberation streams, expert-panel
   targets. Read the scores as a list of what the solicitation wants and the
   proposal does not yet say, not as a predicted score. A short practice proposal
   scores low overall, and the report's strengths section comes back empty.

Two criteria were marked ★ because the two samples differed by 2 or more points:
TA1 (4 and 2) and team expertise (4 and 6). Those are the scores to trust least.
