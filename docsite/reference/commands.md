# Commands

Run these from `~/git/proposal-reviewer` on a Rivanna login node. `run_review.sh`
loads the modules it needs; before the Python commands, run `module load miniforge`
(and `module load texlive/2025` for the PDF of an interactive review).

## run_review.sh

Checks a config against a proposal, checks the backends, and submits the review as a
Slurm batch job. See [Run a review](../guide/run.md).

```text
bash run_review.sh PROPOSAL CONFIG [--uva | --hybrid | --ollama] [options]
bash run_review.sh NARRATIVE ATTACHMENT... CONFIG [options]
```

With several proposal files, the first is the narrative and the rest are its
attachments; they are merged into `NARRATIVE_merged.md` (beside the narrative, or in
`--outdir`), and that file is checked and reviewed.

| Option | Meaning |
|---|---|
| `--uva` | Kimi twice on UVA RC GenAI. No GPU. Partition `standard`. The default. |
| `--hybrid` | Kimi plus local `qwen2.5:32b`. Partition `gpu`. |
| `--ollama` | Local `gemma3:27b` and `qwen2.5:32b`. No UVA key. Partition `gpu`. |
| `--account NAME` | Slurm allocation. Not needed if you have only one. |
| `--time H:MM:SS` | Time limit, default `5:00:00`. |
| `--samples N` | Times each model scores each criterion, default 2. 1 is about twice as fast but shows less of the run-to-run spread. |
| `--outdir DIR` | Write the reports here instead of beside the proposal. |
| `--mail` | Email `<computing-id>@virginia.edu` when the job ends or fails. |
| `--force` | Submit even if the dry run finds a criterion with no section or a truncated one, or the config has unverified items. |

Hybrid and Ollama-only runs need `bash setup_rivanna.sh --pull-models` once.

## setup_rivanna.sh

One-time setup in your home directory, safe to run again. See
[Get started](../get-started/index.md#what-setup_rivannash-does).

```text
bash setup_rivanna.sh                # UVA RC GenAI only
bash setup_rivanna.sh --with-ollama  # also install Ollama
bash setup_rivanna.sh --pull-models  # also install Ollama and pull its two models (~43 GB)
```

## draft_config.py

Drafts a config from a solicitation, or revises a config's section mapping from a
dry run. See [Make a config](../guide/config.md).

```text
python draft_config.py SOLICITATION... --out CONFIG [options]
python draft_config.py --revise CONFIG --proposal DRAFT [options]
```

| Option | Meaning |
|---|---|
| `SOLICITATION...` | The solicitation (`.pdf`, `.docx`, `.md`, `.txt`); give several files if it is split across documents. |
| `--out CONFIG` | Where to write the new config. |
| `--revise CONFIG` | Revise this config's section mapping instead of drafting. |
| `--proposal DRAFT` | The proposal draft: dry-run the config against it. |
| `--pages FIRST-LAST` | Send only these pages of a PDF solicitation (one file only). |
| `--model MODEL` | Model to use, default `uva:Kimi K2.5`. |
| `--force` | Overwrite an existing `--out` config, and draft even when a config in `configs/` names the same solicitation number. |
| `--base NAME` | Extend `configs/agencies/NAME.yaml` instead of detecting the sponsor (for example `nsf`). |
| `--no-base` | Draft a full config without a sponsor base. |
| `--template FILE` | The sponsor's proposal template. It is read as part of the solicitation, and each of its section headings is added, word for word, to the requirement list. Repeatable. |
| `--no-requirements` | Skip the requirement list and its audit (two model calls). |
| `--exclude-example NAME` | Leave this example config out of the prompt, to test drafting for the solicitation it was written for. Repeatable; full-config drafts only. |

## merge_proposal.py

Merges a narrative and its attachments into one file. See
[Proposals in several files](../guide/several-files.md).

```text
python merge_proposal.py NARRATIVE ATTACHMENT... --out MERGED.md [--config CONFIG]
```

| Option | Meaning |
|---|---|
| `--out OUT` | The merged file to write. |
| `--config CONFIG` | The review's config: places the attachments before its `stop_marker`. |

## proposal_reviewer.py

The review engine. `run_review.sh` calls it in the batch job; call it yourself for a
dry run, a backend check, or an [interactive review](../guide/run.md#running-interactively-tmux-and-ijob).

```bash
# Validate a config against a proposal without calling any model:
python proposal_reviewer.py PROPOSAL --config CONFIG --dry-run

# Full review, with the models named in the config:
python proposal_reviewer.py PROPOSAL --config CONFIG

# Override the config's models for one run:
python proposal_reviewer.py PROPOSAL --config CONFIG --models "uva:Kimi K2.5" qwen2.5:32b

# Confirm this node can reach and authenticate against each backend:
python proposal_reviewer.py --config CONFIG --check-provider
```

| Option | Meaning |
|---|---|
| `--config CONFIG` | The config. Required. |
| `--models MODEL_A MODEL_B` | Override the config's two models. |
| `--dry-run` | Validate the config and section mapping without calling models. |
| `--check-provider` | Test connectivity and authentication for each model, then exit. |
| `--outdir DIR` | Write reports here instead of beside the proposal (created if missing; an unusable one is rejected before any model call). |
| `--no-check` | Skip pinging both backends before a full run. |
| `--samples N` | Score each criterion N times per model and report the mean (default: the config's `samples`, else 2). |
