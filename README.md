# proposal-reviewer

Scores a grant proposal against the funding opportunity's rubric and writes a report
of strengths, gaps and recommended fixes. Two models score every criterion, a keyword
scan checks for required phrases, and the results are merged into one report
(`.md`, `.html`, `.pdf`).

The models run on UVA's RC GenAI service, on a local [Ollama](https://ollama.com), or
one on each, so a draft never reaches a commercial provider. Reviewing a draft costs
nothing, so you can review it again after every revision.

## Quick start (UVA HPC)

This is the simplest path: UVA's Kimi model only, no GPU. Before you start, you
need:

- a UVA Research Computing account, so that you can log in to Rivanna;
- membership in an allocation, which the allocation's owner (usually your PI) adds
  you to. Run `allocations` on Rivanna to see yours;
- access to UVA's RC GenAI service (see step 1).

For the same steps with a real proposal and the output of each command, see the
[IGoR walkthrough](docs/walkthrough-igor.md). To practice before using a real draft,
the [practice kit](examples/igor-practice/README.md) has a fictional IGoR proposal
that you can review yourself, with exercises and an answer key.

### 1. Get a UVA API key

1. Go to [open-webui.rc.virginia.edu](https://open-webui.rc.virginia.edu) and sign
   in with your computing ID and Eservices password, then Duo.
2. Click your profile icon (top right), then **Settings**, then **Account**.
3. Click **Show** next to **API Keys**. Copy the key shown, or create a new one.

The service is for UVA research and requires an active Research Computing account;
see the [RC GenAI user guide](https://www.rc.virginia.edu/userinfo/rcgenai-userguide/)
for eligibility and data rules. The key is tied to your computing ID, so do not share
it or commit it. If it leaks, create a new one on the same page.

### 2. Install (once)

Log in to Rivanna (`ssh <computing-id>@login.hpc.virginia.edu`) and run:

    git clone https://github.com/dads2busy/proposal-reviewer.git ~/git/proposal-reviewer
    cd ~/git/proposal-reviewer
    bash setup_rivanna.sh

Paste your key when asked. The script installs everything into your home directory
and finishes by checking that it can reach the UVA API.

### 3. Practice on a fictional proposal (recommended)

Before using a real draft, review the practice kit's fictional IGoR proposal:

    bash run_review.sh examples/igor-practice/proposal.md configs/arpa-h-igor.yaml \
        --outdir ~/reviews/practice

This runs the same steps as a real review, described in step 5. When it finishes,
compare the report with the answer key in
[`examples/igor-practice/README.md`](examples/igor-practice/README.md), which also
has exercises on drafting a config from a solicitation.

### 4. Make a config for your funding opportunity

Copy your proposal to Rivanna (with `scp`, or Open OnDemand's file browser at
[ood.hpc.virginia.edu](https://ood.hpc.virginia.edu)). If it is split across several
files, such as a narrative and attachments, merge them into one (see
[Proposals in several files](#proposals-in-several-files)) and use the merged file
in this step.

A config holds the opportunity's criteria, point values and required phrases. If
`configs/` already has one for your opportunity, skip the rest of this step.
Otherwise, copy the solicitation to Rivanna too and have the model draft one:

    module load miniforge
    python draft_config.py SOLICITATION.pdf --out configs/<short-name>.yaml \
        --proposal PROPOSAL.docx

If the solicitation is split across several files, list them all. If the sponsor
gives a proposal template (the outline a proposal must follow), add
`--template TEMPLATE.docx`. The command drafts the config, then dry-runs it against your proposal. Next:

- Compare the criteria and points in `configs/<short-name>.notes.md` against the
  solicitation.
- Read the notes' "Requirements" section. It lists everything the model found the
  solicitation asks of a proposal, and which criterion scores each item. An item
  under "Not scored" or "To check" that reviewers would judge in the proposal is
  missing from the config: add it to a criterion's `look_for`.
- In the dry run, every criterion should show `found: yes`. If one shows `NO` or an
  implausible word count, fix the mapping, and repeat until it is clean:

      python draft_config.py --revise configs/<short-name>.yaml --proposal PROPOSAL.docx

[Creating a config](#creating-a-config-for-a-new-proposal) has the details.

### 5. Run a review

From the login node:

    cd ~/git/proposal-reviewer
    bash run_review.sh PROPOSAL.docx configs/<short-name>.yaml

If the proposal is in several files, list them all before the config, the narrative
first: `run_review.sh` merges them (see
[Proposals in several files](#proposals-in-several-files)) and reviews the merged
file.

`run_review.sh` checks the config against the proposal and checks the UVA API, then
submits the review as a batch job and prints where its log is. If you belong to more
than one allocation, it asks you to name one with `--account NAME`.

You can log out; the job keeps running, and it frees the compute node when it
finishes. The job may wait in the queue before it starts; `squeue -j <jobid>` shows
`PENDING` until then, and the log file appears when it starts. A review then takes
anywhere from 25 minutes to about three and a half hours, depending on how busy
UVA's service is.
Follow it with the `tail -f` command the script prints; it is
finished when the log ends with
`Wrote per-model reports, keywords, and compliance_report_combined_...`.

### 6. Read the report

The reports are written next to the proposal. Open
`compliance_report_combined_<timestamp>.pdf` in Open OnDemand's file browser, or
copy it to your computer:

    scp "<computing-id>@login.hpc.virginia.edu:~/path/to/compliance_report_combined_<timestamp>.pdf" .

This quick start scores each criterion four times with Kimi (two slots of two
samples), which shows whether its scores are stable but not whether a second,
independent model agrees. For that, run a hybrid review: Kimi plus
a local model on a GPU node. It needs a one-time install of Ollama and the model;
see [Choosing the models](#choosing-the-models).

## What the report contains

Each run writes these files, stamped with the same `YYYYMMDD-HHMMSS` so repeated runs
do not overwrite each other:

- `compliance_report_combined_<ts>.md`, `.html` and `.pdf`: the report to read.
- `compliance_report_<model>_<ts>.md`: each model's full review, one per model.
- `compliance_report_keywords_<ts>.md`: which required phrases were found.

The combined report has:

1. Overall scores: each model's subtotal per rubric section, and its total.
2. Top recommendations: the most valuable fixes, ranked by one model after both
   have finished.
3. Per-criterion scores side by side. Each slot scores every criterion twice by
   default, so each column gives the mean of its samples, with the lowest and
   highest in brackets, as `7.5 (6–9)`. A ★ marks criteria where the models are 2 or
   more points apart; those scores deserve the least trust. "(attachment-based)"
   beside a name marks a criterion that rests mostly on attachments the engine
   does not read, so its score reflects only what the narrative says about them.
   "(N of M sections unparsed: MODEL)" means that model's reply for some of a
   criterion's sections could not be read; its score is the weighted mean of the
   sections that were read.
4. Priority gaps: criteria where both models took off points, ranked by points lost,
   with each model's reasons.
5. Strengths: criteria where both models gave at least 80% of the points.
6. Required phrases the keyword scan did not find.

For each criterion, a model sees only the criterion, what reviewers look for (from
the config), and the matching section of the proposal. It awards 0 to the maximum
points and lists strengths and gaps. A criterion whose section cannot be found gets
0 without a model call. The keyword scan is reported separately and does not change
any score.

Since 2026-12-09 the models score on a stated scale: full points when everything
the criterion asks for is addressed with specifics, about three quarters with minor
gaps, about half when required elements are missing or only asserted, about a
quarter when the topic is only touched on, and 0 when it is not addressed. Before,
they were told only to be critical, and Kimi scored weak proposals lower. Do not
compare a score from before that date with one from after it; review the earlier
draft again instead.

In a hybrid review, the two models' totals are not on the same footing.
`qwen2.5:32b` rarely scores low. On a strong proposal the two stay close (Kimi 66
and qwen 81.5 of 104 on one IGoR draft), but on the weak practice proposal Kimi
gave 39 and qwen 67.5. Use the gaps that both models name, which are what the
priority gaps and recommendations are built from, rather than either total.

### What a review can and cannot tell you

A review checks whether the proposal covers what the criteria ask for. It is a
weaker judge of how well the proposal argues its methods. We tested this on the
three fictional practice proposals, each written with known weaknesses (see
`examples/`):

- Weaknesses that a criterion names, or that the proposal itself states, were
  flagged in nearly every report: a missing project manager, risks without
  alternative approaches, computing paid for two of three years, an assessment
  with no reliability evidence.
- Subtler gaps in method were flagged less often. A missing power estimate for one
  sub-analysis of an NIH proposal appeared in 1 report of 3.
- A paragraph that addresses a requirement weakly usually passes. The NIH
  proposal argues that no biological variable matters beyond sex, and the models
  mostly accepted that argument.
- Something no criterion asks for is not reported, such as an advisory board
  described by role rather than by name.

A high score therefore means that the proposal has no gap the criteria name, not
that it has no weakness. The NIH practice proposal scored 85 to 92 of 100 with five
known weaknesses. Use the report to find what is missing, and have a colleague judge
the science.

A revision shows in the scores when the fix is large enough and sits in a section
the criterion reads. On the IGoR practice proposal, the three criteria whose
sections were fixed rose by 1 to 4 points. On a DOE Genesis proposal, two
revisions added commercialization material, and that criterion rose from 3 of 15
to 6 and 8.

How far a score moves between runs of the same draft depends on the proposal. On
the IGoR proposal, the 13 unchanged criteria moved by 0.15 points on average. On
the DOE proposal, three reviews of the same draft gave one 20-point criterion 9.5,
11.5 and 12. This is why a review scores each criterion four times by default
and prints the range of those scores beside the mean. A change smaller than that
range is noise. A larger one may still be noise, since one review of that draft
had scored the criterion 12 and 12, and another 10 and 9. Before you act on a
change, review the unchanged draft a second time and compare the revision with
both reviews.

Each criterion reads only its own sections; the dry run shows which. If a fix
belongs in a section that the criterion does not read, change the mapping with
`--revise` or by hand rather than move the text. The DOE commercialization
criterion scored 0 for both revisions until it was mapped to the sections where
they had put the material.

## Creating a config for a new proposal

`draft_config.py` has a model write the config from the solicitation. It sends the
solicitation, the three example configs, the config schema
(`.claude/rules/writing-configs.md`) and the prompt in
[`docs/new-config-prompt.md`](docs/new-config-prompt.md) to UVA's Kimi, checks the
YAML that comes back, and writes it under `configs/`. Like a review, it must run on a
node the UVA API accepts, such as a login node or a `standard` or `gpu` job (see
[UVA RC GenAI access](#uva-rc-genai-access)). `--model qwen2.5:32b` uses a local
Ollama model instead.

1. Draft the config, and dry-run it against the proposal in the same step:

       python draft_config.py SOLICITATION.pdf --out configs/<short-name>.yaml \
           --proposal DRAFT.docx

   This takes a few minutes. Leave out `--proposal` to draft without the dry run.
   If the solicitation is split across documents, such as a program description and
   a separate appendix of evaluation criteria, list them all. If the sponsor gives a
   proposal template (the outline a proposal must follow, such as ARPA-H's
   Appendix C.1), give it with `--template FILE`: the model takes the sections
   from it, and each of its section headings goes into the requirement list
   described in step 2, word for word. If the solicitation is long, send
   only the pages with the program description, the required outline and the
   evaluation criteria, for example `--pages 30-48`. When the model's points do not
   add up, the script asks it once more, naming the problem.

   Before it calls the model, the script looks for the solicitation's number
   (such as `DE-FOA-0003612` or `NSF 25-545`) near the start of the solicitation,
   and stops if a config in `configs/` already names it. Use that config if it
   is for your proposal. A solicitation can cover several proposals that each
   need their own config, such as two focus areas of one DOE RFA; then pass
   `--force` to draft anyway. The new config's first line records the number
   (`# Solicitation: ...`) so that a later draft finds it. The check cannot
   find a config when the solicitation has no number the script knows (ARPA-H's
   appendices carry none), or when an older config does not mention it.

   The script looks for the sponsor in the solicitation and prints `Base: ...` or
   `No base: ...`. When a base exists under `configs/agencies/`, the model writes a
   config that starts with `extends:` and lists only what this solicitation adds,
   changes or drops. The script checks that, then saves the config with the base's
   criteria copied in and a `base_copied_from` entry naming the base file, its
   checksum and the criteria dropped from it. Later edits to the base therefore
   do not change the rubric of a proposal under review. The check lines and the
   notes list what the solicitation changed, so you read the differences and not
   the whole rubric.

   Draft one config per proposal and use it for every review of every revised
   draft, so that score changes come from the edits and not from a new rubric.
   Two drafts from the same solicitation can differ a lot. To fix the mapping
   after the draft's headings change, use `--revise` (step 3), which cannot
   change criteria or points. Pass
   `--base NAME` (for example `--base nsf`) to choose a base yourself, or
   `--no-base` to draft a full config. Each criterion the model writes carries a
   `source` quote that the script looks up in the solicitation text. A criterion
   whose quote is not found, or whose points do not appear in it, is marked
   `trace: unverified` and `run_review.sh` will not submit the config until you
   have checked it. Each statement in the program summary (`rfa_context`) carries
   a quote too, checked the same way; a statement without one is listed under
   `unverified_context`, with the same effect. Every base criterion the model
   drops is listed under `unverified_drops`, even when its quote is found,
   because a dropped criterion takes what it asks out of every review.
2. Check the rubric by hand. The model's notes are in
   `configs/<short-name>.notes.md`.
   - With a base, read the `check:` lines the script printed and the notes' table
     of changed criteria, "Trace check failures", "Weights we chose" (the
     weights the model picked because the solicitation gave no points), "Program
     context sources" and "Base criteria dropped". Check each against the
     solicitation. When the solicitation states specific requirements, such as
     technical areas or performance targets, the model adds one sub-criterion
     per requirement beside the base criterion they fall under, in the same
     group, and lowers the base criterion's points to the share the base sets
     for it (`keep`, 40% in the ARPA-H base) to make room. A base without
     `keep` (NSF, NIH, DOE) takes nothing in its groups: the solicitation's own
     criteria go in a new group, which raises the total by its points. Either
     way each base group keeps the base's points, and the base criteria keep
     their wording, so they still judge everything they ask; the script
     refuses a reply that changes a base criterion's `look_for`, `name` or
     `group`, or a group's points. The notes list each base criterion's
     sub-criteria and points, and any new group; check that each requirement
     has a criterion and that the points follow the solicitation's emphasis.
   - Without a base, check the notes' full table of criteria and point values
     against the solicitation, and read the `check:` lines, such as point totals
     that do not add up.

   Models sometimes miscopy a point value or add a criterion the solicitation does
   not have. The trace check catches a quote that is not in the solicitation and a
   published point value that is missing from its quote. It does not catch a
   criterion attached to the wrong quote, or a statement broader than its quote,
   such as an exclusion from one topic area written as if it applied to the whole
   program. "Program context sources" puts each statement beside its quote so
   that you can see this.

   Drafting also misses requirements, and which ones changes from draft to draft.
   So before drafting, the script asks the model to list everything a reviewer
   would expect a proposal to contain, adds each section heading of the
   `--template` file word for word (a model's list shortens some), and attaches
   that list to the drafting prompt. After drafting, it asks the model which criterion or keyword scores
   each item, with the words that do, and checks that those words are in that
   criterion's `look_for`. The notes' "Requirements" section gives the result,
   item by item:
   - "Not accounted for": the check got no answer for the item.
   - "To check": the answer named a criterion that does not exist, or words that
     are not in it.
   - "Not scored": no criterion asks for it, with the model's reason. Some are
     right (page limits, forms); an item reviewers would judge in the proposal
     is a gap.
   - "Scored": the item beside the criterion and words that score it. Check that
     the words ask for the item itself and not only its topic: "major technical
     risks identified" does not ask for alternative approaches.

   The list and the audit reduce misses but do not remove them. In three IGoR
   drafts on 2026-12-08, one list left out the solicitation's preference for
   open-source licenses, so neither the config nor the notes mentioned it. The
   audit's reasons are short and can be wrong: it called the template's "Goals
   and Impact" and "Risk Mitigation/Contingency Plans and Alternative
   Approaches" sections "submission format" in all three. Read every "Not
   scored" item, whatever its reason, and compare the list with the
   solicitation's own requirements.

   Add what is missing to a criterion's `look_for` by hand. The two calls take a
   few more minutes; `--no-requirements` skips them. `--revise` adds its notes
   after the drafting notes and keeps them.
3. Fix the section mapping. In the dry run, every criterion should show
   `found: yes` with a plausible word count, and none should be flagged
   `⚠ TRUNCATED`. If any is wrong, run

       python draft_config.py --revise configs/<short-name>.yaml --proposal DRAFT.docx

   which dry-runs the config, sends the result and the draft's headings to the
   model, writes the corrected config (keeping the old one as `.yaml.bak`) and
   dry-runs it again. Repeat until the mapping is clean, or edit the YAML by hand.
   The model names any unnumbered subheading a criterion needs by copying its
   line into `section_headings`, and the script writes a `heading_patterns` entry
   for it. The model then gives each criterion the sections it reads, with
   `section` for one or `sections` for several (for a base criterion, through
   `criteria_override`). A criterion with several sections is scored on each
   batch of sections that fits `max_section_chars`, and its score is the
   weighted mean, out of its own `max`. The dry
   run lists "Sections no criterion reads"; the model must have a criterion
   read each of them, or list it in `unscored_sections` when the solicitation
   does not score it, such as references. The script raises `max_section_chars`
   and `num_ctx` to fit the largest mapped section. If the revised config still
   has a row with `NO` or `⚠ TRUNCATED`, or a section that is neither read nor
   listed as unscored, the script asks the model once more, naming them, and
   keeps the reply with fewer of them. Check `unscored_sections` too: a section
   listed there is not reviewed. Read the new mapping to check that each
   criterion reads the parts of the proposal it should.
4. Run the review.
5. Commit the config, not the proposal, its reports, or the `.notes.md` and `.bak`
   files (`.gitignore` excludes those).

If the draft is spread over several files, merge them into one first and give the
merged file to `--proposal` (see
[Proposals in several files](#proposals-in-several-files)), since the dry run and the
review both read a single file. The dry run then lists the attachments' sections
under "Sections no criterion reads" until a criterion reads them.

Without HPC access, the same prompt works in a chat window; `docs/new-config-prompt.md`
says which files to attach. UVA's web interface
([open-webui.rc.virginia.edu](https://open-webui.rc.virginia.edu)) may see the draft.
A commercial chatbot such as ChatGPT, Claude or Gemini may see the solicitation,
which is public, but never the draft.

## Running a review on HPC, step by step

### Choosing the models

| Run | `run_review.sh` | `--models` | Partition | Time (IGoR, 16 criteria, one sample per slot) |
|---|---|---|---|---|
| UVA only | (default) | `"uva:Kimi K2.5" "uva:Kimi K2.5"` | `standard`, 1 core | 22 minutes (2026-11-30) |
| Hybrid | `--hybrid` | `"uva:Kimi K2.5" qwen2.5:32b` | `gpu`, 1 GPU, 4 cores | 58 minutes (2026-11-19) |
| Ollama only | `--ollama` | `gemma3:27b qwen2.5:32b` | `gpu`, 1 GPU, 4 cores | |

- **UVA only** needs no GPU and no Ollama. Both slots are the same model, so the
  combined report says so: its samples show whether a score is stable, not whether
  two reviewers agree. The second slot runs at a higher temperature (0.6) so that
  it samples more widely.
- **Hybrid** gives two independent opinions from different model families. It needs
  Ollama and `qwen2.5:32b` installed once, from a login node:

      cd ~/git/proposal-reviewer
      bash setup_rivanna.sh --pull-models     # about 43 GB into your home directory

  Each run then needs `ollama serve` on the compute node, which `run_review.sh`
  starts for you, and the general `gpu` partition, because the UVA API refuses
  `bii-gpu`. Of the 58
  minutes on 2026-11-19, Kimi took 46 to score 16 criteria, `qwen2.5:32b` took 6 on
  an RTX A6000, and the synthesis took 6.
- **Ollama only** needs no UVA key, and the same one-time
  `bash setup_rivanna.sh --pull-models` as a hybrid run. If you run it interactively
  instead, any GPU partition works, including `bii-gpu` with `--gres=gpu:v100:1`.

Kimi's speed varies with load on UVA's service: one pass over the 16 IGoR criteria
took 46 minutes on 2026-11-19 and 10 minutes on 2026-11-30. At the slower pace, a
UVA-only run (four Kimi passes, two per slot, plus the synthesis) would take about
three and a half hours, which the 5-hour default limit in `run_review.sh` covers.
`--samples 1` halves the time and shows less of the spread between runs.

A UVA-only run just waits on HTTP, so one core is enough. With local Ollama, 2 to 4
cores is plenty for a GPU-resident model; more buys nothing.

### Submitting with run_review.sh

    bash run_review.sh PROPOSAL CONFIG [--uva | --hybrid | --ollama] [options]
    bash run_review.sh NARRATIVE ATTACHMENT... CONFIG [options]

Run it on a login node. Given several proposal files, it first merges them into one
(see [Proposals in several files](#proposals-in-several-files)). Before submitting, it:

1. checks that the config declares the `uva` provider (UVA and hybrid runs);
2. dry-runs the config against the proposal, and refuses to submit if a criterion
   finds no section, since that criterion would score 0, or is truncated, since the
   models would see only the start of its text (`--force` overrides both);
3. checks the UVA API (UVA and hybrid runs), and that Ollama and the models are
   installed (hybrid and Ollama-only runs).

The job loads `miniforge` and `texlive/2025`, starts `ollama serve` when the run
needs it (and stops it afterwards), and runs the review. If another Ollama already
answers on the node, which can happen on a shared GPU node, the job stops rather
than send the draft to a server that is not yours. Resubmit if that happens.

Options:

- `--account NAME`: the Slurm allocation. Not needed if you have only one.
- `--time H:MM:SS`: the time limit, default `5:00:00`.
- `--samples N`: how many times each model scores each criterion, default 2.
- `--outdir DIR`: write the reports there instead of beside the proposal.
- `--mail`: email `<computing-id>@virginia.edu` when the job ends or fails.

Logs go to `~/review-logs/review-<proposal>-<jobid>.log`. Check on a job with
`squeue -j <jobid>`, and cancel it with `scancel <jobid>`.

### Running interactively (tmux and ijob)

To watch a review in your terminal instead of a log file, run it yourself on a
compute node.

**Order matters: start tmux on the login node, then `ijob` inside it.** The other way
round, a dropped connection kills the job.

    # 1. On the login node, note its name, then start a named tmux session
    hostname                            # e.g. udc-ba38-32c0; you need it to reattach
    tmux new -s review

    # 2. Inside tmux, claim a compute node (partition from the table above;
    #    find your allocation with `allocations`)
    ijob -A <your_allocation> -p gpu --gres=gpu:1 -c 4 -t 3:00:00

    # 3. ijob has now opened a shell on the compute node. Set it up:
    module load miniforge texlive/2025
    cd ~/git/proposal-reviewer
    ollama serve > /tmp/ollama-$USER.log 2>&1 &   # hybrid and Ollama-only runs

    # 4. Validate the config against the proposal: no model calls, a few seconds
    python proposal_reviewer.py /path/to/PROPOSAL.docx \
        --config configs/arpa-h-igor.yaml --dry-run

    # 5. Confirm THIS node can reach the backends; step 4 does not test that.
    #    Step 6 checks too, but checking here tells you before the long run.
    python proposal_reviewer.py --config configs/arpa-h-igor.yaml \
        --check-provider --models "uva:Kimi K2.5" qwen2.5:32b

    # 6. Run it, saving the progress messages to a log in your home directory
    python proposal_reviewer.py /path/to/PROPOSAL.docx \
        --config configs/arpa-h-igor.yaml \
        --models "uva:Kimi K2.5" qwen2.5:32b 2>&1 | tee ~/review-$(date +%Y%m%d).log

    # 7. Optional: type `exit` now. The shell runs it when the review finishes,
    #    which ends the ijob and releases the node instead of holding it until
    #    the time limit. The engine never reads the keyboard, so the typed
    #    command waits for the shell.
    exit

Step 4 is not optional in practice. `--dry-run` shows which section each criterion
matched and whether any was truncated, which is where config mistakes show up. After
step 6 you have paid for the whole run to find out.

### Detaching and coming back

Detach with `Ctrl-b d` and log out; the run continues. Reattach with:

    tmux attach -t review

The session lives on the login node where you started it, and
`login.hpc.virginia.edu` may put you on a different one when you reconnect. If
`tmux attach` finds no session, go to the node you noted in step 1. From your
laptop, `-J` is the reliable way, because a hop from one login node to another may
be refused without a forwarded key:

    ssh -J login.hpc.virginia.edu udc-ba38-32c0   # the hostname from step 1
    tmux attach -t review

To check without attaching, `tail ~/review-*.log` shows the progress messages, and
`squeue -u $USER` shows whether the job is still alive.

### Command options

These run `proposal_reviewer.py` directly. On Rivanna, run `module load miniforge`
first (and `module load texlive/2025` for the PDF); `run_review.sh` does both for
you.

    # Validate a config against a proposal without calling any model:
    python proposal_reviewer.py PROPOSAL --config CONFIG --dry-run

    # Full review, with the models named in the config:
    python proposal_reviewer.py PROPOSAL --config CONFIG

    # Override the config's models for one run:
    python proposal_reviewer.py PROPOSAL --config CONFIG --models "uva:Kimi K2.5" qwen2.5:32b

    # Confirm this node can reach and authenticate against each backend:
    python proposal_reviewer.py --config CONFIG --check-provider

    # Score each criterion once per model instead of twice (faster, less precise):
    python proposal_reviewer.py PROPOSAL --config CONFIG --samples 1

    # Skip the backend check that a full run makes first:
    python proposal_reviewer.py PROPOSAL --config CONFIG --no-check

    # Write reports somewhere other than beside the proposal:
    python proposal_reviewer.py PROPOSAL --config CONFIG --outdir ~/reviews/spirale

`PROPOSAL` can be `.docx`, `.pdf`, `.md`, `.tex`, or `.txt`. `--outdir` is useful
when the proposal sits on a read-only share or you want run history kept apart from
the draft. The directory is created if missing, and an unusable one is rejected
before any model is called.

A full run starts by pinging both models (the `--check-provider` check) and stops if
either fails. Model A reviews every criterion before model B makes any call, so
without this check a dead second backend would show up only after model A's whole
pass. A local model gets up to ten minutes to answer the ping, since that call is
what loads it into memory; a remote one gets one minute. `--dry-run` makes no model
calls and skips the check.

### Proposals in several files

The engine reviews one file. When a submission puts scored material in several
files, such as a narrative, a budget justification and a data management plan,
`merge_proposal.py` merges them into one:

    module load miniforge
    python merge_proposal.py NARRATIVE.docx Budget_Justification.pdf DMP.docx \
        --out merged.md --config configs/<short-name>.yaml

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

    bash run_review.sh NARRATIVE.docx Budget_Justification.pdf DMP.docx \
        configs/<short-name>.yaml

It writes `NARRATIVE_merged.md` beside the narrative, or in `--outdir`, and
reviews that file; the reports go beside it.

An attachment is scored only by a criterion that reads its section, for example
`section: "9"`. Drafting a config with `--proposal merged.md` maps the sections,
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
proposal; the [IGoR walkthrough](docs/walkthrough-igor.md) shows it.

## Reference

### What setup_rivanna.sh does

    bash setup_rivanna.sh                # UVA RC GenAI only
    bash setup_rivanna.sh --with-ollama  # also install Ollama
    bash setup_rivanna.sh --pull-models  # also install Ollama and pull its two models (~43 GB)

Each step checks first and skips what is already done, so it is safe to run again,
for example to add Ollama later. It:

1. Installs PyYAML for the `miniforge` module's Python. Rivanna's system `python3`
   is 3.6, which is too old for the engine. `run_review.sh` loads `miniforge` for
   you; run `module load miniforge` yourself before `draft_config.py` or an
   interactive review.
2. Installs pandoc 3.1.11 into `~/.local/bin`. The system pandoc (2.0.6) is too old
   for two reasons: it writes setext headings the section parser cannot see, and
   its LaTeX output no longer compiles under TeX Live 2025.
3. Puts `~/.local/bin` ahead of `/usr/bin` in `~/.bashrc`, or you silently get
   pandoc 2.0.6 back.
4. Creates `.env` (mode 600) and asks for your UVA API key (see
   [Get a UVA API key](#1-get-a-uva-api-key)). To add the key later, put
   `UVARC_GenAI_API=<key>` in `.env`.
5. With `--with-ollama` or `--pull-models`, installs Ollama 0.33.2 into `~/.local`.
   `--pull-models` also downloads `gemma3:27b` (17 GB) and `qwen2.5:32b` (24 GB) into
   `~/.ollama`.
6. Checks that the node can reach the UVA API.

### UVA RC GenAI access

**Being on an HPC node is necessary but not sufficient.** A VPN-connected laptop
gets HTTP 401 even with a valid key, because Apache rejects the request before the
key is checked. Browser access via NetBadge works from anywhere, so it says nothing
about API access. Some HPC nodes are refused the same way. The sign is a 401 that is
identical with a valid key and with none, and carries no `WWW-Authenticate` header.
A rejected key would instead come back as JSON from Open WebUI. So when this
happens, do not start editing `.env`.

What we have observed so far:

| Where | UVA API | Last checked |
|---|---|---|
| Login node | allowed | 2026-11-30 |
| `standard` partition | allowed | 2026-11-30 |
| `gpu` partition | allowed | 2026-11-30 |
| `bii-gpu` partition | **401** | 2026-11-19 |
| VPN-connected laptop | **401** | 2026-08-25 |

This is not a published policy and may change, so check the node you are on, and
again whenever you move to a different one:

    module load miniforge
    python proposal_reviewer.py --config CONFIG --check-provider

Even from an allowed node, the service sometimes drops a reply partway through or
stalls until the read times out. The engine retries these, as it does a 5xx or a
429, up to three attempts with a short backoff, and prints a line to stderr for each
retry:

    uva: IncompleteRead from open-webui.rc.virginia.edu; retrying in 1s (attempt 2/3)

A run on 2026-11-19 logged nine such retries and recovered from all of them. A call
that fails all three attempts stops the run with
`dropped the reply 3 times in a row`. A timeout against Ollama is not retried,
because that call has already waited its full timeout.

The service also goes down now and then: on 2026-11-30 it refused every connection
for about five minutes, which ended a review partway through. A refused connection
is now retried for up to five minutes, with waits of 15, 30 and then 60 seconds, each
logged as `refused the connection; the service may be restarting`. If it is still
refusing after that, the run stops with `still refused connections`; submit it again
later. The check at the start of a run does not wait, so a node that cannot reach the
service is told at once.

### Model backends

A model name may carry a provider prefix. A bare name means local Ollama, so older
configs need no changes:

    models: ["gemma3:27b", "qwen2.5:32b"]            # both local Ollama
    models: ["uva:Kimi K2.5", "ollama:qwen2.5:32b"]  # hybrid
    models: ["uva:Kimi K2.5", "uva:Kimi K2.5"]       # UVA only

"Local" means the machine running the review: your laptop, or an HPC GPU node with
`ollama serve` running. Ollama is called on its native `/api/chat` endpoint, so the
config's `num_ctx` takes effect, and its thread count is capped to the cores the job
holds.

Other providers are declared in the config and take their key from the environment,
never from the file:

    providers:
      uva:
        kind: openai
        base_url: https://open-webui.rc.virginia.edu/api/
        api_key_env: UVARC_GenAI_API

`.env` is gitignored, and the engine tightens it to mode 600 when it reads it. A
literal `api_key:` in a config is rejected. See `configs/uva-kimi-example.yaml` for a
complete UVA example.

An Ollama on another machine can be declared the same way, with `kind: ollama` and
a `base_url` such as `http://<gpu-node>:11434/api/`. That server must be started
with `OLLAMA_HOST=0.0.0.0:11434` to accept outside connections, which also opens it
to anyone on the cluster network while it runs. We have not yet run a review this
way.

### Local Ollama on HPC

Ollama runs on a GPU compute node without root. `setup_rivanna.sh --pull-models`
installs the Linux release into `~/.local`, so that you have `~/.local/bin/ollama`
and its CUDA libraries in `~/.local/lib/ollama/` (the binary finds them relative to
itself), and pulls both models into `~/.ollama`. Rivanna also has an
`ollama/0.23.4` module, but this repo is tested with the newer 0.33.2.

**Nothing starts the server for you.** The engine does not launch Ollama. Start
`ollama serve` in every job, on the compute node, before the review; it stops when
the allocation ends. If you forget, a full run stops at once with
`Ollama is not running` and the command to start it, before reviewing anything.

On 2026-11-19 Slurm placed a `gpu` job on an RTX A6000 (48 GB), where `qwen2.5:32b`
fits with room to spare. `--gres=gpu:1` takes whatever card is free, so a smaller
card may push part of the model onto the CPU.

Two things on a V100 look alarming but are harmless:

- The serve log says `skipping CUDA device: compute capability not in compiled
  architectures`. Only the `cuda_v13` build rejects the V100; Ollama falls back to
  `cuda_v12` and offloads every layer.
- The two models do not fit in 32 GB of VRAM together. The engine runs one model
  over every criterion before switching, so a run pays for one model swap, not one
  per criterion.

### PDF output

The `.md` and `.html` reports are always written. The `.pdf` needs a
Unicode-capable engine on PATH. The run tries wkhtmltopdf, then weasyprint, then
xelatex and lualatex with several Unicode fonts, and prints `no PDF engine found`
rather than failing if none works. Pandoc's warning about a missing `<title>`
element during rendering is harmless.

On HPC, `module load texlive/2025` provides xelatex. `run_review.sh` loads it in the
job. For an interactive run, load it in the shell that runs the review, since
rendering happens at the end of the run.

**Do not use weasyprint on Rivanna/Afton.** `pip install weasyprint` succeeds, but
every render then fails because RHEL 8's libpango lacks a symbol it needs
(`undefined symbol: pango_context_set_round_glyph_positions`). Use TeX Live.

### Writing a config by hand

The engine (`proposal_reviewer.py`) knows nothing about any particular proposal.
Everything specific to a funding opportunity (criteria, point caps, section map,
keywords, model choices) lives in a YAML file under `configs/`, so reviewing a new
proposal means adding a config, not editing the engine.

See `configs/cdc-ip-26-0102.yaml` (section-targeted scoring) and
`configs/doe-genesis-16a.yaml` (whole-document scoring) for the two patterns, and
`configs/arpa-h-igor.yaml` for a proposal whose outline has no section numbers. The
full list of config keys, and a step-by-step for authoring a new config, is in
`.claude/rules/writing-configs.md`.

Each criterion targets a numbered narrative section (e.g. `section: "1.2"`), several
sections (`sections: ["4.1", "4.2"]`, scored on each batch of sections and
averaged), or the whole
document (`section: "*"`). If the draft's headings are not numbered, map them to IDs
with `heading_patterns` rather than falling back to `"*"`:

    heading_patterns:
      - {pattern: '^TA1\.\s[A-Z][a-z]', id: "4.1"}

Section text is capped per criterion at `max_section_chars` (default 14000) to stay
inside the context window that `num_ctx` sets (default 16384 tokens). Raise the two
together. `--dry-run` flags any section that would be cut and warns when the cap
exceeds what the window can hold. Section subtotals roll up via `section_groups` and
`section_totals`. The `keywords` list is a deterministic regex scan for exact,
checkable requirements that models sometimes miss (specific platforms, named hubs,
required attachments).

### Running on your own Mac

The engine runs the same way on a Mac with a local Ollama:

    brew install ollama pandoc poppler  # poppler provides pdftotext
    pip install pyyaml
    ollama pull gemma3:27b              # two DIFFERENT families; both ~27-32B models
    ollama pull qwen2.5:32b             # run comfortably on a 64 GB machine
    # PDF rendering needs a Unicode-capable engine, one of:
    pip install weasyprint              # or a TeX with xelatex (brew install --cask mactex-no-gui)

This requires Ollama 0.19 or later (MLX backend on Apple Silicon). The UVA backend
does not work from a laptop, even on the VPN; see
[UVA RC GenAI access](#uva-rc-genai-access).

### Other tools

`page_reducer.py` suggests cuts for a proposal that is over its page limit. It sends
a `.docx` to a local Ollama model and writes a copy with suggested deletions struck
through and rewrites in red, to accept or reject in Word. It needs `python-docx`
(`pip install python-docx`) and runs on local Ollama only:

    python page_reducer.py PROPOSAL.docx --model qwen3.6:27b --target-reduction 0.20

### Development

The engine depends only on the Python standard library and PyYAML. The tests use
`unittest` and fake transports, so they make no network calls:

    python -m unittest discover -s tests

To test drafting against a solicitation that one of the three example configs was
written for, leave that example out, or the model returns it nearly unchanged:

    python draft_config.py APPENDIX_A.pdf APPENDIX_C.pdf --out /tmp/igor.yaml \
        --exclude-example arpa-h-igor.yaml --proposal DRAFT.docx

Project conventions for working on the engine are in `CLAUDE.md`.
