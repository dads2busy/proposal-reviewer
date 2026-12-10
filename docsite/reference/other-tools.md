# Other tools

`page_reducer.py` suggests cuts for a proposal that is over its page limit. It sends
a `.docx` to a local Ollama model and writes a copy with suggested deletions struck
through and rewrites in red, to accept or reject in Word. It needs `python-docx`
(`pip install python-docx`) and runs on local Ollama only:

```text
python page_reducer.py PROPOSAL.docx --model qwen3.6:27b --target-reduction 0.20
```

## Development

The engine depends only on the Python standard library and PyYAML. The tests use
`unittest` and fake transports, so they make no network calls:

```text
python -m unittest discover -s tests
```

To test drafting against a solicitation that one of the three example configs was
written for, leave that example out, or the model returns it nearly unchanged:

```text
python draft_config.py APPENDIX_A.pdf APPENDIX_C.pdf --out /tmp/igor.yaml \
    --exclude-example arpa-h-igor.yaml --proposal DRAFT.docx
```

Project conventions for working on the engine are in `CLAUDE.md`.

## This site

The pages are in `docsite/`, with `mkdocs.yml` at the top of the repository. Some
pages include files that live elsewhere in the repository (the practice kits, the
real IGoR example, the drafting prompt and the config schema), so edit those files,
not the page that includes them. To preview the site:

```text
python -m venv ~/docs-venv
~/docs-venv/bin/pip install -r docsite/requirements.txt
~/docs-venv/bin/mkdocs serve
```

Every push to `main` that changes these files rebuilds the site with
`mkdocs build --strict`, which fails on a broken link, and publishes it.
