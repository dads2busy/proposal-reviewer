# Config keys

The engine (`proposal_reviewer.py`) knows nothing about any particular proposal.
Everything specific to a funding opportunity (criteria, point caps, section map,
keywords, model choices) lives in a YAML file under `configs/`, so reviewing a new
proposal means adding a config, not editing the engine.

See `configs/cdc-ip-26-0102.yaml` (section-targeted scoring) and
`configs/doe-genesis-16a.yaml` (whole-document scoring) for the two patterns, and
`configs/arpa-h-igor.yaml` for a proposal whose outline has no section numbers. The
full list of config keys, and a step-by-step for authoring a new config, follows
below. It is the same file (`.claude/rules/writing-configs.md`) that
`draft_config.py` sends to the model, so the model drafts against this schema.

Each criterion targets a numbered narrative section (e.g. `section: "1.2"`), several
sections (`sections: ["4.1", "4.2"]`, scored on each batch of sections and
averaged), or the whole
document (`section: "*"`). If the draft's headings are not numbered, map them to IDs
with `heading_patterns` rather than falling back to `"*"`:

```text
heading_patterns:
  - {pattern: '^TA1\.\s[A-Z][a-z]', id: "4.1"}
```

Section text is capped per criterion at `max_section_chars` (default 14000) to stay
inside the context window that `num_ctx` sets (default 16384 tokens). Raise the two
together. `--dry-run` flags any section that would be cut and warns when the cap
exceeds what the window can hold. Section subtotals roll up via `section_groups` and
`section_totals`. The `keywords` list is a deterministic regex scan for exact,
checkable requirements that models sometimes miss (specific platforms, named hubs,
required attachments).

--8<-- ".claude/rules/writing-configs.md:7"
