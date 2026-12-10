#!/usr/bin/env bash
# setup_rivanna.sh: one-time setup of proposal-reviewer on UVA HPC (Rivanna/Afton).
#
# Run it from the cloned repo, on a login node:
#
#     cd ~/git/proposal-reviewer
#     bash setup_rivanna.sh                  # UVA RC GenAI only
#     bash setup_rivanna.sh --with-ollama    # also install Ollama for local models
#     bash setup_rivanna.sh --with-ollama --pull-models   # and download the models
#
# It installs into your home directory only (no root), and is safe to run again:
# each step checks first and skips what is already done.
#
#   1. Python: Rivanna's system python3 is 3.6, too old for the engine, so this
#      uses the `miniforge` module and installs PyYAML for it with pip --user.
#   2. pandoc 3.x into ~/.local/bin. The system pandoc (2.0.6) writes headings the
#      section parser cannot see.
#   3. ~/.local/bin ahead of /usr/bin in ~/.bashrc, so pandoc 3 is the one found.
#   4. .env from .env.example, mode 600, asking for the UVA API key if it is unset.
#   5. With --with-ollama: Ollama $OLLAMA_VERSION into ~/.local (1.3 GB download).
#   6. With --pull-models: gemma3:27b and qwen2.5:32b into ~/.ollama (about 41 GB).
#   7. Checks that this node can reach the UVA API.
#
# Then run reviews with run_review.sh, which loads the modules a review needs.

set -euo pipefail

PANDOC_VERSION=3.1.11
OLLAMA_VERSION=${OLLAMA_VERSION:-0.33.2}       # the version tested with this repo
PULL_MODELS=${PULL_MODELS:-"gemma3:27b qwen2.5:32b"}
PULL_PORT=11555                                 # a private port for the pull-only server

with_ollama=0; pull_models=0; check=1
for arg in "$@"; do
    case "$arg" in
        --with-ollama) with_ollama=1 ;;
        --pull-models) with_ollama=1; pull_models=1 ;;
        --no-check)    check=0 ;;
        -h|--help)     sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $arg (see --help)" >&2; exit 2 ;;
    esac
done

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL="$HOME/.local"
mkdir -p "$LOCAL/bin"
export PATH="$LOCAL/bin:$PATH"

step() { printf '\n==> %s\n' "$*"; }
ok()   { printf '    %s\n' "$*"; }
die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

[ -f "$REPO/proposal_reviewer.py" ] || die "Run this from the proposal-reviewer repo."
if ! type module >/dev/null 2>&1; then
    # Non-interactive shells may not have Lmod loaded yet.
    [ -f /etc/profile.d/modules.sh ] && . /etc/profile.d/modules.sh
    [ -f /usr/share/lmod/lmod/init/bash ] && . /usr/share/lmod/lmod/init/bash
fi
type module >/dev/null 2>&1 || die "No 'module' command. Is this a UVA HPC node?"

# ── 1. Python ───────────────────────────────────────────────────────
step "Python"
set +u; module load miniforge >/dev/null 2>&1 || die "'module load miniforge' failed."
set -u
PY=$(command -v python3)
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 7))' \
    || die "$PY is $("$PY" --version 2>&1); the engine needs 3.7 or later."
ok "$("$PY" --version) from the miniforge module"
if "$PY" -c 'import yaml' 2>/dev/null; then
    ok "PyYAML already installed"
else
    "$PY" -m pip install --user --quiet pyyaml
    ok "Installed PyYAML"
fi

# ── 2. pandoc ───────────────────────────────────────────────────────
step "pandoc"
if [ -x "$LOCAL/bin/pandoc" ] && "$LOCAL/bin/pandoc" --version | head -1 | grep -q '^pandoc 3\.'; then
    ok "$("$LOCAL/bin/pandoc" --version | head -1) already in ~/.local/bin"
else
    tmp=$(mktemp -d)
    curl -sSfL "https://github.com/jgm/pandoc/releases/download/$PANDOC_VERSION/pandoc-$PANDOC_VERSION-linux-amd64.tar.gz" \
        | tar xz -C "$tmp"
    cp "$tmp/pandoc-$PANDOC_VERSION/bin/pandoc" "$LOCAL/bin/"
    rm -rf "$tmp"
    ok "Installed pandoc $PANDOC_VERSION into ~/.local/bin"
fi

# ── 3. PATH ─────────────────────────────────────────────────────────
step "PATH"
if grep -qs '\.local/bin' "$HOME/.bashrc"; then
    ok "~/.bashrc already puts ~/.local/bin on PATH"
else
    printf '\n# proposal-reviewer: user-installed tools before /usr/bin\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$HOME/.bashrc"
    ok "Added ~/.local/bin to PATH in ~/.bashrc (takes effect in new shells)"
fi

