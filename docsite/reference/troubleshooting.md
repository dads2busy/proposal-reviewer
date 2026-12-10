# Troubleshooting

Each entry starts with the message you see, or its start. Messages are grouped by
the step that prints them.

## Installing

**`No 'module' command. Is this a UVA HPC node?`** or
**`No sbatch. Run this on a UVA HPC login node.`**
:   You are not on Rivanna. Log in with `ssh <computing-id>@login.hpc.virginia.edu`
    and run the command there.

**`PyYAML is missing. Run: bash setup_rivanna.sh`** or
**`Missing dependency: pyyaml`**
:   Setup has not run for this Python. Run `bash setup_rivanna.sh`, and
    `module load miniforge` before calling a Python script yourself. Rivanna's system
    `python3` (3.6) is too old.

**Every criterion shows `NO`, and the dry run lists almost no sections**
:   An old pandoc (2.0.6) wrote headings the section parser cannot see. Run
    `bash setup_rivanna.sh` again and open a new shell, so that `~/.local/bin` comes
    first on your `PATH` (`which pandoc` should print `~/.local/bin/pandoc`).

## Reaching the UVA API

**`key rejected by open-webui.rc.virginia.edu (HTTP 401)`** or
**`The UVA API check failed`**
:   Either the key is missing or wrong, or this node is one the API refuses. A
    VPN-connected laptop and the `bii-gpu` partition get 401 even with a valid key.
    Run the check on a login node first:
    `python proposal_reviewer.py --config CONFIG --check-provider`. If it passes
    there, the node was the problem; if it fails there too, check `.env` (see
    [Get started](../get-started/index.md#1-get-a-uva-api-key)). Details are on
    [UVA RC GenAI access](uva-access.md).

**`refused the connection; the service may be restarting`**
:   The service is down for a moment. The run retries for up to five minutes. If it
    ends with **`still refused connections`**, submit the review again later.

**`dropped the reply 3 times in a row`**
:   The service cut off three replies in a row. Single drops are retried and
    logged; three in a row stop the run. Submit it again.

## Drafting a config

**`... If it is for this proposal, review with it, and ...`** (a config already names
the solicitation number)
:   A config in `configs/` was drafted from the same solicitation. Use it if it is
    for your proposal; pass `--force` if your proposal needs its own config, such as a
    different focus area of the same call. See
    [the existing-config check](../guide/config.md#the-existing-config-check).

**`The solicitation is ... characters, over the ... limit`**
:   Send only the pages with the program description, the required outline and the
    evaluation criteria: `--pages FIRST-LAST` for a single PDF, or extract those
    parts into a smaller file.

**`... already exists. Pass --force to overwrite it`**
:   `--out` names an existing config. Pick a new name, or pass `--force` to replace
    it. To change only the section mapping of a config you have, use `--revise`.

**`--revise needs --proposal DRAFT to dry-run against.`**
:   `--revise` works from a dry run, so it needs the proposal:
    `python draft_config.py --revise CONFIG --proposal PROPOSAL`.

## Before a review is submitted

**`Some criteria found no section (NO above) and would score 0.`**
:   The config maps a criterion to a section the proposal does not have, often
    because the draft's headings changed. Run
    `python draft_config.py --revise CONFIG --proposal PROPOSAL`, or fix the
    `section` entries by hand. See [Fix the section mapping](../guide/config.md#4-fix-the-section-mapping).

**`Some criteria are truncated (TRUNCATED above)`**
:   A criterion's text is longer than `max_section_chars`, so the models would see
    only its start. `--revise` maps a whole-document (`"*"`) criterion to the
    sections it covers; otherwise raise `max_section_chars` and `num_ctx` together
    (see [Config keys](config-keys.md)).

**`These items need a person's check`**
:   Some criteria failed the trace check (`trace: unverified`), or the draft dropped
    base criteria (`unverified_drops`). Check each against the solicitation, then
    remove the mark or the entry. See
    [Source quotes and the trace check](../guide/config.md#source-quotes-and-the-trace-check).

**`This config does not declare the UVA provider`**
:   Copy the `providers:` block from `configs/uva-kimi-example.yaml` into the config,
    or run with `--ollama`.

**`You have several allocations (...). Pass --account NAME.`**
:   Name the one to charge: `bash run_review.sh ... --account NAME`. `allocations`
    lists yours.

**`Proposal file not found`** or **`Merging the proposal files failed`**
:   Check the paths; with several files, the config comes last. See
    [Proposals in several files](../guide/several-files.md).

**`warning: section N does not hold all of FILE`** (while merging)
:   A line in the attachment starts a section of its own, usually because it matches
    one of the config's `heading_patterns`. Check that section in the dry run.

## During or after the run

**`Ollama is not running. On a GPU node, start it with: ollama serve ...`**
:   For an interactive hybrid or Ollama-only review, start `ollama serve` on the
    compute node before the review. `run_review.sh` does this for you.

**`ERROR: another Ollama is already running on this node. Resubmit.`**
:   The job landed on a GPU node where someone else's Ollama answers. The job stops
    rather than send your draft to it. Submit it again.

**`Ollama is not installed`** or **`Model ... is not pulled`**
:   Run `bash setup_rivanna.sh --pull-models` once (about 43 GB).

**`no PDF engine found`**
:   The `.md` and `.html` reports were written. For an interactive run, run
    `module load texlive/2025` in the shell before the review. See
    [PDF output](models.md#pdf-output).

**The job is still `PENDING`**
:   It is waiting in the Slurm queue; the log file appears when it starts.
    `squeue -j <jobid>` shows its state.

**A criterion's score looks wrong**
:   Check which section it read in the dry run, and whether its range is wide or it
    carries a ★. See [Read the report](../guide/report.md) and
    [What a review can tell you](../guide/limits.md).
