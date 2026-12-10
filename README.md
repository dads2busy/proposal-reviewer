# proposal-reviewer

Scores a grant proposal against the funding opportunity's rubric and writes a report
of strengths, gaps and recommended fixes. Two models score every criterion, a keyword
scan checks for required phrases, and the results are merged into one report
(`.md`, `.html`, `.pdf`).

The models run on UVA's RC GenAI service, on a local [Ollama](https://ollama.com), or
one on each, so a draft never reaches a commercial provider. Reviewing a draft costs
nothing, so you can review it again after every revision.

**The manual is at [aaron.policy-analytics.net/proposal-reviewer](https://aaron.policy-analytics.net/proposal-reviewer/).**
It covers getting access, the practice proposals, making a config, running a review,
reading the report, and every command and option.

## Quick start (UVA HPC)

You need a UVA Research Computing account, membership in an allocation, and an API
key from UVA's RC GenAI service
([how to get one](https://aaron.policy-analytics.net/proposal-reviewer/get-started/)).
On a Rivanna login node:

```bash
# Install (once); paste your API key when asked
git clone https://github.com/dads2busy/proposal-reviewer.git ~/git/proposal-reviewer
cd ~/git/proposal-reviewer
bash setup_rivanna.sh

# Practice on a fictional proposal, then compare with the kit's answer key
bash run_review.sh examples/igor-practice/proposal.md configs/arpa-h-igor.yaml \
    --outdir ~/reviews/practice

# Draft a config from your solicitation and dry-run it against your proposal
module load miniforge
python draft_config.py SOLICITATION.pdf --out configs/<short-name>.yaml \
    --proposal PROPOSAL.docx

# Review your proposal (list attachments after the narrative to merge them)
bash run_review.sh PROPOSAL.docx configs/<short-name>.yaml
```

Read the drafted config's notes against the solicitation before the review; the
manual's [Make a config](https://aaron.policy-analytics.net/proposal-reviewer/guide/config/)
page says what to check. The practice kits are in [`examples/`](examples/).

## Development

The engine depends only on the Python standard library and PyYAML. The tests make no
network calls:

```bash
python -m unittest discover -s tests
```

Project conventions are in `CLAUDE.md`. The manual's pages are in `docsite/`; see
[Other tools](https://aaron.policy-analytics.net/proposal-reviewer/reference/other-tools/)
for building it.
