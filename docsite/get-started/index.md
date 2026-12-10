# Get started

You need three things before your first review:

- a UVA Research Computing account, so that you can log in to Rivanna;
- membership in an allocation, which the allocation's owner (usually your PI) adds
  you to. Run `allocations` on Rivanna to see yours;
- access to UVA's RC GenAI service, which gives you the API key in step 1.

The default review uses UVA's Kimi model only and needs no GPU. Reviews run on
Rivanna because the UVA API answers only from some of its nodes, not from a laptop
(see
[UVA RC GenAI access](../reference/uva-access.md)).

## 1. Get a UVA API key

1. Go to [open-webui.rc.virginia.edu](https://open-webui.rc.virginia.edu) and sign
   in with your computing ID and Eservices password, then Duo.
2. Click your profile icon (top right), then **Settings**, then **Account**.
3. Click **Show** next to **API Keys**. Copy the key shown, or create a new one.

The service is for UVA research and requires an active Research Computing account;
see the [RC GenAI user guide](https://www.rc.virginia.edu/userinfo/rcgenai-userguide/)
for eligibility and data rules. The key is tied to your computing ID, so do not share
it or commit it. If it leaks, create a new one on the same page.

## 2. Install (once)

Log in to Rivanna (`ssh <computing-id>@login.hpc.virginia.edu`) and run:

```bash
git clone https://github.com/dads2busy/proposal-reviewer.git ~/git/proposal-reviewer
cd ~/git/proposal-reviewer
bash setup_rivanna.sh
```

Paste your key when asked. The script installs everything into your home directory
and finishes by checking that it can reach the UVA API.

To update later, run `git pull` in `~/git/proposal-reviewer`.

## What setup_rivanna.sh does

```bash
bash setup_rivanna.sh                # UVA RC GenAI only
bash setup_rivanna.sh --with-ollama  # also install Ollama
bash setup_rivanna.sh --pull-models  # also install Ollama and pull its two models (~43 GB)
```

Each step checks first and skips what is already done, so it is safe to run again,
for example to add Ollama later. It:

1. Installs PyYAML for the `miniforge` module's Python. Rivanna's system `python3`
   is 3.6, which is too old for the engine. `run_review.sh` loads `miniforge` for
   you; run `module load miniforge` yourself before `draft_config.py`,
   `merge_proposal.py` or an interactive review.
2. Installs pandoc 3.1.11 into `~/.local/bin`. The system pandoc (2.0.6) is too old
   for two reasons: it writes setext headings the section parser cannot see, and
   its LaTeX output no longer compiles under TeX Live 2025.
3. Puts `~/.local/bin` ahead of `/usr/bin` in `~/.bashrc`, or you silently get
   pandoc 2.0.6 back.
4. Creates `.env` (mode 600) and asks for your UVA API key. To add the key later,
   put `UVARC_GenAI_API=<key>` in `.env`.
5. With `--with-ollama` or `--pull-models`, installs Ollama 0.33.2 into `~/.local`.
   `--pull-models` also downloads `gemma3:27b` (17 GB) and `qwen2.5:32b` (24 GB) into
   `~/.ollama`. You need these only for a hybrid or Ollama-only review (see
   [Choosing the models](../guide/run.md#choosing-the-models)).
6. Checks that the node can reach the UVA API.

## Next

[Practice on a fictional proposal](../practice/index.md) before you use a real draft.
It runs the same steps as a real review, and each practice kit has an answer key.
