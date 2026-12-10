#!/usr/bin/env bash
# run_review.sh: submit a proposal review to Slurm as a batch job.
#
#     bash run_review.sh PROPOSAL CONFIG [options]
#     bash run_review.sh NARRATIVE ATTACHMENT... CONFIG [options]
#
# With several proposal files, the first is the narrative and the rest are its
# attachments: merge_proposal.py merges them into NARRATIVE_merged.md (beside the
# narrative, or in --outdir), and that file is checked and reviewed.
#
# Run it on a login node. It checks the config against the proposal (a dry run),
# checks that the backends are usable, then submits the review with sbatch and
# tells you where the log is. The job keeps running after you log out, and frees
# the node when the review finishes. No tmux or ijob is needed.
#
# Models (pick one; UVA only is the default):
#     --uva       Kimi twice on UVA RC GenAI. No GPU. Partition: standard.
#     --hybrid    Kimi plus local qwen2.5:32b. Partition: gpu.
#     --ollama    local gemma3:27b and qwen2.5:32b. No UVA key. Partition: gpu.
# Hybrid and Ollama-only runs need `bash setup_rivanna.sh --pull-models` once.
#
# Options:
#     --account NAME   Slurm allocation (default: yours, if you have only one)
#     --time H:MM:SS   time limit (default 5:00:00)
#     --samples N      times each model scores each criterion (default 2; 1 is
#                      about twice as fast but shows less of the run-to-run spread)
#     --outdir DIR     write the reports here instead of beside the proposal
#     --mail           email you when the job ends or fails
#     --force          submit even if the dry run finds a criterion with no section
#
# The reports are written beside the proposal (or in --outdir) when the job ends.

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOGDIR="$HOME/review-logs"
KIMI="uva:Kimi K2.5"

die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
step() { printf '\n==> %s\n' "$*"; }
usage() { sed -n '2,32p' "$0" | sed 's/^# \{0,1\}//'; }

mode=uva; account=""; time_limit="5:00:00"; outdir=""; samples=""; mail=0; force=0; pos=()
while [ $# -gt 0 ]; do
    case "$1" in
        --uva)     mode=uva ;;
        --hybrid)  mode=hybrid ;;
        --ollama)  mode=ollama ;;
        --account) account="${2:?--account needs a name}"; shift ;;
        --time)    time_limit="${2:?--time needs H:MM:SS}"; shift ;;
        --outdir)  outdir="${2:?--outdir needs a directory}"; shift ;;
        --samples) samples="${2:?--samples needs a number}"; shift
                   [[ "$samples" =~ ^[1-9][0-9]*$ ]] || die "--samples needs a whole number of at least 1" ;;
        --mail)    mail=1 ;;
        --force)   force=1 ;;
        -h|--help) usage; exit 0 ;;
        -*)        die "Unknown option: $1 (see --help)" ;;
        *)         pos+=("$1") ;;
    esac
    shift
