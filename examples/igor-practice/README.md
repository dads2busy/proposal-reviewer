# Practice kit: a fictional IGoR proposal

`proposal.md` is a short, invented proposal to ARPA-H's IGoR program (Intelligent
Generator of Research), written to practice the whole workflow without a real draft.
It follows the outline of IGoR's Technical and Management Proposal, so it works with
`configs/arpa-h-igor.yaml` unchanged. The project (LOOM, on acute kidney injury), the
people and the organizations are made up.

It has deliberate weaknesses, listed in the [answer key](#answer-key) below. Run the
exercises first, then compare the report with the key.

The [real IGoR example](https://proposal-reviewer.policy-analytics.net/practice/real-example/) shows the same steps on a real
proposal, with the output of each command.

Before starting, finish [Get started](https://dads2busy.github.io/proposal-reviewer/get-started/) (API key and install). Run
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

On 2026-12-09 we reviewed each version once (UVA only, so four Kimi samples per
version), under the scoring scale the reviewer has used since that day:

| Criterion | Max | Original | Revised |
|---|---|---|---|
| C1: Risk mitigation, contingency, and alternative approaches | 4 | 1, 1, 2, 1 | 4, 4, 4, 4 |
| C2: PI, organization, and management roles | 10 | 2, 2, 2, 3 | 6, 6, 7, 5 |
| C3: Commercialization and transition path | 6 | 1, 2, 2, 2 | 3, 3, 3, 3 |
| Total | 104 | 34, 39, 38, 38 | 44, 47, 47, 46 |

The 13 criteria that read unchanged sections moved by 0.15 points on average
between the versions, and by 0.75 at most. Within one version, the four samples of
a criterion were up to 2 points apart (TA1 and health impact in the original; team
expertise, management roles and health impact in the revision). A change smaller
than that spread is noise, so review the unchanged version a second time before
you trust a change of about 2 points.

The revised reports no longer say that the project manager, the software
architect or the alternative approaches are missing. They ask instead for the
architect's experience with external partners and authority over implementation
decisions, and for the project manager's level of effort. The commercialization
gaps now ask for the kind of Phase III partner the solicitation names (an NIH
center, a cloud lab provider or an academic consortium) rather than for any named
partner. The reports still flag the weaknesses left in: the second disease area,
impact without figures, the Domain-Driven Design workshop and connect-a-thon, and
how TA responsibilities are divided.

Each criterion reads only its own section, so write a fix in the section the
criterion reads; the dry-run table shows which one that is. The revision names its
Apache 2.0 license in section 6, which the commercialization criterion reads, and
that criterion's gaps about the license went away.

## Answer key

These are the weaknesses written into `proposal.md`, and what a UVA-only review with
`configs/arpa-h-igor.yaml` reported on 2026-12-09 (the job took 67 minutes; Kimi
scored the proposal 34, 39, 38 and 38 out of 104 in its four samples). Your scores
will differ from run to run; expect the same main gaps to come up.

| Planted weakness | Where | Caught by |
|---|---|---|
| No second disease area for Phase III | throughout | keyword scan (`second disease area`), and the TA1 and TDD gaps |
| No project manager or software architect named | 7.2 | keyword scan, and top recommendation 1 |
| Open-source license not named | 6 | keyword scan (`commercial-friendly license`), and the commercialization gaps: "Open-source licensing terms not specified" |
| Commercialization without partners, numbers or a business model | 6 | scored 1, 2, 2 and 2 of 6, with "Partnerships only described as 'early conversations' with 'potential partners'" |
| Impact claimed without figures ("transform the field") | 2 | health-impact gaps: "No quantitative account of the proposed difference/impact" |
| No Domain-Driven Design workshop or connect-a-thon | throughout | keyword scan |
| Only two risks, with mitigations but no alternative approaches | 5 | scored 1, 1, 2 and 1 of 4, with "No alternative approaches named for either identified risk" |
| Management section of three sentences | 7.2 | scored 2, 2, 2 and 3 of 10 |

Two results teach more than the table:

1. **Each criterion sees only its own section.** The health-impact criterion reads
   section 2, and one sample wrote that the proposal gives no quantitative account
   of its impact, "without ... citing specific targets like the 10x improvement".
   The 10x target is in the proposal, in section 1. When a gap says something is
   missing, check whether it is missing from the proposal or only from the section
   that criterion reads; the dry-run table shows which section that is.
2. **Scores measure the proposal against the config's `look_for` text, which can be
   demanding.** TA1 and TA2 were written to be the strongest parts, yet TA2 scored
   2/8 in all four samples, because the config asks for what Appendix A asks for: at
   least two pluggable model backends, competing deliberation streams, expert-panel
   targets. Read the scores as a list of what the solicitation wants and the
   proposal does not yet say, not as a predicted score. A short practice proposal
   scores low overall, and the report's strengths section comes back empty.

No criterion was marked ★, which needs the two runs' means to differ by 2 points
or more. Within a run, TA1 (2 and 4) and health impact (2 and 4) had the widest
samples; those are the scores to trust least.
