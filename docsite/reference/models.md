# Models and backends

Which models to use for a review, and what each choice costs, is under
[Choosing the models](../guide/run.md#choosing-the-models). This page covers how
each backend is declared, installed and run.

## Model names and providers

A model name may carry a provider prefix. A bare name means local Ollama, so older
configs need no changes:

```text
models: ["gemma3:27b", "qwen2.5:32b"]            # both local Ollama
models: ["uva:Kimi K2.5", "ollama:qwen2.5:32b"]  # hybrid
models: ["uva:Kimi K2.5", "uva:Kimi K2.5"]       # UVA only
```

"Local" means the machine running the review: your laptop, or an HPC GPU node with
`ollama serve` running. Ollama is called on its native `/api/chat` endpoint, so the
config's `num_ctx` takes effect, and its thread count is capped to the cores the job
holds.

Other providers are declared in the config and take their key from the environment,
never from the file:

```text
providers:
  uva:
    kind: openai
    base_url: https://open-webui.rc.virginia.edu/api/
    api_key_env: UVARC_GenAI_API
```

`.env` is gitignored, and the engine tightens it to mode 600 when it reads it. A
literal `api_key:` in a config is rejected. See `configs/uva-kimi-example.yaml` for a
complete UVA example.

An Ollama on another machine can be declared the same way, with `kind: ollama` and
a `base_url` such as `http://<gpu-node>:11434/api/`. That server must be started
with `OLLAMA_HOST=0.0.0.0:11434` to accept outside connections, which also opens it
to anyone on the cluster network while it runs. We have not yet run a review this
way.

## Local Ollama on HPC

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

## PDF output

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

## Running on your own Mac

The engine runs the same way on a Mac with a local Ollama:

```text
brew install ollama pandoc poppler  # poppler provides pdftotext
pip install pyyaml
ollama pull gemma3:27b              # two DIFFERENT families; both ~27-32B models
ollama pull qwen2.5:32b             # run comfortably on a 64 GB machine
# PDF rendering needs a Unicode-capable engine, one of:
pip install weasyprint              # or a TeX with xelatex (brew install --cask mactex-no-gui)
```

This requires Ollama 0.19 or later (MLX backend on Apple Silicon). The UVA backend
does not work from a laptop, even on the VPN; see
[UVA RC GenAI access](uva-access.md).