done
[ ${#pos[@]} -ge 2 ] || { usage; exit 2; }

# Absolute paths: the job starts in the repo, not where you ran this.
abspath() { (cd "$(dirname "$1")" && printf '%s/%s\n' "$(pwd)" "$(basename "$1")"); }
nfiles=$(( ${#pos[@]} - 1 ))
files=()
for f in "${pos[@]:0:$nfiles}"; do
    [ -f "$f" ] || die "Proposal file not found: $f"
    files+=("$(abspath "$f")")
done
[ -f "${pos[$nfiles]}" ] || die "Config not found: ${pos[$nfiles]}"
proposal=${files[0]}
config=$(abspath "${pos[$nfiles]}")
if [ -n "$outdir" ]; then
    mkdir -p "$outdir" || die "Cannot create --outdir $outdir"
    outdir=$(cd "$outdir" && pwd)
fi

case "$mode" in
    uva)    models=("$KIMI" "$KIMI")
            slurm=(--partition=standard --cpus-per-task=1) ;;
    hybrid) models=("$KIMI" "qwen2.5:32b")
            slurm=(--partition=gpu --gres=gpu:1 --cpus-per-task=4) ;;
    ollama) models=("gemma3:27b" "qwen2.5:32b")
            slurm=(--partition=gpu --gres=gpu:1 --cpus-per-task=4) ;;
esac

# ── environment ─────────────────────────────────────────────────────
if ! type module >/dev/null 2>&1; then
    [ -f /etc/profile.d/modules.sh ] && . /etc/profile.d/modules.sh
    [ -f /usr/share/lmod/lmod/init/bash ] && . /usr/share/lmod/lmod/init/bash
fi
type module >/dev/null 2>&1 || die "No 'module' command. Run this on a UVA HPC login node."
command -v sbatch >/dev/null || die "No sbatch. Run this on a UVA HPC login node."
set +u; module load miniforge >/dev/null 2>&1 || die "'module load miniforge' failed."; set -u
export PATH="$HOME/.local/bin:$PATH"
python3 -c 'import yaml' 2>/dev/null || die "PyYAML is missing. Run: bash setup_rivanna.sh"

# ── several files: merge them ───────────────────────────────────────
if [ "$nfiles" -gt 1 ]; then
    first=$(basename "${files[0]}")
    proposal="${outdir:-$(dirname "${files[0]}")}/${first%.*}_merged.md"
    step "Merging $nfiles proposal files into $proposal"
    python3 "$REPO/merge_proposal.py" "${files[@]}" --out "$proposal" --config "$config" \
        || die "Merging the proposal files failed (see above)."
fi

# ── account ─────────────────────────────────────────────────────────
if [ -z "$account" ]; then
    mapfile -t accts < <(allocations 2>/dev/null | awk '/^-+/ {t=1; next} t && NF==0 {exit} t {print $1}')
    case ${#accts[@]} in
        0) die "Could not read your allocations. Pass --account NAME." ;;
        1) account=${accts[0]} ;;
        *) die "You have several allocations (${accts[*]}). Pass --account NAME." ;;
    esac
fi

# ── checks before submitting ────────────────────────────────────────
if [ "$mode" != ollama ]; then
    # Without a `uva` provider in the config, "uva:Kimi K2.5" would be taken for
    # the name of an Ollama model, and the run would fail with a misleading error.
    rc=0; python3 "$REPO/config_loader.py" --has-provider uva "$config" || rc=$?
    [ "$rc" -ne 2 ] || die "Could not read the config (see above)."
    [ "$rc" -eq 0 ] || die "This config does not declare the UVA provider (directly or in its base).
       Copy the providers: block from configs/uva-kimi-example.yaml into it, or use --ollama."
fi

step "Dry run: does every criterion find its section?"
samples_arg=(); [ -n "$samples" ] && samples_arg=(--samples "$samples")
report=$(python3 "$REPO/proposal_reviewer.py" "$proposal" --config "$config" \
    ${samples_arg[@]+"${samples_arg[@]}"} --dry-run) \
    || die "The dry run failed (output above)."
