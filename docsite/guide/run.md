# Run a review

Once you have a config whose dry run is clean (see [Make a config](config.md)), run
the review from a Rivanna login node:

```bash
cd ~/git/proposal-reviewer
bash run_review.sh PROPOSAL.docx configs/<short-name>.yaml
```

If the proposal is in several files, list them all before the config, the narrative
first. `run_review.sh` merges them (see [Proposals in several files](several-files.md))
and reviews the merged file.

`PROPOSAL` can be `.docx`, `.pdf`, `.md`, `.tex` or `.txt`. The reports are written
beside the proposal; `--outdir DIR` writes them somewhere else, which is useful when
the proposal sits on a read-only share or you want run history kept apart from the
draft.

## What run_review.sh checks before it submits

Run it on a login node. Before submitting, it:

1. checks that the config declares the `uva` provider (UVA and hybrid runs);
2. dry-runs the config against the proposal, and refuses to submit if a criterion
   finds no section, since that criterion would score 0, or is truncated, since the
   models would see only the start of its text;
3. refuses a config with criteria marked `trace: unverified` or base criteria the
   draft dropped, until you have checked them (see
   [Make a config](config.md#source-quotes-and-the-trace-check));
4. checks the UVA API (UVA and hybrid runs), and that Ollama and the models are
   installed (hybrid and Ollama-only runs).

`--force` submits despite the dry-run and trace refusals. If you belong to more than
one allocation, it asks you to name one with `--account NAME`. All options are on
the [Commands](../reference/commands.md#run_reviewsh) page.

## Following the job

`run_review.sh` submits the review as a batch job and prints where its log is. You
can log out; the job keeps running, and it frees the compute node when it finishes.

The job may wait in the queue before it starts; `squeue -j <jobid>` shows `PENDING`
until then, and the log file appears when it starts. A review then takes anywhere
from 25 minutes to about three and a half hours, depending on how busy UVA's
service is. Follow it with the `tail -f` command the script prints. It is finished
when the log ends with
`Wrote per-model reports, keywords, and compliance_report_combined_...`.

Logs go to `~/review-logs/review-<proposal>-<jobid>.log`. `--mail` emails you when
the job ends or fails. Cancel a job with `scancel <jobid>`.

Then [read the report](report.md).

## Choosing the models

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
  Ollama and `qwen2.5:32b` installed once, from a login node, with
  `bash setup_rivanna.sh --pull-models` (about 43 GB into your home directory).
  `run_review.sh` starts `ollama serve` on the compute node for you, on the general
  `gpu` partition, because the UVA API refuses `bii-gpu`. Of the 58 minutes on
  2026-11-19, Kimi took 46 to score 16 criteria, `qwen2.5:32b` took 6 on an RTX
  A6000, and the synthesis took 6. The two models' totals are not on the same
  footing; see [Read the report](report.md#hybrid-reviews).
- **Ollama only** needs no UVA key, and the same one-time
  `bash setup_rivanna.sh --pull-models` as a hybrid run. If you run it interactively
  instead, any GPU partition works, including `bii-gpu` with `--gres=gpu:v100:1`.

Kimi's speed varies with load on UVA's service: one pass over the 16 IGoR criteria
took 46 minutes on 2026-11-19 and 10 minutes on 2026-11-30. At the slower pace, a
UVA-only run (four Kimi passes, two per slot, plus the synthesis) would take about
three and a half hours, which the 5-hour default limit in `run_review.sh` covers.
`--samples 1` halves the time and shows less of the spread between runs.

A UVA-only run waits on HTTP, so one core is enough. With local Ollama, 2 to 4 cores
is plenty for a GPU-resident model; more buys nothing. Setting up each backend is on
the [Models and backends](../reference/models.md) page.

The job loads `miniforge` and `texlive/2025`, starts `ollama serve` when the run
needs it (and stops it afterwards), and runs the review. If another Ollama already
answers on the node, which can happen on a shared GPU node, the job stops rather
than send the draft to a server that is not yours. Resubmit if that happens.

## Running interactively (tmux and ijob)

To watch a review in your terminal instead of a log file, run it yourself on a
compute node.

**Order matters: start tmux on the login node, then `ijob` inside it.** The other way
round, a dropped connection kills the job.

```bash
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
```

Step 4 is not optional in practice. `--dry-run` shows which section each criterion
matched and whether any was truncated, which is where config mistakes show up. After
step 6 you have paid for the whole run to find out.

A full run starts by pinging both models (the `--check-provider` check) and stops if
either fails. Model A reviews every criterion before model B makes any call, so
without this check a dead second backend would show up only after model A's whole
pass. A local model gets up to ten minutes to answer the ping, since that call is
what loads it into memory; a remote one gets one minute. `--dry-run` makes no model
calls and skips the check.

### Detaching and coming back

Detach with `Ctrl-b d` and log out; the run continues. Reattach with:

```bash
tmux attach -t review
```

The session lives on the login node where you started it, and
`login.hpc.virginia.edu` may put you on a different one when you reconnect. If
`tmux attach` finds no session, go to the node you noted in step 1. From your
laptop, `-J` is the reliable way, because a hop from one login node to another may
be refused without a forwarded key:

```bash
ssh -J login.hpc.virginia.edu udc-ba38-32c0   # the hostname from step 1
tmux attach -t review
```

To check without attaching, `tail ~/review-*.log` shows the progress messages, and
`squeue -u $USER` shows whether the job is still alive.