# ── 4. .env and the UVA API key ─────────────────────────────────────
step "UVA API key (.env)"
ENV="$REPO/.env"
if [ ! -f "$ENV" ]; then
    cp "$REPO/.env.example" "$ENV"
    ok "Created .env from .env.example"
fi
chmod 600 "$ENV"
key_set() { grep -Eq '^UVARC_GenAI_API=.+' "$ENV"; }
if key_set; then
    ok "Key already set"
elif [ -t 0 ]; then
    echo "    Get a key: sign in at https://open-webui.rc.virginia.edu, click your"
    echo "    profile icon (top right), then Settings -> Account, then Show next to"
    echo "    API Keys. Paste it here (input is hidden),"
    read -rsp "    or press Enter to skip: " key; echo
    if [ -n "$key" ]; then
        # Python rather than sed, so a key containing / or & is written as is.
        KEY="$key" "$PY" - "$ENV" <<'PYEOF'
import os, sys
path, key = sys.argv[1], os.environ["KEY"].strip()
lines = open(path).read().splitlines()
lines = [f"UVARC_GenAI_API={key}" if l.startswith("UVARC_GenAI_API=") else l for l in lines]
if not any(l.startswith("UVARC_GenAI_API=") for l in lines):
    lines.append(f"UVARC_GenAI_API={key}")
open(path, "w").write("\n".join(lines) + "\n")
PYEOF
        unset key
        ok "Saved the key to .env"
    else
        ok "Skipped. Add it to .env later: UVARC_GenAI_API=<your key>"
    fi
else
    ok "Not set, and no terminal to ask on. Add it to .env: UVARC_GenAI_API=<your key>"
fi

# ── 5. Ollama ───────────────────────────────────────────────────────
if [ "$with_ollama" = 1 ]; then
    step "Ollama $OLLAMA_VERSION"
    have=""
    [ -x "$LOCAL/bin/ollama" ] && have=$("$LOCAL/bin/ollama" --version 2>&1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | tail -1 || true)
    if [ "$have" = "$OLLAMA_VERSION" ]; then
        ok "Ollama $have already in ~/.local"
    else
        [ -n "$have" ] && ok "Replacing Ollama $have"
        ok "Downloading about 1.3 GB; this takes a few minutes ..."
        curl -sSfL "https://github.com/ollama/ollama/releases/download/v$OLLAMA_VERSION/ollama-linux-amd64.tar.zst" \
            | zstd -dc | tar -x -C "$LOCAL"
        ok "Installed Ollama $OLLAMA_VERSION into ~/.local"
    fi
fi

# ── 6. Models ───────────────────────────────────────────────────────
if [ "$pull_models" = 1 ]; then
    step "Models: $PULL_MODELS"
    # A server is needed even to pull. This one listens on a private port and
    # only downloads; it is stopped as soon as the pulls finish.
    export OLLAMA_HOST="127.0.0.1:$PULL_PORT"
    log=$(mktemp)
    "$LOCAL/bin/ollama" serve >"$log" 2>&1 &
    server=$!
    trap 'kill $server 2>/dev/null || true; rm -f "$log"' EXIT
    for _ in $(seq 30); do
        "$LOCAL/bin/ollama" list >/dev/null 2>&1 && break
        sleep 1
    done
    "$LOCAL/bin/ollama" list >/dev/null 2>&1 || die "Ollama server did not start. Log: $(cat "$log")"
    for m in $PULL_MODELS; do
        if "$LOCAL/bin/ollama" list | awk 'NR>1 {print $1}' | grep -qx "$m"; then
            ok "$m already pulled"
        else
            ok "Pulling $m ..."
            "$LOCAL/bin/ollama" pull "$m"
        fi
    done
    kill "$server" 2>/dev/null || true
    unset OLLAMA_HOST
fi

# ── 7. Check ────────────────────────────────────────────────────────
if [ "$check" = 1 ] && key_set; then
    step "Checking that this node can reach the UVA API"
    if "$PY" "$REPO/proposal_reviewer.py" --config "$REPO/configs/uva-kimi-example.yaml" \
            --check-provider --models "uva:Kimi K2.5" "uva:Kimi K2.5"; then
        ok "UVA API reachable from $(hostname -s)"
    else
        ok "The UVA API refused this node. That is expected on bii-gpu and from"
        ok "laptops; reviews need a login node or a standard or gpu job."
    fi
fi

step "Done"
mode_flag=""; [ "$with_ollama" = 1 ] && mode_flag=" [--hybrid]"
cat <<EOF
    To run a review, from a login node:
        cd $REPO
        bash run_review.sh PROPOSAL CONFIG$mode_flag
    It submits the review as a batch job. Options: https://dads2busy.github.io/proposal-reviewer/reference/commands/

    To run one interactively instead (tmux and ijob), load these first:
        module load miniforge texlive/2025
EOF