printf '%s\n' "$report"
if printf '%s\n' "$report" | grep -Eq '^ *[^ ]+ +NO +'; then
    if [ "$force" = 1 ]; then
        echo "    Some criteria found no section; they will score 0. Submitting anyway (--force)."
    else
        die "Some criteria found no section (\`NO\` above) and would score 0. Fix the
       config (see https://dads2busy.github.io/proposal-reviewer/guide/config/), or pass --force."
    fi
fi
# A truncated criterion is scored on the start of its section only, and a whole-
# document criterion on the opening pages: the review would look complete but judge
# part of the proposal.
if printf '%s\n' "$report" | grep -q 'TRUNCATED'; then
    if [ "$force" = 1 ]; then
        echo "    Some criteria are truncated; they will be scored on part of their text. Submitting anyway (--force)."
    else
        die "Some criteria are truncated (\`TRUNCATED\` above): the models would see only
       the start of their text. Map each to a smaller section, raise max_section_chars
       and num_ctx together, or run draft_config.py --revise, which maps a
       whole-document criterion to the sections it covers with \`sections\`.
       Or pass --force."
    fi
fi

# Exit 1 means some criteria are unverified (names on stdout); 2 means an error.
rc=0; unverified=$(python3 "$REPO/config_loader.py" --unverified "$config") || rc=$?
if [ "$rc" -eq 2 ]; then
    die "Could not read the config (see above)."
fi
if [ -n "$unverified" ]; then
    echo "    Unverified:"
    printf '%s\n' "$unverified" | sed 's/^/      /'
    if [ "$force" = 1 ]; then
        echo "    These items need a person's check (trace: unverified or a dropped base criterion). Submitting anyway (--force)."
    else
        die "These items need a person's check: criteria that failed the trace check
       (\`trace: unverified\`) and base criteria the draft dropped (\`unverified_drops\`).
       Check each against the solicitation, then remove the mark or the id, or pass --force."
    fi
fi

if [ "$mode" != ollama ]; then
    step "Checking the UVA API"
    python3 "$REPO/proposal_reviewer.py" --config "$config" --check-provider \
        --models "$KIMI" "$KIMI" \
        || die "The UVA API check failed. If the key is missing, run: bash setup_rivanna.sh"
fi

if [ "$mode" != uva ]; then
    step "Checking Ollama and its models"
    [ -x "$HOME/.local/bin/ollama" ] || die "Ollama is not installed. Run: bash setup_rivanna.sh --pull-models"
    lib="$HOME/.ollama/models/manifests/registry.ollama.ai/library"
    for m in "${models[@]}"; do
        [ "$m" = "$KIMI" ] && continue
        [ -f "$lib/${m%%:*}/${m#*:}" ] \
            || die "Model $m is not pulled. Run: bash setup_rivanna.sh --pull-models"
        echo "    $m is pulled"
    done
fi

# ── submit ──────────────────────────────────────────────────────────
mkdir -p "$LOGDIR"
name="review-$(basename "${proposal%.*}" | tr -c 'A-Za-z0-9_.\n-' '_' | cut -c1-40)"
extra=()
[ "$mail" = 1 ] && extra+=(--mail-type=END,FAIL --mail-user="$USER@virginia.edu")
needs_ollama=0; [ "$mode" != uva ] && needs_ollama=1
q() { printf '%q ' "$@"; }
outdir_arg=""; [ -n "$outdir" ] && outdir_arg="--outdir $(q "$outdir")"
job_samples=""; [ -n "$samples" ] && job_samples="--samples $samples"

step "Submitting ($mode, account $account, time limit $time_limit)"
jobid=$(sbatch --parsable --job-name="$name" --account="$account" --time="$time_limit" \
    --output="$LOGDIR/%x-%j.log" "${slurm[@]}" ${extra[@]+"${extra[@]}"} <<EOF
#!/bin/bash
set -uo pipefail
echo "Review started on \$(hostname -s) at \$(date)"
module load miniforge texlive/2025
export PATH="\$HOME/.local/bin:\$PATH"
cd $(q "$REPO")

if [ $needs_ollama = 1 ]; then
    # The engine talks to Ollama on this node's port 11434. If something already
    # answers there, it is not ours (another job on a shared node), so stop
    # rather than send the draft to it.
    if curl -s --max-time 3 http://127.0.0.1:11434/api/version >/dev/null; then
        echo "ERROR: another Ollama is already running on this node. Resubmit."
        exit 1
    fi
    ollama serve > "/tmp/ollama-\$USER-\$SLURM_JOB_ID.log" 2>&1 &
    server=\$!
    trap 'kill \$server 2>/dev/null' EXIT
    for _ in \$(seq 60); do
        curl -s --max-time 2 http://127.0.0.1:11434/api/version >/dev/null && break
        sleep 1
    done
fi

python3 proposal_reviewer.py $(q "$proposal") --config $(q "$config") --models $(q "${models[@]}") $outdir_arg $job_samples
status=\$?
echo "Review ended at \$(date) with exit status \$status"
exit \$status
EOF
) || die "sbatch refused the job (message above)."
jobid=${jobid%%;*}

log="$LOGDIR/$name-$jobid.log"
where=${outdir:-$(dirname "$proposal")}
cat <<EOF

==> Submitted job $jobid

    Follow progress:   tail -f $log
    Job status:        squeue -j $jobid
    Cancel it:         scancel $jobid

    You can log out; the job keeps running. When the log ends with
    "Wrote per-model reports, keywords, and compliance_report_combined_...",
    the reports are in $where
EOF
