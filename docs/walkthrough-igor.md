# Walkthrough: reviewing the ARPA-H IGoR proposal

This follows the [Get started](https://dads2busy.github.io/proposal-reviewer/get-started/) and [Guide](https://dads2busy.github.io/proposal-reviewer/guide/config/) steps with a real
proposal: SPIRALE, a response to ARPA-H's IGoR (Intelligent Generator of Research)
Innovative Solutions Opening. Every output below is copied from runs on Rivanna on
2026-11-30, trimmed where marked. Paths use the folder where the IGoR files live in
this example, `~/git/ARPA-H IGoR`; yours will differ.

The IGoR package has two things that make it a useful example: the solicitation is
split across two appendices, and the proposal is split across three files.

The SPIRALE proposal is unpublished, so its files are not in this repo and this
walkthrough is for reading alongside your own run. To run every step yourself, use
the [practice kit](https://dads2busy.github.io/proposal-reviewer/practice/igor/): a fictional IGoR proposal
with exercises and an answer key.

## 1. Get a UVA API key

Sign in at [open-webui.rc.virginia.edu](https://open-webui.rc.virginia.edu), click
your profile icon (top right), then **Settings**, **Account**, and **Show** next to
**API Keys**. Copy the key.

## 2. Install (once)

On a Rivanna login node:

    git clone https://github.com/dads2busy/proposal-reviewer.git ~/git/proposal-reviewer
    cd ~/git/proposal-reviewer
    bash setup_rivanna.sh

On a fresh account, the output looks like this. The key prompt hides what you paste.

    ==> Python
        Python 3.14.9 from the miniforge module
        Installed PyYAML
    ==> pandoc
        Installed pandoc 3.1.11 into ~/.local/bin
    ==> PATH
        Added ~/.local/bin to PATH in ~/.bashrc (takes effect in new shells)
    ==> UVA API key (.env)
        Created .env from .env.example
        Get a key: sign in at https://open-webui.rc.virginia.edu, click your
        profile icon (top right), then Settings -> Account, then Show next to
        API Keys. Paste it here (input is hidden),
        or press Enter to skip:
        Saved the key to .env
    ==> Checking that this node can reach the UVA API
    OK    uva:Kimi K2.5 (sample 1): uva -> Kimi K2.5: ok
    OK    uva:Kimi K2.5 (sample 2): uva -> Kimi K2.5: ok
        UVA API reachable from udc-ba38-32c0

## 3. Put the proposal and solicitation on Rivanna

The IGoR folder holds these files:

    APPENDIX+A_Program+and+Technical+Description_IGoR_Amendment+02.pdf   solicitation: program and metrics
    APPENDIX+C_Proposal+Format+and+Instructions_IGoR.pdf                  solicitation: outline and evaluation criteria
    Technical Proposal DRAFT - SPIRALE.docx                               proposal: narrative
    SPIRALE schedule draft .xlsx                                          proposal: schedule
    Task Description Document DRAFT (1).docx                              proposal: task descriptions
    build_review_input.py                                                 merges the three proposal files

The reviewer reads one file, so the three proposal files are merged first. The IGoR
folder has its own script for this; it writes `SPIRALE_review_input.md`, with the
schedule as section 10 and a digest of the task descriptions as section 11:

    module load miniforge
    pip install --user python-docx openpyxl     # once; the merge script needs them
    cd ~/git/"ARPA-H IGoR"
    python build_review_input.py

Run it again whenever any of the three files changes. A proposal that is a single
`.docx` or `.pdf` skips this step. Most proposals in several files need no script of
their own: `merge_proposal.py` in this repo merges a narrative and its attachments,
and `run_review.sh` runs it when given several files (see [Proposals in several
files](https://dads2busy.github.io/proposal-reviewer/guide/several-files/)). IGoR has its own script because it reads the Gantt bars from
cell colours and shortens the task description document.

## 4. Create the config

`configs/arpa-h-igor.yaml` already exists for IGoR, so in practice you would skip
this step. To show what drafting one looks like, here is the run that drafted a
config from the two appendices, checked against the merged proposal (file name
shortened):

    cd ~/git/proposal-reviewer
    python draft_config.py \
        ~/git/"ARPA-H IGoR"/APPENDIX+A_Program+and+Technical+Description_IGoR_Amendment+02.pdf \
        ~/git/"ARPA-H IGoR"/APPENDIX+C_Proposal+Format+and+Instructions_IGoR.pdf \
        --out configs/igor-drafted.yaml \
        --proposal ~/git/"ARPA-H IGoR"/SPIRALE_review_input.md

Both appendices go in, because Appendix A describes the program and Appendix C holds
the evaluation criteria. A few minutes later:

    Drafting igor-drafted.yaml from APPENDIX+A_...pdf, APPENDIX+C_...pdf (93,788 characters) with uva:Kimi K2.5. ...
    Wrote configs/igor-drafted.yaml and igor-drafted.notes.md

    Dry run against SPIRALE_review_input.md:

    Criteria: 16  |  Total points: 104
     section  found   words    chars  criterion
           1    yes    1799    18774  C1: Novelty, credibility, and innovative claims (/4)
         4.0    yes    1137     9991  C1: System architecture and TA interfaces (/5)
         4.1    yes    4522    38033  C1: TA1 — Digital twins of disease (/8)
         ...
         7.1    yes     842     6502  C2: Team expertise across all four TAs (/14)
           6    yes    1502    12578  C3: Commercialization and transition path (/6)

    Keyword coverage: 98%  |  missing: ['commercial-friendly license']

Every criterion shows `found: yes` with a plausible word count, so the section
mapping needs no `--revise`. Had a row shown `NO`, the next command would have been:

    python draft_config.py --revise configs/igor-drafted.yaml \
        --proposal ~/git/"ARPA-H IGoR"/SPIRALE_review_input.md

Before using a drafted config, open `configs/igor-drafted.notes.md` and check each
criterion and point value against the solicitation. For IGoR, the model's notes in
these runs explained two choices you would want to confirm: ARPA-H publishes no point values, so the 54/30/20
weights for criteria C1 to C3 are the config's own, following ARPA-H's order of
importance; and criterion 4 (cost) is left out, because it is judged from the
separate cost volume.

An earlier run with only Appendix C showed why this check matters: the model's C1
criteria summed to 62 points against a C1 subtotal of 54. The script flagged it
(`check: section_totals gives 'C1 ...' 54 points, but its criteria sum to 62`), and
it now asks the model to fix such mismatches before writing the file.

## 5. Submit the review

    cd ~/git/proposal-reviewer
    bash run_review.sh ~/git/"ARPA-H IGoR"/SPIRALE_review_input.md configs/arpa-h-igor.yaml \
        --outdir ~/reviews/igor-walkthrough

`--outdir` keeps the reports apart from the proposal; without it they are written
beside `SPIRALE_review_input.md`. The script checks the mapping and the UVA API, then
submits:

    ==> Dry run: does every criterion find its section?
    Config: ARPA-H IGoR — Technical & Management Proposal
    Criteria: 16  |  Total points: 104
    Parsed numbered sections: ['1', '1.1.5', '10', '11', '2', '3', '4.0', '4.1', '4.2', '4.3', '4.4', '4.5', '5', '6', '7', '7.1', '7.2', '8']
    Section text cap: 64000 chars  |  num_ctx: 32768

     section  found   words    chars  criterion
           1    yes    1799    18774  C1: Novelty and credibility of the overall concept (/4)
         4.0    yes    1137     9991  C1: System architecture and TA interfaces (/5)
         4.1    yes    4522    38033  C1: TA1 — Digital twins of disease (/8)
         4.2    yes    3182    23904  C1: TA2 — New Science Engine (/8)
         4.3    yes    3765    30638  C1: TA3 — Interoperable experimental procedures (/8)
         4.4    yes    2844    22249  C1: TA4 — Experiment marketplace (/7)
         4.5    yes     887     6844  C1: Integration, IV&V collaboration, and cross-team participation (/4)
          10    yes    2337    12036  C1: Schedule, phasing, and TDD cross-walk (/2)
          11    yes    8254    60976  C1: TDD task completeness, deliverables, and milestone quality (/4)
           5    yes    2103    17520  C1: Risk mitigation, contingency, and alternative approaches (/4)
         7.1    yes     842     6502  C2: Team expertise across all four TAs (/14)
         7.2    yes     423     3898  C2: PI, organization, and management roles (/10)
           2    yes    1091     7553  C2: Relationship to prior and concurrent work (/6)
           2    yes    1091     7553  C3: Health impact and transformative potential (/8)
           1    yes    1799    18774  C3: End-user needs, accessibility, and misuse (/6)
           6    yes    1502    12578  C3: Commercialization and transition path (/6)

    Keyword coverage: 98%  |  missing: ['commercial-friendly license']

    ==> Checking the UVA API
    OK    uva:Kimi K2.5 (sample 1): uva -> Kimi K2.5: ok
    OK    uva:Kimi K2.5 (sample 2): uva -> Kimi K2.5: ok

    ==> Submitting (uva, account nssac_covid19, time limit 3:00:00)

    ==> Submitted job 23684591

        Follow progress:   tail -f /home/ads7fg/review-logs/review-SPIRALE_review_input-23684591.log
        Job status:        squeue -j 23684591
        Cancel it:         scancel 23684591

Two rows in the table are worth reading closely. Section 11, the task-description
digest, is 60,976 characters, close to this config's 64,000-character cap; had it
been longer, the row would say `⚠ TRUNCATED` and the config's `max_section_chars`
and `num_ctx` would need raising together. And sections 1 and 2 each feed two
criteria, which is deliberate: the proposal summary supports both technical merit
and mission fit.

At this point you can log out.

## 6. Follow the review and read the report

Once the job starts, `tail -f` on the log shows its progress. This run started
within a minute of submission:

    tail -f ~/review-logs/review-SPIRALE_review_input-23684591.log

    Review started on udc-aw32-8c0 at Mon Nov 30 12:28:42 EST 2026
    Checking model backends ...
    OK    uva:Kimi K2.5 (sample 1): uva -> Kimi K2.5: ok
    OK    uva:Kimi K2.5 (sample 2): uva -> Kimi K2.5: ok
    Reviewing with uva:Kimi K2.5 (sample 1) ...
    Reviewing with uva:Kimi K2.5 (sample 2) ...
    Synthesizing recommendations ...
    Wrote per-model reports, keywords, and compliance_report_combined_20261130-122843.md (compliance_report_combined_20261130-122843.html, compliance_report_combined_20261130-122843.pdf)
    Review ended at Mon Nov 30 12:50:53 EST 2026 with exit status 0

The whole review took 22 minutes: 10 for each of Kimi's two passes over the 16
criteria, 2 for the synthesis, and a few seconds for the PDF. (Since 2026-12-09,
each pass scores every criterion twice and the report gives the mean and range, so
a review takes about twice as long, and the two passes are labelled `run 1` and
`run 2` instead of `sample 1` and `sample 2`.) Kimi's speed depends
on load; the same pass took 46 minutes on 2026-11-19. If the service drops a reply,
the log shows a `retrying` line and the run carries on; this run had none.

The reports are in the `--outdir` folder:

    $ ls ~/reviews/igor-walkthrough
    compliance_report_combined_20261130-122843.html
    compliance_report_combined_20261130-122843.md
    compliance_report_combined_20261130-122843.pdf
    compliance_report_keywords_20261130-122843.md
    compliance_report_uva_Kimi_K2.5_(sample_1)_20261130-122843.md
    compliance_report_uva_Kimi_K2.5_(sample_2)_20261130-122843.md

Open the combined PDF in Open OnDemand's file browser, or copy it to your computer:

    scp "<computing-id>@login.hpc.virginia.edu:~/reviews/igor-walkthrough/compliance_report_combined_20261130-122843.pdf" .

Because both samples came from Kimi, the report labels its comparisons as
consistency between two samples, not agreement between two reviewers. A score that
differs by 2 or more points between the samples (marked ★) is one the model is unsure
about. For a second, independent opinion, run the same command with `--hybrid` after
a one-time `bash setup_rivanna.sh --pull-models`.

[Read the report](https://dads2busy.github.io/proposal-reviewer/guide/report/) explains each
section of the combined report.
