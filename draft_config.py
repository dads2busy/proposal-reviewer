#!/usr/bin/env python3
"""
draft_config.py: have a model draft a reviewer config from a solicitation.

Sends the solicitation, the three example configs, the config schema
(.claude/rules/writing-configs.md) and the prompt in docs/new-config-prompt.md to
a model, checks the YAML it returns, and writes it under configs/. A second mode
revises the section mapping of an existing config from a dry run against the draft.

The model defaults to UVA's RC GenAI service, so like a review this must run on an
HPC node the UVA API accepts. A local Ollama model works too (--model qwen2.5:32b).
No commercial provider is ever called.

Usage:
    # Draft a config from the solicitation (several files are fine, e.g. a
    # program description and a separate evaluation-criteria appendix)
    python draft_config.py SOLICITATION.pdf [MORE.pdf ...] --out configs/new-opportunity.yaml

    # Same, then dry-run it against the proposal draft
    python draft_config.py SOLICITATION.pdf --out configs/new-opportunity.yaml \\
        --proposal DRAFT.docx

    # Fix the section mapping of an existing config from a dry run
    python draft_config.py --revise configs/new-opportunity.yaml --proposal DRAFT.docx

    # Send only part of a long PDF solicitation
    python draft_config.py SOLICITATION.pdf --pages 30-48 --out configs/new.yaml

If the solicitation is from a sponsor with a base config under configs/agencies/,
the sponsor is detected and the model writes a config that extends the base, giving
only what this solicitation adds, changes or drops. --base NAME picks a base
(for example nsf), and --no-base drafts a full config. Either way every criterion
carries a verbatim `source` quote, which is checked against the solicitation text;
a criterion that fails is marked `trace: unverified`. After a run, read the
`check:` lines and the notes' "Trace check failures" and "Weights we chose"
sections, plus the table of changed criteria.

The model's notes (a table tracing each criterion to the solicitation, and anything
it was unsure of) go to <out>.notes.md beside the config. Read them, and check every
criterion and point value against the solicitation before running a review.
"""

import argparse, contextlib, copy, io, re, shlex, shutil, subprocess, sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Missing dependency: pyyaml.  Install with:  pip install pyyaml")

import config_loader
import providers
import requirements
import trace_check
from providers import ProviderError
from proposal_reviewer import (DEFAULT_MAX_SECTION_CHARS, DEFAULT_NUM_CTX,
                               _toc_link, cut_at_stop_marker, dry_run, extract_text,
                               criterion_sections, get_body, parse_sections,
                               resolve_group)

UNGROUPED = "Ungrouped"

REPO = Path(__file__).resolve().parent
PROMPT_DOC = REPO / "docs" / "new-config-prompt.md"
SCHEMA_DOC = REPO / ".claude" / "rules" / "writing-configs.md"
EXAMPLES = [REPO / "configs" / n for n in
            ("cdc-ip-26-0102.yaml", "arpa-h-igor.yaml", "doe-genesis-16a.yaml")]
DEFAULT_MODEL = "uva:Kimi K2.5"

# About 75k tokens. Kimi K2.5 takes far more, but a solicitation this long is
# mostly boilerplate, and --pages is the better answer than a bigger cap.
MAX_SOLICITATION_CHARS = 300_000
MAX_ATTEMPTS = 2           # one retry, carrying the problems found, on an unusable reply
CALL_TIMEOUT = 1200        # the reply is a full config, often 20k+ characters
MAX_HEADING_LINES = 400
DRYRUN_PLACEHOLDER = "[paste dry-run output here]"

# CDC's list. An LLM working from the examples tends to copy it into every new
# config, and the review then recommends attachments nobody asked for.
# Attachments a solicitation asks for only in some cases. Listed as required,
# they make the review tell every applicant to add them.
_CONDITIONAL = re.compile(r"\b(if applicable|if appropriate|as appropriate|"
                          r"if needed|as needed|when applicable|where applicable|"
                          r"optional|for certain)\b", re.I)

# Words that mark a keyword as something a proposal must NOT contain. The scan
# reports a pattern it does not find as a gap, so such a keyword would flag
# every compliant proposal and could recommend adding the prohibited thing.
_PROHIBITION = re.compile(r"\b(prohibit\w*|not allowed|disallowed|not permitted|"
                          r"forbidden|noncompliant|non-compliant|must not|"
                          r"may not|violation)\b", re.I)

CDC_REQUIRED = {"data management plan", "letter of support", "letters of support",
                "organizational chart", "org chart"}

SYSTEM = ("You write YAML configuration files for a grant-proposal compliance "
          "reviewer. Follow the schema and the instructions you are given. Base the "
          "rubric only on the solicitation.")


# One row per sponsor with a base under configs/agencies/. `propose` is searched in
# the first 20000 characters, `confirm` in the whole text; a base is used only when
# exactly one row passes both. Rows are added together with their base file.
SPONSORS = [
    {"base": "agencies/nsf.yaml",
     "propose": r"Program Solicitation\s+NSF\s*\d{2}-\d{3}|National Science Foundation",
     "confirm": r"National Science Board.{0,3}approved merit review criteria"
                r"|PAPPG Chapter II\.[A-D]\.2\.d\(i\)",
     "label": "NSF"},
    {"base": "agencies/nih-research.yaml",
     # NOFO numbers or the agency name propose it. Confirm needs both the factor
     # wording of the Simplified Review Framework and an R-series research activity
     # code, so K, F, T and P announcements, and R01 NOFOs still on the pre-2025
     # criteria, are not claimed.
     "propose": r"\b(?:PA|PAR|RFA)-(?:[A-Z]{2}-)?\d{2}-\d{3}\b|National Institutes of Health",
     "confirm": r"(?s)(?=.*Importance of the Research)"
                r"(?=.*Activity Code\s+(?:R01|R03|R15|R16|R21|R33|R34|R36|R61|RF1"
                r"|RC[124]|RL[12])\b)",
     "label": "NIH"},
    {"base": "agencies/doe-science.yaml",
     # DE-FOA numbers or the department name propose it. Confirm needs the Office of
     # Science, the merit review citation "10 CFR 605.10 (d)", and the name of the
     # rule's second criterion, which Office of Science NOFOs print in their list of
     # criteria. The Genesis Mission RFA (DE-FOA-0003612) names the Office of Science
     # and cites 605.10(d) too, but lists criteria of its own instead, so the
     # criterion name is what keeps it from being claimed.
     "propose": r"\bDE-FOA-\d{7}\b|Department of Energy",
     "confirm": r"(?s)(?=.*Office of Science)"
                r"(?=.*10\s*C\.?F\.?R\.?\s*(?:§\s*)?605\.10\s*\(d\))"
                r"(?=.*Appropriateness\s+of\s+the\s+Proposed\s+Method\s+or\s+Approach)",
     "label": "DOE Office of Science"},
    {"base": "agencies/dod-cdmrp.yaml",
     # HT9425 funding opportunity numbers (written with or without dashes) or the
     # program office name propose it. Confirm needs CDMRP and the "Peer Review
     # Criteria" heading that its announcements carry, so other Defense Health Agency
     # announcements (HT9425 BAAs, the Military Health System Research Program) and
     # other DoD research offices are not claimed.
     "propose": r"\bHT9425-?\d{2}-?[A-Z0-9]|Congressionally Directed Medical Research Programs",
     "confirm": r"(?s)(?=.*\bCDMRP\b)(?=.*Peer Review Criteria)",
     "label": "DoD CDMRP"},
    {"base": "agencies/arpa-h.yaml",
     # ISO numbers (ARPA-H-SOL-26-144) or the agency's name propose it; IGoR's
     # Appendix A carries only "ARPA-H" in its opening pages. Confirm needs the
     # capabilities criterion and the ranking sentence that every ISO read carries,
     # together with "ARPA-H", since DARPA BAAs use the same criterion names.
     "propose": r"ARPA-H-SOL-\d|Advanced Research Projects Agency for Health|\bARPA-H\b",
     "confirm": r"(?s)(?=.*Proposer.s Capabilities and/or Related Experience)"
                r"(?=.*descending\s+order\s+of\s+importance)(?=.*\bARPA-H\b)",
     "label": "ARPA-H"},
    {"base": "agencies/gates.yaml",
     # The foundation's name proposes it. Confirm needs the Grand Challenges program
     # and the "Rules & Guidelines" document that each call carries, with the
     # foundation named, so a federal solicitation that lists the Gates Foundation as
     # a partner is not claimed.
     "propose": r"Gates Foundation",
     "confirm": r"(?s)(?=.*Gates Foundation)(?=.*Grand Challenges)"
                r"(?=.*Rules (?:&|and) Guidelines)",
     "label": "Gates Foundation"},
    {"base": "agencies/simons.yaml",
     # The foundation's name proposes it. Confirm needs the "Request for Applications"
     # title and the Simons Award Manager that its RFAs name (one RFA misspells it
     # "Simon"), so a federal solicitation that mentions a Simons Foundation program
     # is not claimed.
     "propose": r"Simons Foundation",
     "confirm": r"(?s)(?=.*Requests? for Applications)(?=.*Simons? Award Manager)",
     "label": "Simons Foundation"},
    {"base": "agencies/sloan.yaml",
     # The foundation's full name proposes it. Confirm needs the title of its proposal
     # guidelines and the "Proposal Narrative" element they require, so a federal
     # solicitation that names the foundation as a possible co-funder, and the
     # foundation's program pages, are not claimed.
     "propose": r"Alfred P\. Sloan Foundation",
     "confirm": r"(?s)(?=.*Grant (?:Application|Proposal) Guidelines)"
                r"(?=.*Proposal Narrative)",
     "label": "Alfred P. Sloan Foundation"},
    {"base": "agencies/rwjf.yaml",
     # The foundation's name or "RWJF" proposes it (its call pages use the acronym).
     # Confirm needs the foundation named again, the "Call for Proposals" title and
     # the "Eligibility & Selection Criteria" section its calls carry, so a federal
     # solicitation that cites an RWJF call is not claimed.
     "propose": r"Robert Wood Johnson Foundation|\bRWJF\b",
     "confirm": r"(?s)(?=.*(?:Robert Wood Johnson Foundation|\bRWJF\b))"
                r"(?=.*Call for Proposals)(?=.*Eligibility (?:&|and) Selection Criteria)",
     "label": "Robert Wood Johnson Foundation"},
]
PROPOSE_CHARS = 20000


def detect_sponsor(text, sponsors=None):
    """(base, reason): the base to extend, or None with the reason why not."""
    sponsors = SPONSORS if sponsors is None else sponsors
    head = text[:PROPOSE_CHARS]
    proposed = [r for r in sponsors if re.search(r["propose"], head, re.I)]
    if not proposed:
        return None, "no sponsor pattern matched the start of the solicitation"
    passed = [r for r in proposed if re.search(r["confirm"], text, re.I)]
    if not passed:
        names = ", ".join(r["label"] for r in proposed)
        verb = "was" if len(proposed) == 1 else "were"
        return None, f"{names} matched the start but {verb} not confirmed in the text"
    if len(passed) > 1:
        names = ", ".join(r["label"] for r in passed)
        return None, f"more than one sponsor matched: {names}"
    return passed[0]["base"], f"detected {passed[0]['label']}"


class DraftError(Exception):
    """The model's reply could not be turned into a usable config."""


# ── prompt text ─────────────────────────────────────────────────────
# Funding opportunity numbers, one pattern per sponsor format. Drafting looks for
# them at the start of the solicitation, searches configs/ for a config that names
# the same one, and writes them into the new config's first line so a later draft
# finds it. Numbers are compared without dashes or spaces, since CDMRP writes
# HT9425-26-PRMRP-DA and HT942526PRMRPDA for the same announcement. "NSF 24-1" (the
# PAPPG) has a one-digit suffix and is not matched.
SOLICITATION_NUMBER = re.compile(
    r"\bDE-FOA-\d{7}\b"                                    # DOE
    r"|\bNSF\s?\d{2}-\d{3}\b"                               # NSF
    r"|\b(?:PAR|PAS|PA|RFA)-(?:[A-Z]{2}-)?\d{2}-\d{3}\b"     # NIH
    r"|\bHT9425-?\d{2}-?[A-Z0-9]+(?:-[A-Z0-9]+)*"           # DoD CDMRP
    r"|\bCDC-RFA-[A-Z]{2}-\d{2}-\d{4}\b")                  # CDC
SOLICITATION_LINE = "# Solicitation: "


def _canonical_number(number):
    return re.sub(r"[^A-Z0-9]", "", number.upper())


def solicitation_numbers(text):
    """The funding opportunity numbers in `text`, in order, each listed once."""
    seen, found = set(), []
    for m in SOLICITATION_NUMBER.finditer(text):
        key = _canonical_number(m.group(0))
        if key not in seen:
            seen.add(key)
            found.append(m.group(0))
    return found


def configs_naming(numbers, configs_dir):
    """Configs under `configs_dir` that name any of `numbers`, anywhere in the file.
    The sponsor bases under agencies/ are skipped: they name no solicitation."""
    wanted = {_canonical_number(n) for n in numbers}
    if not wanted:
        return []
    found = []
    for path in sorted(Path(configs_dir).rglob("*.yaml")):
        if "agencies" in path.relative_to(configs_dir).parts:
            continue
        try:
            text = path.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        if wanted & {_canonical_number(n) for n in solicitation_numbers(text)}:
            found.append(path)
    return found


def solicitation_line(numbers):
    return SOLICITATION_LINE + ", ".join(numbers) + "\n" if numbers else ""


def carry_solicitation_line(old_text, new_text):
    """A revised config keeps the old one's solicitation line: the model's reply
    is new YAML and usually leaves comments out."""
    line = next((l for l in old_text.splitlines() if l.startswith(SOLICITATION_LINE)), None)
    if line is None or line in new_text.splitlines():
        return new_text
    return line + "\n" + new_text


def load_prompts(doc_text):
    """(draft_prompt, revise_prompt, extend_prompt) from docs/new-config-prompt.md.

    The doc is the one copy of the prompts, shared by people pasting them into a
    chat and by this script. Each prompt sits between a pair of `---` lines."""
    parts = re.split(r"^---[ \t]*$", doc_text, flags=re.M)
    if len(parts) != 7:
        raise DraftError(f"{PROMPT_DOC.name} should hold three prompts, each between "
                         f"a pair of '---' lines; found {len(parts) - 1} such lines.")
    draft, revise, extend = parts[1].strip(), parts[3].strip(), parts[5].strip()
    if DRYRUN_PLACEHOLDER not in revise:
        raise DraftError(f"The follow-up prompt in {PROMPT_DOC.name} has lost its "
                         f"{DRYRUN_PLACEHOLDER!r} placeholder.")
    return draft, revise, extend


def attach(name, text):
    return f"=== FILE: {name} ===\n{text.strip()}\n=== END FILE: {name} ==="


def draft_user_prompt(draft_prompt, solicitation, examples, schema_text, excluded=()):
    """`solicitation` is a list of (file name, text), one per solicitation file.

    `excluded` names example configs to leave out. A solicitation that one of the
    examples was written for gets that example back almost verbatim, so drafting it
    tests nothing; leaving the example out makes the draft independent. The prompt
    refers to the examples by name, so a note says which is missing and supplies
    its `models` and `providers`, which the prompt says to copy."""
    excluded = set(excluded)
    files = [attach(f"solicitation ({name})", text) for name, text in solicitation]
    files += [attach(p.name, p.read_text()) for p in examples if p.name not in excluded]
    files.append(attach("writing-configs.md", schema_text))
    prompt = draft_prompt
    for p in examples:
        if p.name not in excluded:
            continue
        cfg = yaml.safe_load(p.read_text()) or {}
        keep = {k: cfg[k] for k in ("models", "providers") if k in cfg}
        prompt += (f"\n\nNote: `{p.name}` is not attached for this run. Where these "
                   "instructions refer to it, rely on the other examples and the "
                   "schema. For `models` and `providers`, use:\n\n```yaml\n"
                   + yaml.safe_dump(keep, sort_keys=False) + "```")
    return prompt + "\n\nThe attached files follow.\n\n" + "\n\n".join(files)


def extend_user_prompt(extend_prompt, solicitation, base_path, example_child,
                       schema_text):
    """The prompt for drafting a config that extends the base at `base_path`.

    The base is attached so the model sees which criteria it already has, by id.
    `example_child` is a path to an example extending config, or None."""
    base_path = Path(base_path)
    files = [attach(f"solicitation ({name})", text) for name, text in solicitation]
    files.append(attach(f"base config ({base_rel(base_path)})", base_path.read_text()))
    if example_child:
        files.append(attach(Path(example_child).name,
                            Path(example_child).read_text()))
    files.append(attach("writing-configs.md", schema_text))
    return (extend_prompt.replace("<base>", base_rel(base_path))
            + "\n\nThe attached files follow.\n\n" + "\n\n".join(files))


def base_rel(base_path):
    """`agencies/nsf.yaml` for a path under configs/, else the file name."""
    base_path = Path(base_path)
    try:
        return base_path.resolve().relative_to(
            config_loader.CONFIGS_DIR.resolve()).as_posix()
    except ValueError:
        return base_path.name


# Top-level keys a revision may change. The per-criterion set is
# trace_check.MAPPING_KEYS (`section`, `group`); the extra keys here are the
# file-level mapping controls, which an override has no use for.
MAPPING_KEYS = trace_check.MAPPING_KEYS | {
    "heading_patterns", "heading_patterns_replace", "stop_marker",
    "max_section_chars", "num_ctx", "section_groups", "section_headings",
    "unscored_sections"}
_IGNORED_KEYS = {"trace", "unverified_drops", "unverified_context"}


def _trace_mark_removed(where, old, new):
    """Problems when a `trace` mark on `old` is gone or changed in `new`. Adding a
    mark is harmless, but dropping one would hide a failed trace check."""
    if old.get("trace") and new.get("trace") != old["trace"]:
        return [f"{where}: the `trace: {old['trace']}` mark was removed or changed; "
                "keep it"]
    return []


def _fields_changed(where, old, new, allowed):
    """Problems for the fields of two criterion-like dicts that differ, other than
    `allowed` keys and trace marks (a removed mark is a problem)."""
    out = _trace_mark_removed(where, old, new)
    for k in list(old) + [k for k in new if k not in old]:
        if k in allowed or k in _IGNORED_KEYS or old.get(k) == new.get(k):
            continue
        if k not in new:
            out.append(f"{where}: `{k}` was removed")
        elif k not in old:
            out.append(f"{where}: `{k}` was added ({new[k]!r})")
        else:
            out.append(f"{where}: `{k}` changed from {old[k]!r} to {new[k]!r}")
    return out


def _by_name(criteria):
    return {str(c.get("name") or c.get("id") or i): c
            for i, c in enumerate(criteria or []) if isinstance(c, dict)}


def non_mapping_changes(old, new):
    """Problems for every difference between two config dicts (the file as read,
    before any merge) outside the section mapping.

    Allowed: MAPPING_KEYS at the top level, `section`, `sections` and `group` on
    any criterion or override, and new `criteria_override` entries that hold only
    those. Adding trace marks or entries in `unverified_drops` and
    `unverified_context` is ignored; removing them is a change."""
    out = []
    for key in ("unverified_drops", "unverified_context"):
        lost = [d for d in old.get(key) or [] if d not in (new.get(key) or [])]
        if lost:
            out.append(f"`{key}` lost " + ", ".join(map(str, lost))
                       + "; keep every entry")
    for k in list(old) + [k for k in new if k not in old]:
        if k in MAPPING_KEYS or k in _IGNORED_KEYS or old.get(k) == new.get(k):
            continue
        if k == "criteria":
            o, n = _by_name(old.get(k)), _by_name(new.get(k))
            for name in o:
                if name not in n:
                    out.append(f"criterion {name!r} was removed")
                else:
                    out += _fields_changed(f"criterion {name!r}", o[name], n[name],
                                           trace_check.MAPPING_KEYS)
            out += [f"criterion {name!r} was added" for name in n if name not in o]
        elif k == "criteria_override":
            o, n = old.get(k) or {}, new.get(k) or {}
            for oid in list(o) + [i for i in n if i not in o]:
                a, b = o.get(oid) or {}, n.get(oid) or {}
                out += _fields_changed(f"criteria_override {oid}", a, b,
                                       trace_check.MAPPING_KEYS)
        elif k not in new:
            out.append(f"`{k}` was removed")
        elif k not in old:
            out.append(f"`{k}` was added")
        else:
            out.append(f"`{k}` changed")
    return out


def revise_user_prompt(revise_prompt, dryrun_text, config_text, headings,
                       schema_text, merged_text=None):
    text = revise_prompt.replace(DRYRUN_PLACEHOLDER, dryrun_text.strip())
    text += ("\n\nThe config as it stands:\n\n```yaml\n" + config_text.strip()
             + "\n```")
    if merged_text:
        text += ("\n\nThe merged config, for reference; edit only the extending "
                 "file:\n\n```yaml\n" + merged_text.strip() + "\n```")
    if headings:
        text += ("\n\nThese are the heading-like lines in the draft, in order, for "
                 "naming sections in `section_headings` if the mapping needs them:\n\n"
                 + "\n".join(headings))
    text += ("\n\nChange only what the mapping needs: `section`, `sections`, "
             "`group`, `section_headings`, `heading_patterns`, "
             "`heading_patterns_replace`, `stop_marker` and `section_groups`, plus "
             "`criteria_override` entries that hold only `section`, `sections` and "
             "`group`. Keep every criterion, point value and look_for as it is. "
             "Keep every `trace: unverified` line and the `unverified_drops` list "
             "as they are.")
    return text + "\n\n" + attach("writing-configs.md", schema_text)


def revise_retry_prompt(revise_prompt, reply_text, reply_report, rows, headings,
                        schema_text):
    """The revise prompt built around the first reply: its config and its dry
    run take the place of the original's, so the model corrects its own reply
    rather than starting over. The dry run names sections by id only."""
    merged_text = None
    try:
        child = yaml.safe_load(reply_text)
        if isinstance(child, dict) and child.get("extends"):
            merged_text = yaml.safe_dump(merged_from_text(reply_text), sort_keys=False,
                                         allow_unicode=True)
    except (yaml.YAMLError, config_loader.ConfigError):
        pass
    text = revise_user_prompt(revise_prompt, reply_report, reply_text, headings,
                              schema_text, merged_text=merged_text)
    return (text + "\n\nThe config and the dry run above are your previous reply "
            "and its result. The previous reply left these rows unresolved:\n"
            + "\n".join(rows))


_HEADING = re.compile(r"^\s*(\*\*)?(\d+(\.\d+)+[.):]?|\d+[.):]|[A-Z]{1,5}\d*[.):])\s+[A-Za-z]")
# Headings with no number or code that a Word draft carries as a bold or underlined
# paragraph, which pandoc writes as `**...**` or `[...]{.underline}`.
_STYLED_HEADING = re.compile(r"^(\*\*[^*\n]{3,100}\*\*|\[[^\]\n]{3,100}\]\{\.underline\})[.:]?$")


def heading_lines(text, limit=MAX_HEADING_LINES):
    """Lines of the draft that look like headings: markdown `#` lines, short lines
    that open with a number or a short code such as "TA1.", and short lines that
    are wholly bold or underlined.

    Sent only to the model doing the revision, which runs on UVA or local
    Ollama, never a commercial service."""
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or "...." in s:
            continue
        if s.startswith("#") or (len(s) <= 120 and (_HEADING.match(s)
                                                     or _STYLED_HEADING.match(s))):
            out.append(s[:160])
            if len(out) >= limit:
                break
    return out



# ── heading patterns written by code ────────────────────────────────
# A revision names unnumbered headings by copying a line from the attached
# heading list (`section_headings: [{line, id}]`); code turns each line into a
# `heading_patterns` regex, since models write broken ones.
_PATTERN_HEAD = r"^[#*\s\[]*"
_SHORT_LABEL = 60


def _heading_label(line):
    """The words of a heading line without its markdown: `#`, `*`, `[` and
    `]{.underline}`."""
    return line.strip().replace("]{.underline}", "").strip("#*[ \t")


def build_heading_pattern(line, text):
    """A `heading_patterns` regex whose first match in `text` is `line`, or None.

    Tries the label's words up to 60 characters, then all of them. Lines that
    parse_sections skips (contents links, dotted contents lines) are skipped
    here too."""
    words = _heading_label(line).split()
    if not words:
        return None
    short, size = [], -1
    for w in words:
        if short and size + 1 + len(w) > _SHORT_LABEL:
            break
        short.append(w)
        size += 1 + len(w)
    lines = text.splitlines()
    # Compare with whitespace collapsed: models copy a line with a double space
    # as one, and a non-breaking space or a tab as a plain space.
    target = " ".join(line.split())
    for cand in ([short, words] if len(short) < len(words) else [words]):
        pattern = _PATTERN_HEAD + r"\s+".join(re.escape(w) for w in cand)
        rx = re.compile(pattern)
        for i, ln in enumerate(lines):
            if "...." in ln or _toc_link(lines, i):
                continue
            if rx.search(ln.strip()):
                if " ".join(ln.split()) == target:
                    return pattern
                break
    return None


def _section_headings(cfg):
    entries = cfg.get("section_headings") if isinstance(cfg, dict) else None
    if entries is None:
        return []
    return entries if isinstance(entries, list) else [entries]


def section_heading_problems(cfg, text):
    """One problem per `section_headings` entry that code cannot turn into a
    pattern. Messages name the id only: the line is draft text."""
    problems = []
    for n, e in enumerate(_section_headings(cfg), 1):
        if not (isinstance(e, dict) and e.get("line") and e.get("id") is not None
                and isinstance(e["line"], str)):
            problems.append(f"section_headings entry {n}: give both `line` and `id`, "
                            "as {line: <a line from the attached heading list>, id: \"4.1\"}")
        elif not isinstance(e["id"], str):
            problems.append(f"section_headings entry {n}: id {e['id']!r} must be quoted, "
                            f"as id: \"{e['id']}\"; unquoted, 4.10 reads as the number 4.1")
        elif build_heading_pattern(e["line"], text) is None:
            problems.append(f"section_headings entry for id {str(e['id'])!r}: no pattern "
                            "finds that line first; pick a line from the attached "
                            "heading list")
    return problems


def draft_for_reply(child, whole_text, fallback_marker):
    """The draft text cut at the stop marker of the reply's merged config, or at
    `fallback_marker` (the old config's) when the reply cannot be merged."""
    try:
        marker = config_loader.resolve_extends(child).get("stop_marker")
    except (config_loader.ConfigError, AttributeError, TypeError):
        marker = fallback_marker
    return cut_at_stop_marker(whole_text, marker)


def pattern_problems(old_child, parsed, text):
    """One problem per `heading_patterns` entry the reply adds or changes whose
    first match in `text` is not a heading line (or that matches nothing), unless
    the parser finds that section without it, by its number or another pattern:
    such a pattern is harmless, and refusing it could leave the revision without
    a usable reply.

    Revisions are meant to name headings through `section_headings`, which code
    turns into patterns; a model that writes a pattern itself has written ones
    that miss the `#` before the heading. Messages name the id only."""
    old = (old_child or {}).get("heading_patterns") or []
    new = (parsed or {}).get("heading_patterns") or []
    if not isinstance(new, list):
        return []
    heads = set(heading_lines(text, limit=10 ** 6))
    lines = text.splitlines()
    fresh = [e for e in new if isinstance(e, dict) and e not in old
             and isinstance(e.get("pattern"), str)]
    try:
        merged = config_loader.resolve_extends(parsed).get("heading_patterns") or []
        found = set(parse_sections(text, [e for e in merged if e not in fresh]))
    except (config_loader.ConfigError, re.error, AttributeError, TypeError):
        found = set()
    out = []
    for e in fresh:
        sid = str(e.get("id"))
        if sid in found:
            continue    # found without this pattern, by its number or another
        try:
            rx = re.compile(e["pattern"])
        except re.error:
            out.append(f"heading_patterns entry for id {sid!r} is not a valid regex; "
                       "name the heading under section_headings instead")
            continue
        first = next((ln.strip() for i, ln in enumerate(lines)
                      if "...." not in ln and not _toc_link(lines, i)
                      and rx.search(ln.strip())), None)
        if first is None:
            out.append(f"heading_patterns entry for id {sid!r} finds no line in the "
                       "draft. Do not write heading_patterns yourself; copy the "
                       "heading line under section_headings and code writes the pattern")
        elif first[:160] not in heads:
            out.append(f"heading_patterns entry for id {sid!r} first matches a line "
                       "that is not a heading line. Do not write heading_patterns "
                       "yourself; copy the heading line under section_headings")
    return out


def revise_validator(old_child, whole_text, old_marker):
    """The `validate` function for --revise: only mapping keys may change, every
    `section_headings` line must yield a pattern, and every pattern the reply
    writes itself must find a heading line, in the text the reply will be
    scored on."""
    def check(parsed):
        text = draft_for_reply(parsed, whole_text, old_marker)
        return (non_mapping_changes(old_child, parsed)
                + section_heading_problems(parsed, text)
                + pattern_problems(old_child, parsed, text))
    return check


def _top_block(lines, key):
    """(start, end) of top-level `key`'s lines, trailing blank lines left out,
    or None."""
    rx = re.compile(rf"^{re.escape(key)}\s*:")
    start = next((i for i, ln in enumerate(lines) if rx.match(ln)), None)
    if start is None:
        return None
    end = start + 1
    while end < len(lines) and (not lines[end].strip()
                                or lines[end][0] in " \t-"):
        end += 1
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    return start, end


def _pattern_line(item, indent="  "):
    if isinstance(item, dict) and set(item) == {"pattern", "id"}:
        pat = str(item["pattern"]).replace("'", "''")
        sid = str(item["id"]).replace("\\", "\\\\").replace('"', '\\"')
        return f"{indent}- {{pattern: '{pat}', id: \"{sid}\"}}\n"
    flow = yaml.safe_dump(item, default_flow_style=True, width=10**9,
                          allow_unicode=True).strip()
    return f"{indent}- {flow}\n"


def apply_section_headings(config_text, text):
    """`config_text` with its `section_headings` turned into `heading_patterns`
    entries. Edits the text rather than re-dumping the YAML, so comments survive;
    a config without `section_headings` comes back unchanged."""
    cfg = yaml.safe_load(config_text)
    if not isinstance(cfg, dict) or "section_headings" not in cfg:
        return config_text
    new = []
    for e in _section_headings(cfg):
        if isinstance(e, dict) and isinstance(e.get("line"), str) and e.get("id") is not None:
            pattern = build_heading_pattern(e["line"], text)
            if pattern:
                new.append({"pattern": pattern, "id": str(e["id"])})
    lines = config_text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    start, end = _top_block(lines, "section_headings")
    del lines[start:end]
    insert_at = start
    block = _top_block(lines, "heading_patterns")
    if block:
        hs, he = block
        head_value = lines[hs].split(":", 1)[1].split("#", 1)[0].strip()
        items = [ln for ln in lines[hs + 1:he] if ln.lstrip().startswith("-")]
        if not head_value and items:
            indent = items[0][:len(items[0]) - len(items[0].lstrip())]
            lines[he:he] = [_pattern_line(h, indent) for h in new]
            return "".join(lines)
        old = cfg.get("heading_patterns") or []
        lines[hs:he] = ["heading_patterns:\n"] + [_pattern_line(h) for h in old + new]
        return "".join(lines)
    if new:
        lines[insert_at:insert_at] = (["heading_patterns:\n"]
                                      + [_pattern_line(h) for h in new])
    return "".join(lines)

# ── reply handling ──────────────────────────────────────────────────
_FENCE = re.compile(r"```ya?ml[ \t]*\n(.*?)```", re.S | re.I)


def split_reply(reply):
    """(yaml_text, notes) from a model reply. The YAML is the longest ```yaml
    block; the notes are everything else. A reply that is bare YAML also works."""
    blocks = list(_FENCE.finditer(reply))
    if blocks:
        best = max(blocks, key=lambda m: len(m.group(1)))
        notes = (reply[:best.start()] + reply[best.end():]).strip()
        return best.group(1).strip() + "\n", notes
    try:
        if isinstance(yaml.safe_load(reply), dict):
            return reply.strip() + "\n", ""
    except yaml.YAMLError:
        pass
    raise DraftError("The reply has no ```yaml block.")


POINTS_BASES = ("published", "split", "ours")


def merged_from_text(text):
    """Parse config YAML and, if it has `extends`, merge it onto its base.

    Raises yaml.YAMLError or config_loader.ConfigError."""
    return config_loader.resolve_extends(yaml.safe_load(text))


def _walk_keys(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from _walk_keys(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_keys(v)


def check_config(cfg):
    """(errors, warnings) for a config dict.

    Errors make the config unusable, or break a project rule, and trigger a retry.
    Warnings are for a person to look at."""
    return _check(cfg, base=False)


def check_base(cfg):
    """(errors, warnings) for a base config: like check_config, but `criteria` may
    be absent or empty, every criterion needs a unique `id`, and `extends` is not
    allowed."""
    return _check(cfg, base=True)


def _check(cfg, base):
    errors, warnings = [], []
    if not isinstance(cfg, dict):
        return ["The YAML is not a mapping of keys to values."], []

    if "api_key" in set(_walk_keys(cfg)):
        errors.append("The config holds an `api_key`. Keys must come from the "
                      "environment via `api_key_env`.")

    models = cfg.get("models")
    if not isinstance(models, list) or len(models) != 2:
        errors.append("`models` must list exactly two models.")

    if base and cfg.get("extends"):
        errors.append("A base config cannot use `extends`.")

    try:
        config_loader.check_unscored(cfg)
    except config_loader.ConfigError as e:
        errors.append(str(e))

    crits = cfg.get("criteria")
    if base and not crits:
        crits = []
    elif not isinstance(crits, list) or not crits:
        errors.append("`criteria` is missing or empty.")
        crits = []
    names, ids = set(), set()
    for i, c in enumerate(crits, 1):
        if not isinstance(c, dict):
            errors.append(f"Criterion {i} is not a mapping.")
            continue
        label = c.get("name") or f"criterion {i}"
        if c.get("name"):
            if c["name"] in names:
                errors.append(f"Duplicate criterion name {c['name']!r}.")
            names.add(c["name"])
        if base:
            keep = c.get("keep")
            if keep is not None and not (
                    isinstance(keep, (int, float)) and not isinstance(keep, bool)
                    and isinstance(c.get("max"), (int, float)) and 1 <= keep <= c["max"]):
                errors.append(f"{label}: `keep` must be a number from 1 to its `max`.")
            if c.get("id") in (None, ""):
                errors.append(f"{label}: missing `id`.")
            elif c["id"] in ids:
                errors.append(f"Duplicate criterion id {c['id']!r}.")
            ids.add(c.get("id"))
        basis = c.get("points_basis")
        if basis is not None and basis not in POINTS_BASES:
            errors.append(f"{label}: `points_basis` must be one of "
                          f"{', '.join(POINTS_BASES)}, not {basis!r}.")
        for key in ("name", "max", "look_for"):
            if c.get(key) in (None, ""):
                errors.append(f"{label}: missing `{key}`.")
        if c.get("section") in (None, "") and c.get("sections") in (None, "", [], {}):
            errors.append(f"{label}: missing `section` or `sections`.")
        errors += config_loader.section_errors(c, label)
        if "attachment_based" in c and not isinstance(c["attachment_based"], bool):
            errors.append(f"{label}: `attachment_based` must be true or false, "
                          f"not {c['attachment_based']!r}.")
        mx = c.get("max")
        if mx is not None and (isinstance(mx, bool) or not isinstance(mx, (int, float))
                               or mx <= 0):
            errors.append(f"{label}: `max` must be a positive number, not {mx!r}.")
        if str(c.get("section")) in ("*", "all") and not c.get("group"):
            errors.append(f"{label}: `section: \"*\"` needs a `group`.")

    for i, k in enumerate(cfg.get("keywords") or [], 1):
        if not isinstance(k, dict) or not k.get("pattern") or not k.get("category"):
            errors.append(f"Keyword {i} needs a `pattern` and a `category`.")
            continue
        try:
            re.compile(k["pattern"])
        except re.error as e:
            errors.append(f"Keyword {k['pattern']!r} is not a valid regex ({e}).")

    for i, h in enumerate(cfg.get("heading_patterns") or [], 1):
        if not isinstance(h, dict) or not h.get("pattern") or h.get("id") in (None, ""):
            errors.append(f"heading_patterns entry {i} needs a `pattern` and an `id`.")
            continue
        try:
            re.compile(h["pattern"])
        except re.error as e:
            errors.append(f"heading_patterns {h['pattern']!r} is not a valid "
                          f"regex ({e}).")

    if errors:
        return errors, warnings

    total = sum(c["max"] for c in crits)
    if "total_points" in cfg and cfg["total_points"] != total:
        warnings.append(f"total_points is {cfg['total_points']}, but the criteria "
                        f"sum to {total}.")

    totals = cfg.get("section_totals") or {}
    if totals:
        sums = {}
        for c in crits:
            g = resolve_group(c, cfg.get("section_groups"))
            sums[g] = sums.get(g, 0) + c["max"]
        for g, s in sums.items():
            if g not in totals:
                warnings.append(f"Group {g!r} ({s} points) has no entry in "
                                f"section_totals.")
            elif totals[g] != s:
                warnings.append(f"section_totals gives {g!r} {totals[g]} points, "
                                f"but its criteria sum to {s}.")

    for k in cfg.get("keywords") or []:
        said = f"{k.get('label') or ''} {k.get('category') or ''}"
        if _PROHIBITION.search(said):
            warnings.append(f"Keyword {k.get('pattern')!r} marks something a "
                            "proposal must not contain. The scan reports a missing "
                            "pattern as a gap, so remove it and mention the "
                            "prohibition in rfa_context or the notes.")

    req = {str(r).lower() for r in cfg.get("required_elements") or []}
    for r in sorted(req):
        if _CONDITIONAL.search(r):
            warnings.append(f"required_elements lists {r!r}, which applies only to "
                            "some proposals. List only what every proposal must "
                            "include, and mention conditional items in the notes.")
    if req and req == CDC_REQUIRED:
        warnings.append("required_elements matches the CDC example's list. Keep it "
                        "only if this solicitation requires those attachments.")

    max_chars = int(cfg.get("max_section_chars", DEFAULT_MAX_SECTION_CHARS))
    num_ctx = int(cfg.get("num_ctx", DEFAULT_NUM_CTX))
    if max_chars > max(0, num_ctx - 2500) * 4:
        warnings.append(f"max_section_chars {max_chars} will not fit in num_ctx "
                        f"{num_ctx}. Raise num_ctx with it.")
    return errors, warnings


def mark_failures(text, trace):
    """`text` with the failed trace checks marked `trace: unverified`.

    Edits the text in place so comments survive. When that cannot be done (for
    example flow-style criteria), marks the parsed config and dumps it again, which
    drops the comments, and says so in a comment on the first line."""
    try:
        return trace_check.mark_unverified(
            text, trace.unverified, trace.unverified_overrides, trace.unverified_drops,
            trace.unverified_context)
    except ValueError:
        pass
    child = yaml.safe_load(text)
    for c in child.get("criteria") or []:
        if isinstance(c, dict) and c.get("name") in trace.unverified:
            c["trace"] = "unverified"
    for oid, fields in (child.get("criteria_override") or {}).items():
        if str(oid) in {str(o) for o in trace.unverified_overrides} \
                and isinstance(fields, dict):
            fields["trace"] = "unverified"
    if trace.unverified_drops:
        have = [str(x) for x in child.get("unverified_drops") or []]
        child["unverified_drops"] = list(dict.fromkeys(
            have + [str(d) for d in trace.unverified_drops]))
    if trace.unverified_context:
        have = [str(x) for x in child.get("unverified_context") or []]
        child["unverified_context"] = list(dict.fromkeys(
            have + [str(c) for c in trace.unverified_context]))
    body = yaml.safe_dump(child, sort_keys=False, allow_unicode=True)
    return ("# Comments in the model's reply were lost when the failed checks "
            "were marked.\n" + body)


def fix_total(text):
    """`text` with `total_points` set to the sum of the merged criteria, and a
    note saying so, or (text, None) when nothing changes.

    Only when no criterion has a published or split weight: then the total is
    arithmetic on the model's own weights. When the sponsor publishes points a
    mismatch may be a miscopied number, so it stays a warning."""
    try:
        child = yaml.safe_load(text)
        cfg = config_loader.resolve_extends(child)
    except (yaml.YAMLError, config_loader.ConfigError):
        return text, None
    if not isinstance(child, dict) or not isinstance(cfg, dict):
        return text, None
    if child.get("extends"):
        # The base sets the totals; points_problems refuses a mismatch instead.
        return text, None
    crits = [c for c in cfg.get("criteria") or [] if isinstance(c, dict)]
    if not crits or any(c.get("points_basis") in ("published", "split") for c in crits):
        return text, None
    try:
        total = sum(c["max"] for c in crits)
    except (KeyError, TypeError):
        return text, None
    if isinstance(total, float) and total.is_integer():
        total = int(total)
    if "total_points" not in cfg or cfg["total_points"] == total:
        return text, None
    old = cfg["total_points"]
    line = f"total_points: {total}"
    if re.search(r"(?m)^total_points\s*:.*$", text):
        new = re.sub(r"(?m)^total_points\s*:.*$", line, text, count=1)
    elif re.search(r"(?m)^name\s*:.*$", text):
        new = re.sub(r"(?m)^(name\s*:.*)$", r"\1\n" + line, text, count=1)
    else:
        new = text.rstrip("\n") + "\n" + line + "\n"
    return new, (f"total_points set to {total}, the sum of the criteria (was {old}); "
                 "every weight was chosen by the model")


def _set_top(text, key, value):
    line = f"{key}: {value}"
    if re.search(rf"(?m)^{key}\s*:.*$", text):
        return re.sub(rf"(?m)^{key}\s*:.*$", line, text, count=1)
    if re.search(r"(?m)^name\s*:.*$", text):
        return re.sub(r"(?m)^(name\s*:.*)$", r"\1\n" + line, text, count=1)
    return text.rstrip("\n") + "\n" + line + "\n"


def fit_cap(text, proposal):
    """`text` with `max_section_chars` raised to hold the largest section a
    criterion maps to, and `num_ctx` raised to match, plus a note; or (text,
    None) when every mapped section fits.

    Whole-document criteria are left out: they are truncated by design on a long
    draft, and the cure is to map them with `sections`, not to send the whole
    proposal."""
    try:
        cfg = merged_from_text(text)
    except (yaml.YAMLError, config_loader.ConfigError):
        return text, None
    if not isinstance(cfg, dict):
        return text, None
    full = cut_at_stop_marker(extract_text(proposal), cfg.get("stop_marker"))
    sections = parse_sections(full, cfg.get("heading_patterns"))
    sizes = [len(get_body(sections, full, sid)[0])
             for c in cfg.get("criteria") or [] if isinstance(c, dict)
             for sid, _w in criterion_sections(c)
             if sid not in ("*", "all", "")]
    cap = int(cfg.get("max_section_chars", DEFAULT_MAX_SECTION_CHARS))
    need = max(sizes, default=0)
    if need <= cap:
        return text, None
    new_cap = -(-need // 4000) * 4000
    text = _set_top(text, "max_section_chars", new_cap)
    note = f"max_section_chars raised from {cap} to {new_cap}, to hold the largest mapped section ({need:,} chars)"
    ctx = int(cfg.get("num_ctx", DEFAULT_NUM_CTX))
    ctx_need = -(-(new_cap // 4 + 2500) // 8192) * 8192
    if ctx < ctx_need:
        text = _set_top(text, "num_ctx", ctx_need)
        note += f"; num_ctx raised from {ctx} to {ctx_need} to fit it"
    return text, note


# Fields of a base criterion that hold its reviewed wording. An override may
# re-weight or re-map a base criterion, never rewrite it: a rewritten look_for
# loses part of what the base asks, and differently in every draft. A base
# criterion's `keep` fixes its points when sub-criteria are added beside it.
PROTECTED_FIELDS = ("look_for", "name", "group", "id")


def group_of(crit, section_groups):
    """The group the engine scores `crit` under: its `group`, else the group its
    section maps to in `section_groups`, else "Ungrouped"."""
    try:
        return resolve_group(crit, section_groups)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return crit.get("group") or UNGROUPED


def _own_groups(parsed):
    """(criterion, group) for each criterion the reply adds, its group resolved
    against the merged config's `section_groups`."""
    try:
        merged = config_loader.resolve_extends(parsed)
        sg = merged.get("section_groups") if isinstance(merged, dict) else None
    except (config_loader.ConfigError, AttributeError, TypeError):
        sg = parsed.get("section_groups") if isinstance(parsed, dict) else None
    sg = sg if isinstance(sg, dict) else {}
    return [(c, group_of(c, sg)) for c in (parsed.get("criteria") or [])
            if isinstance(c, dict)]


def _num_eq(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


def points_problems(parsed, base_cfg):
    """Problems with the points of a config that extends `base_cfg`.

    A base group's points come from the base. Dividing a group never changes
    them; only a dropped base criterion (confirmed by a person) or a figure the
    solicitation publishes (`points_basis: published`, its quote checked by the
    trace check) does. For each base group G that keeps a base criterion:

    - each base criterion's `max` must be its published figure when its override
      says `points_basis: published` (refused, for now, when its group also gets
      new criteria: whether the figure covers them is undecided); otherwise its
      `keep` when the reply adds
      criteria to G and the base sets one; otherwise its base `max`;
    - G's total is the base's, less the base points of dropped criteria, plus
      the change from published figures, and the criteria in G must sum to it;
    - `section_totals` must give G that total, a group whose base criteria are
      all dropped must leave `section_totals`, and `total_points` must equal the
      sum of `section_totals`.

    A base group whose criteria have no `keep` takes no new criteria: the
    solicitation's own criteria go in a new group, whose criteria must sum to
    its `section_totals` entry, and which raises `total_points` by that entry.
    Every added criterion must resolve to a group (its `group`, or its section
    through `section_groups`), and every `section_totals` entry outside the base
    must have criteria. Groups are resolved as the engine resolves them."""
    out = []
    base_totals = base_cfg.get("section_totals")
    if not isinstance(base_totals, dict):
        return out
    try:
        merged = config_loader.resolve_extends(parsed)
    except (config_loader.ConfigError, AttributeError, TypeError):
        return out
    drops = {str(d.get("id")) for d in parsed.get("criteria_drop") or []
             if isinstance(d, dict)}
    overrides = parsed.get("criteria_override")
    overrides = overrides if isinstance(overrides, dict) else {}
    own = _own_groups(parsed)
    totals = merged.get("section_totals") if isinstance(merged.get("section_totals"), dict) else {}
    sg = merged.get("section_groups") if isinstance(merged.get("section_groups"), dict) else {}
    merged_crits = [(c, group_of(c, sg)) for c in merged.get("criteria") or []
                    if isinstance(c, dict)]

    def crit_sum(group):
        try:
            return sum(float(c.get("max") or 0) for c, g in merged_crits if g == group)
        except (TypeError, ValueError):
            return None

    by_group = {}
    for c in base_cfg.get("criteria") or []:
        if isinstance(c, dict):
            by_group.setdefault(c.get("group"), []).append(c)
    for group, base_crits in by_group.items():
        kept = [c for c in base_crits if str(c.get("id")) not in drops]
        added = [c for c, g in own if g == group]
        has_new = bool(added)
        no_keep = has_new and kept and any(c.get("keep") is None for c in kept)
        if no_keep:
            names = ", ".join(repr(c.get("name")) for c in added)
            out.append(f"{group!r}: the base sets no `keep` for its criteria, so add no "
                       f"criteria to it; put this solicitation's own criteria ({names}) "
                       "in a new group with its own section_totals entry (rule 5)")
            has_new = False
        if not kept:
            # A group refilled with new criteria is refused in
            # base_protection_problems (keep the base criterion), so say
            # nothing here that would contradict it.
            if group in totals and not has_new and not _num_eq(totals[group], 0):
                out.append(f"section_totals {group!r}: every base criterion in it is "
                           "dropped, so remove its entry")
            continue
        expected = float(base_totals.get(group, sum(c["max"] for c in base_crits)))
        expected -= sum(float(c["max"]) for c in base_crits if str(c.get("id")) in drops)
        for c in kept:
            cid = str(c.get("id"))
            ov = overrides.get(cid) if isinstance(overrides.get(cid), dict) else {}
            given = ov.get("max", c.get("max"))
            if ov.get("points_basis") == "published" and "max" in ov:
                if has_new:
                    out.append(f"criteria_override {cid}: a published figure for a "
                               "base criterion that also gets sub-criteria is not yet "
                               "supported (does the figure cover its sub-criteria?); "
                               "add no sub-criteria in its group, and list the "
                               "solicitation's requirements in your notes")
                expected += float(given) - float(c["max"])
                continue
            if has_new and c.get("keep") is not None:
                if not _num_eq(given, c["keep"]):
                    out.append(f"criteria_override {cid}: the reply adds criteria in "
                               f"{group!r}, so this criterion's `max` must be its "
                               f"keep: {c['keep']} from the base, not {given}")
            elif not has_new and not _num_eq(given, c["max"]):
                out.append(f"criteria_override {cid}: `max` must stay {c['max']}, the "
                           "base's points, since the reply adds no criteria in "
                           f"{group!r}; change it only to a figure the solicitation "
                           "publishes, with `points_basis: published` and its quote")
        if no_keep:
            continue    # moving the added criteria out settles the group's sum
        got = crit_sum(group)
        if got is not None and not _num_eq(got, expected):
            out.append(f"{group!r}: its criteria sum to {_fmt(got)}, but the group has "
                       f"{_fmt(expected)} points from the base; the criteria you add "
                       "share what the base criteria leave, and never change the "
                       "group's total")
        if group in totals and not _num_eq(totals[group], expected):
            out.append(f"section_totals {group!r}: must be {_fmt(expected)}, the base's "
                       f"points for it, not {totals[group]}")
        elif group not in totals:
            out.append(f"section_totals: add {group!r}: {_fmt(expected)}")
    for c, g in own:
        if g == UNGROUPED:
            out.append(f"criterion {c.get('name')!r}: give it a `group`; a criterion "
                       "the solicitation adds goes in a new group with its own "
                       "section_totals entry")
    new_groups = []
    for _c, g in own:
        if g not in by_group and g != UNGROUPED and g not in new_groups:
            new_groups.append(g)
    for g in new_groups:
        if g not in totals:
            got = crit_sum(g)
            out.append(f"section_totals: add {g!r}: {_fmt(got) if got is not None else '?'}, "
                       "the sum of its criteria; total_points rises by it")
    for group, val in totals.items():
        if group in by_group:
            continue
        got = crit_sum(group)
        if not got:
            out.append(f"section_totals {group!r}: no criterion is in this group; "
                       "remove its entry")
        elif not _num_eq(got, val):
            out.append(f"section_totals {group!r}: its criteria sum to {_fmt(got)}, "
                       f"not {val}")
    try:
        groups_sum = sum(float(v) for v in totals.values())
    except (TypeError, ValueError):
        groups_sum = None
    tp = merged.get("total_points")
    if groups_sum is not None and tp is not None and not _num_eq(tp, groups_sum):
        out.append(f"total_points must be {_fmt(groups_sum)}, the sum of "
                   f"section_totals, not {tp}")
    return out


def _fmt(x):
    return int(x) if float(x).is_integer() else x


def base_protection_problems(parsed, base_cfg=None):
    """One problem per `criteria_override` entry that rewrites a base criterion
    (a field in PROTECTED_FIELDS) or sets its `max` below 1, and, given the base
    config, one per group whose base criteria are all dropped while the reply
    adds criteria to it: that is a base criterion replaced, not dropped. A group
    the solicitation does not score loses its points instead."""
    out = []
    if isinstance(parsed, dict) and isinstance(base_cfg, dict):
        drops = {str(d.get("id")) for d in parsed.get("criteria_drop") or []
                 if isinstance(d, dict)}
        new_groups = {g for _c, g in _own_groups(parsed)}
        by_group = {}
        for c in base_cfg.get("criteria") or []:
            if isinstance(c, dict):
                by_group.setdefault(c.get("group"), []).append(c)
        for group, crits in by_group.items():
            ids = [str(c.get("id")) for c in crits]
            if group in new_groups and all(i in drops for i in ids):
                out.append(f"criteria_drop {', '.join(ids)}: the reply drops every base "
                           f"criterion in {group!r} and adds its own there. Keep the "
                           f"base criteria; {_how_to_add(crits)}")
        out += points_problems(parsed, base_cfg)
    base_by_id = {str(c.get("id")): c for c in (base_cfg or {}).get("criteria") or []
                  if isinstance(c, dict)} if isinstance(base_cfg, dict) else {}
    overrides = parsed.get("criteria_override") if isinstance(parsed, dict) else None
    for cid, ov in (overrides or {}).items() if isinstance(overrides, dict) else []:
        if not isinstance(ov, dict):
            continue
        base_crit = base_by_id.get(str(cid))
        for f in PROTECTED_FIELDS:
            if f in ov:
                how = (_how_to_add([base_crit]) if base_crit is not None else
                       "to score a specific requirement, add a criterion")
                out.append(f"criteria_override {cid}: `{f}` may not change; a base "
                           f"criterion keeps its wording. {how[0].upper()}{how[1:]}")
        m = ov.get("max")
        if isinstance(m, (int, float)) and not isinstance(m, bool) and m < 1:
            out.append(f"criteria_override {cid}: `max` must be at least 1; to leave "
                       "a base criterion out, drop it under criteria_drop")
    return out


def _how_to_add(base_crits):
    """How to score a solicitation's specific requirements next to these base
    criteria (one group's): beside them when every one has `keep`, else in a
    new group."""
    if base_crits and all(c.get("keep") is not None for c in base_crits):
        keeps = ", ".join(f"{c.get('id')} keep: {c['keep']}" for c in base_crits)
        return ("to score a specific requirement, add a sub-criterion beside it in "
                f"its group and set its `max` to its keep value ({keeps}) (rule 5)")
    return ("to score a specific requirement, put it in a new group with its own "
            "section_totals entry; the base sets no `keep` here (rules 4 and 5)")


def extends_check(base):
    """A `validate` function for ask_for_config: the reply must extend `base`,
    say what this program is about in its own `rfa_context`, and leave the
    base criteria's wording alone."""
    def check(parsed):
        if not (isinstance(parsed, dict) and parsed.get("extends") == base):
            return [f"The config must start with `extends: {base}` and list only "
                    "what the solicitation adds, changes or drops."]
        if not str(parsed.get("rfa_context") or "").strip():
            return ["Add `rfa_context`: one or two paragraphs on this program's "
                    "goals, scope and what it does not fund. The base holds only "
                    "the sponsor's general framing."]
        try:
            base_cfg = config_loader.load_raw(config_loader.CONFIGS_DIR / base)
        except (OSError, yaml.YAMLError):
            base_cfg = None
        return base_protection_problems(parsed, base_cfg)
    return check


def ask_for_config(chat_fn, model, user_prompt, num_ctx=None, solicitation_text=None,
                   validate=None, base=None):
    """Call the model until it returns a config with no errors.

    Returns (yaml_text, notes, warnings, trace). Any problem in a reply, an error,
    a warning such as points that do not add up, or (when `solicitation_text` is
    given) a trace failure, or a problem from `validate(parsed_reply)`, which counts
    as an error, earns one more attempt that names it. A config with only
    warnings or trace failures is usable, so the best such reply is kept and
    returned if the retry comes back worse. Criteria that still fail the trace check
    are marked `trace: unverified` in the returned text. `trace` is a TraceResult,
    or None when no solicitation text was given."""
    prompt, usable = user_prompt, None
    if base:
        own = validate
        check_base_ext = extends_check(base)
        validate = (lambda parsed: check_base_ext(parsed) + (own(parsed) if own else []))
    again = ("the complete extending config" if base else "the complete config")
    for attempt in range(MAX_ATTEMPTS):
        reply = chat_fn(model, SYSTEM, prompt, timeout=CALL_TIMEOUT, num_ctx=num_ctx)
        trace, total_note = None, None
        try:
            text, notes = split_reply(reply)
            text, total_note = fix_total(text)
            child = yaml.safe_load(text)
            cfg = config_loader.resolve_extends(child)
        except (DraftError, yaml.YAMLError, config_loader.ConfigError) as e:
            errors, warnings = [str(e)], []
        else:
            errors, warnings = check_config(cfg)
            if validate:
                errors = errors + validate(child)
            if not errors and solicitation_text is not None:
                trace = trace_check.check_trace(child, solicitation_text)
        trace_errors = trace.errors if trace else []
        info = [total_note] if total_note else []
        if not errors:
            if not warnings and not trace_errors:
                return text, notes, warnings + info, trace
            score = len(warnings) + len(trace_errors)
            if not usable or score < usable[0]:
                usable = (score, text, notes, warnings + info, trace)
        problems = errors + trace_errors + warnings
        if attempt < MAX_ATTEMPTS - 1:
            print(f"  The reply has {len(problems)} problem(s); asking again "
                  f"(attempt {attempt + 2}/{MAX_ATTEMPTS}):", file=sys.stderr)
            for p in problems:
                print(f"    {p}", file=sys.stderr)
            prompt = (user_prompt + "\n\nYour previous reply had these problems:\n- "
                      + "\n- ".join(problems)
                      + "\n\nFix each one. Where the solicitation itself requires a "
                        "value flagged here, keep it and say why in your notes. Return "
                        f"{again} again in a single ```yaml block.")
    if usable:
        _, text, notes, warnings, trace = usable
        if trace and (trace.unverified or trace.unverified_overrides
                      or trace.unverified_drops or trace.unverified_context):
            text = mark_failures(text, trace)
        return text, notes, warnings, trace
    raise DraftError(f"No usable config after {MAX_ATTEMPTS} attempts. "
                     f"Last problems: {'; '.join(problems)}", reply)


# ── plumbing ────────────────────────────────────────────────────────
def provider_cfg(examples):
    """A config holding only the providers the example configs declare, so a
    `uva:` model ref resolves the same way it does for a review."""
    declared = {}
    for p in examples:
        declared.update((yaml.safe_load(p.read_text()) or {}).get("providers") or {})
    return {"providers": declared}


def read_solicitation(path, pages=None):
    if pages:
        if path.suffix.lower() != ".pdf":
            sys.exit("--pages works only with a PDF solicitation.")
        m = re.fullmatch(r"(\d+)-(\d+)", pages)
        if not m:
            sys.exit("--pages takes a range such as 30-48.")
        r = subprocess.run(["pdftotext", "-layout", "-f", m.group(1), "-l",
                            m.group(2), str(path), "-"], capture_output=True, text=True)
        if r.returncode != 0 or not r.stdout.strip():
            sys.exit(f"Extracting pages {pages} of {path.name} failed: "
                     f"{r.stderr.strip() or 'no text'}")
        return r.stdout
    return extract_text(path)


def run_dry_run(cfg, proposal):
    """The text of `proposal_reviewer.py --dry-run` for this config and draft,
    plus the draft's full text (for heading_lines)."""
    whole_text = extract_text(proposal)
    full_text = cut_at_stop_marker(whole_text, cfg.get("stop_marker"))
    sections = parse_sections(full_text, cfg.get("heading_patterns"))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        dry_run(cfg, sections, full_text, keyword_text=whole_text)
    return buf.getvalue(), full_text


_DRY_ROW = re.compile(r"^\s*(\S+)\s+(yes|NO)\s+\d+\s+\d+\s+(.*?) \(/[^)]*\)"
                      r"(?: \[\d+/\d+\])?(\s+⚠ TRUNCATED)?\s*$")


_UNREAD = re.compile(r"^Sections no criterion reads: (\[.*\])\s*$")


def bad_rows(report):
    """Each dry-run table row with `NO` in the found column or a trailing
    `⚠ TRUNCATED`, as "{criterion}: section {id} NO|TRUNCATED", then each section
    no criterion reads and the config does not list in `unscored_sections`.
    Criterion names come from the config and section ids from the parser, never
    text from the draft. With a whole-document criterion every section is read,
    and the dry run says so, so unread sections are not counted then."""
    out, unread = [], []
    for line in report.splitlines():
        m = _DRY_ROW.match(line)
        if not m:
            continue
        sid, found, name, trunc = m.groups()
        if found == "NO":
            out.append(f"{name}: section {sid} NO")
        elif trunc:
            out.append(f"{name}: section {sid} TRUNCATED")
    for line in report.splitlines():
        m = _UNREAD.match(line)
        if m:
            unread = re.findall(r"'([^']*)'", m.group(1))
    out += [f"section {s}: no criterion reads it; map it, or list it in "
            "unscored_sections" for s in unread]
    return out


def local_num_ctx(prompt):
    """A context window that holds the prompt and a full config in reply,
    rounded up to a multiple of 8192 tokens."""
    need = len(prompt) // 4 + 12000
    return -(-need // 8192) * 8192


def criteria_drops(text):
    """The `criteria_drop` entries of a drafted config, as (id, why) pairs.

    Every drop is listed for a person to check. The trace check confirms that a
    drop's quote is in the solicitation, not that the quote supports the drop: a
    model once dropped NIH Factor 3 because it "receives no separate score",
    quoting a passage that says reviewers consider it."""
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError:
        return []
    if not isinstance(parsed, dict):
        return []
    out = []
    copied = parsed.get("base_copied_from")
    drops = (copied.get("dropped") if isinstance(copied, dict) else None) \
        or parsed.get("criteria_drop") or []
    for d in drops:
        if isinstance(d, dict):
            out.append((str(d.get("id")),
                        trace_check.source_text(d.get("source")).replace("\n", " / ")
                        or str(d.get("drop_reason") or "")))
    return out


def copy_base(text):
    """`text` with its base copied in: the merged config, without `extends`,
    `criteria_drop` or `criteria_override`, and a `base_copied_from` record of
    the base file, its sha256 and the criteria dropped from it. Text without
    `extends`, or that cannot be merged, is returned unchanged.

    A proposal is reviewed many times as it is revised, and every review must
    use the same criteria. A config that extends a base reads the base at each
    run, so an edit to the base would change the rubric between drafts."""
    import datetime, hashlib
    try:
        child = yaml.safe_load(text)
        if not isinstance(child, dict) or not child.get("extends"):
            return text
        merged = config_loader.resolve_extends(child)
    except (yaml.YAMLError, config_loader.ConfigError):
        return text
    ext = child["extends"]
    body = (config_loader.CONFIGS_DIR / ext).read_bytes()
    merged.pop("extends", None)
    merged["base_copied_from"] = {
        "file": ext,
        "sha256": hashlib.sha256(body).hexdigest()[:12],
        "copied": datetime.date.today().isoformat(),
        "dropped": copy.deepcopy(child.get("criteria_drop") or []),
    }
    head = (f"# Drafted from the solicitation with the criteria of {ext} copied in,\n"
            "# so later edits to that base do not change this rubric. Use this one\n"
            "# config for every review of the proposal; change the mapping with\n"
            "# draft_config.py --revise, never by drafting it again.\n")
    return head + yaml.safe_dump(merged, sort_keys=False, allow_unicode=True, width=88)


def write_outputs(out, text, notes, model, trace=None, revising=False, extra=""):
    """Write the config and its notes. A revise adds its notes after the existing
    ones, which hold the drafting record a person checks, instead of replacing them."""
    out.write_text(text)
    notes_path = out.with_name(out.stem + ".notes.md")
    title = "Revision notes" if revising else "Notes"
    body = f"# {title} from {model} on {out.name}\n\n{notes or '(none)'}\n"
    if trace and trace.errors:
        body += ("\n## Trace check failures\n\n"
                 + "\n".join(f"- {e}" for e in trace.errors) + "\n")
    if trace and trace.ours:
        body += ("\n## Weights we chose\n\n"
                 + "\n".join(f"- {n}" for n in trace.ours) + "\n")
    if trace and trace.context_sources:
        body += ("\n## Program context sources\n\n"
                 "Check that each statement stays within its quote; the trace check "
                 "confirms only that the quote is in the solicitation.\n\n"
                 + "\n".join(f"- {says}\n" + "\n".join(
                                  f"  > {q}" for q in (src if isinstance(src, list)
                                                       else [src]))
                              for says, src in trace.context_sources) + "\n")
    drops = criteria_drops(text)
    if drops:
        body += ("\n## Base criteria dropped\n\n"
                 "Check that each passage says the solicitation does not use the "
                 "criterion.\n\n"
                 + "\n".join(f"- {i}: {why}" for i, why in drops) + "\n")
    body += extra
    if revising and notes_path.exists():
        body = notes_path.read_text().rstrip("\n") + "\n\n---\n\n" + body
    notes_path.write_text(body)
    return notes_path


def requirement_list(chat_fn, model, solicitation_text, num_ctx=None, headings=()):
    """(items, failure): the solicitation's requirements as numbered items, then
    one item per template heading. `failure` says why the model's list is
    missing, when the call fails or returns too short a list; the template's items
    are kept either way. A failure does not stop the draft."""
    prompt = requirements.LIST_PROMPT.format(text=solicitation_text)
    failure = None
    try:
        reply = chat_fn(model, requirements.LIST_SYSTEM, prompt,
                        timeout=CALL_TIMEOUT, num_ctx=num_ctx)
    except ProviderError as e:
        items, failure = [], f"the call failed ({e})"
    else:
        items = requirements.parse_list(reply)
        if len(items) < requirements.MIN_ITEMS:
            items, failure = [], f"the model returned {len(items)} numbered item(s)"
    return items + requirements.template_items(headings, len(items) + 1), failure


def audit_requirements(chat_fn, model, items, cfg, local=False):
    """(rows, stray, failure, unreadable): how the merged config `cfg` scores each
    item. Items the first reply leaves out are asked for once more. `unreadable` is
    the last reply that could not be read, kept so the failure can be diagnosed."""
    rows, stray, failure, unreadable = [], [], None, None
    todo = items
    for _ in range(2):
        prompt = requirements.audit_prompt(todo, cfg)
        try:
            reply = chat_fn(model, requirements.AUDIT_SYSTEM, prompt,
                            timeout=CALL_TIMEOUT,
                            num_ctx=local_num_ctx(prompt) if local else None)
        except ProviderError as e:
            failure = f"the audit call failed ({e})"
            break
        entries = requirements.parse_audit(reply)
        if entries is None:
            failure, unreadable = "the audit reply had no readable list", reply
            continue
        new, s = requirements.account(items, entries, cfg)
        stray += [x for x in s if x not in stray]
        rows = requirements.merge_rows(rows, new) if rows else new
        failure = None
        left = set(requirements.missing(rows))
        if not left:
            break
        todo = [it for it in items if it[0] in left]
    if not rows:
        rows, _ = requirements.account(items, [], cfg)
    return rows, stray, failure, unreadable


def main():
    ap = argparse.ArgumentParser(
        description="Draft a reviewer config from a solicitation, or revise one's "
                    "section mapping from a dry run.")
    ap.add_argument("solicitation", nargs="*",
                    help="The solicitation (.pdf, .docx, .md, .txt) to draft from; "
                         "give several files if it is split across documents")
    ap.add_argument("--out", metavar="CONFIG", help="Where to write the new config")
    ap.add_argument("--revise", metavar="CONFIG",
                    help="Revise this config's section mapping instead of drafting")
    ap.add_argument("--proposal", metavar="DRAFT",
                    help="The proposal draft: dry-run the config against it")
    ap.add_argument("--pages", metavar="FIRST-LAST",
                    help="Send only these pages of a PDF solicitation "
                         "(one file only)")
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help=f"Model to use (default: {DEFAULT_MODEL!r})")
    ap.add_argument("--force", action="store_true",
                    help="Overwrite an existing --out config, and draft even when a "
                         "config in configs/ names the same solicitation number")
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--base", metavar="NAME",
                     help="Extend configs/agencies/NAME.yaml instead of detecting "
                          "the sponsor (e.g. nsf)")
    grp.add_argument("--no-base", action="store_true",
                     help="Draft a full config without a sponsor base")
    ap.add_argument("--template", metavar="FILE", action="append", default=[],
                    help="The sponsor's proposal template (the outline a proposal "
                         "must follow). It is read as part of the solicitation, and "
                         "each of its section headings is added, word for word, to "
                         "the requirement list (repeatable)")
    ap.add_argument("--no-requirements", action="store_true",
                    help="Skip the requirement list and its audit (two model calls)")
    ap.add_argument("--exclude-example", metavar="NAME", action="append", default=[],
                    choices=[p.name for p in EXAMPLES],
                    help="Leave this example config out of the prompt, to test "
                         "drafting for the solicitation it was written for "
                         "(repeatable; full-config drafts only)")
    args = ap.parse_args()

    revising = bool(args.revise)
    if revising:
        if args.solicitation or args.out:
            sys.exit("--revise takes a config and --proposal only.")
        if not args.proposal:
            sys.exit("--revise needs --proposal DRAFT to dry-run against.")
        out = Path(args.revise).expanduser()
        if not out.exists():
            sys.exit(f"{out} does not exist.")
    else:
        if not args.solicitation or not args.out:
            sys.exit("Give a SOLICITATION and --out CONFIG (or use --revise).")
        out = Path(args.out).expanduser()
        if out.exists() and not args.force:
            sys.exit(f"{out} already exists. Pass --force to overwrite it, or "
                     f"--revise {out} --proposal DRAFT to fix its mapping.")
        if out.suffix not in (".yaml", ".yml"):
            sys.exit("--out should end in .yaml.")
        if not out.parent.is_dir():
            sys.exit(f"{out.parent} is not a directory.")
    proposal = Path(args.proposal).expanduser() if args.proposal else None
    if proposal and not proposal.exists():
        sys.exit(f"{proposal} does not exist.")

    try:
        draft_prompt, revise_prompt, extend_prompt = load_prompts(PROMPT_DOC.read_text())
    except DraftError as e:
        sys.exit(str(e))
    schema = SCHEMA_DOC.read_text()

    pcfg = provider_cfg(EXAMPLES)
    pname, bare = providers.split_model_ref(args.model,
                                            providers.known_provider_names(pcfg))
    providers.load_dotenv()
    try:
        chat_fn = providers.make_chat_fn(pcfg, pname)
        local = providers.provider_spec(pcfg, pname).get("kind", "ollama") == "ollama"
    except ProviderError as e:
        sys.exit(str(e))

    solicitation_text = None
    revise_check = None
    base = None
    req_items, req_failed, template_notes = [], None, []
    if revising:
        config_text = out.read_text()
        try:
            old_child = yaml.safe_load(config_text)
            cfg = config_loader.load_config(out)
        except (yaml.YAMLError, config_loader.ConfigError) as e:
            sys.exit(f"{out} is not a valid config: {e}")
        merged_text = None
        if isinstance(old_child, dict) and old_child.get("extends"):
            merged_text = yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True)
        whole_text = extract_text(proposal)
        revise_check = revise_validator(old_child, whole_text, cfg.get("stop_marker"))
        errors, _ = check_config(cfg)
        if errors:
            sys.exit(f"{out} has problems to fix by hand first:\n- " + "\n- ".join(errors))
        report, full_text = run_dry_run(cfg, proposal)
        print(f"Dry run before revising:\n\n{report}", file=sys.stderr)
        prompt = revise_user_prompt(revise_prompt, report, config_text,
                                    heading_lines(full_text), schema,
                                    merged_text=merged_text)
        what = f"Revising the section mapping of {out.name}"
    else:
        templates = [Path(a).expanduser() for a in args.template]
        sols = [Path(a).expanduser() for a in args.solicitation]
        sols += [tp for tp in templates
                 if tp.resolve() not in {s.resolve() for s in sols if s.exists()}]
        for sol in sols:
            if not sol.exists():
                sys.exit(f"{sol} does not exist.")
        if args.pages and len(sols) > 1:
            sys.exit("--pages works with a single solicitation file. Extract the "
                     "pages you need into separate files instead.")
        sol_texts = [(sol.name, read_solicitation(sol, args.pages)) for sol in sols]
        size = sum(len(t) for _, t in sol_texts)
        if size > MAX_SOLICITATION_CHARS:
            sys.exit(f"The solicitation is {size:,} characters, over the "
                     f"{MAX_SOLICITATION_CHARS:,} limit. Send only the parts that "
                     f"describe the program, the required outline and the evaluation "
                     f"criteria (--pages FIRST-LAST for a single PDF).")
        solicitation_text = "\n\n".join(t for _, t in sol_texts)
        numbers = solicitation_numbers("\n".join(t[:PROPOSE_CHARS] for _, t in sol_texts))
        if not numbers:
            print("No solicitation number found at the start of the solicitation, so "
                  "configs/ was not checked for a config already drafted from it.",
                  file=sys.stderr)
        else:
            existing = configs_naming(numbers, config_loader.CONFIGS_DIR)
            if existing:
                names = ", ".join(str(p.relative_to(config_loader.CONFIGS_DIR.parent))
                                  for p in existing)
                found = (f"{names} already "
                         f"{'names' if len(existing) == 1 else 'name'} "
                         f"{', '.join(numbers)}.")
                if not args.force:
                    which = "it is" if len(existing) == 1 else "one of them is"
                    sys.exit(f"{found} If {which} for this proposal, review with it, and "
                             "fix its mapping with --revise CONFIG --proposal DRAFT. If "
                             "this proposal needs its own config, for example for a "
                             "different focus area, pass --force to draft one.")
                print(f"{found} Drafting a new config anyway (--force).", file=sys.stderr)
        if args.no_base:
            reason = "--no-base"
        elif args.base:
            base = f"agencies/{args.base.removesuffix('.yaml')}.yaml"
            if not (config_loader.CONFIGS_DIR / base).is_file():
                sys.exit(f"No base config {config_loader.CONFIGS_DIR / base}.")
            reason = "--base"
        else:
            base, reason = detect_sponsor(solicitation_text)
        if base:
            print(f"Base: {base} ({reason})", file=sys.stderr)
            prompt = extend_user_prompt(extend_prompt, sol_texts,
                                        config_loader.CONFIGS_DIR / base,
                                        None, schema)
        else:
            print(f"No base: {reason}; drafting a full config.", file=sys.stderr)
            if args.exclude_example:
                print("Leaving out example(s): " + ", ".join(args.exclude_example),
                      file=sys.stderr)
            prompt = draft_user_prompt(draft_prompt, sol_texts, EXAMPLES, schema,
                                       excluded=args.exclude_example)
        what = (f"Drafting {out.name} from {', '.join(s.name for s in sols)} "
                f"({size:,} characters)")
        if not args.no_requirements:
            texts = dict(sol_texts)
            headings = []
            for tp in templates:
                hs, note = requirements.template_headings(texts[tp.name])
                headings += [h for h in hs if h not in headings]
                if note:
                    template_notes.append(f"{tp.name}: {note}")
                    print(f"  Template {tp.name}: {note}.", file=sys.stderr)
            print(f"Listing what the solicitation requires, with {args.model} ...",
                  file=sys.stderr)
            req_items, req_failed = requirement_list(
                chat_fn, bare, solicitation_text,
                num_ctx=local_num_ctx(solicitation_text) if local else None,
                headings=headings)
            if req_failed:
                print(f"  No list from the model: {req_failed}.", file=sys.stderr)
            if req_items:
                print(f"  {len(req_items)} items, {len(headings)} of them template "
                      "headings.", file=sys.stderr)
                prompt += ("\n\n" + requirements.DRAFT_NOTE + "\n\n"
                           + attach("reviewer expectations (list)",
                                    requirements.format_items(req_items)))
            else:
                print("  Drafting without a list.", file=sys.stderr)

    print(f"{what} with {args.model}. This usually takes a few minutes ...",
          file=sys.stderr)
    def ask(user_prompt):
        return ask_for_config(
            chat_fn, bare, user_prompt,
            num_ctx=local_num_ctx(user_prompt) if local else None,
            solicitation_text=solicitation_text, validate=revise_check, base=base)

    def build(text, warnings):
        """The reply as written: section headings turned into patterns (on a
        revise) and the cap fitted to the largest mapped section."""
        if revising:
            try:
                reply_child = yaml.safe_load(text)
            except yaml.YAMLError:
                reply_child = None
            text = apply_section_headings(
                text, draft_for_reply(reply_child, whole_text, cfg.get("stop_marker")))
        if proposal:
            text, cap_note = fit_cap(text, proposal)
            if cap_note:
                warnings = warnings + [cap_note]
        return text, warnings

    try:
        text, notes, warnings, trace = ask(prompt)
    except ProviderError as e:
        sys.exit(str(e))
    except DraftError as e:
        raw = out.with_name(out.stem + ".raw.txt")
        if len(e.args) > 1:
            raw.write_text(e.args[1])
            sys.exit(f"{e.args[0]}\nThe last reply is in {raw}.")
        sys.exit(str(e))
    if not revising:
        text = copy_base(text)
    text, warnings = build(text, warnings)

    if revising:
        # One more call when the revised mapping still leaves rows unresolved;
        # the reply with fewer bad rows is kept, the second on a tie.
        report1 = run_dry_run(merged_from_text(text), proposal)[0]
        rows = bad_rows(report1)
        if rows:
            print(f"  The revised config leaves {len(rows)} row(s) unresolved; "
                  "asking once more:", file=sys.stderr)
            for r in rows:
                print(f"    {r}", file=sys.stderr)
            try:
                again = ask(revise_retry_prompt(revise_prompt, text, report1, rows,
                                                  heading_lines(full_text), schema))
            except (ProviderError, DraftError) as e:
                print(f"  The second reply is unusable ({e.args[0] if e.args else e}); "
                      "keeping the first.", file=sys.stderr)
                again = None
            if again:
                t2, n2, w2, tr2 = again
                t2, w2 = build(t2, w2)
                rows2 = bad_rows(run_dry_run(merged_from_text(t2), proposal)[0])
                if len(rows2) <= len(rows):
                    text, notes, warnings, trace = t2, n2, w2, tr2
                    print(f"  Keeping the second reply ({len(rows2)} row(s) "
                          "unresolved).", file=sys.stderr)
                else:
                    print(f"  Keeping the first reply; the second left "
                          f"{len(rows2)} row(s) unresolved.", file=sys.stderr)
    if revising:
        backup = out.with_name(out.name + ".bak")
        shutil.copyfile(out, backup)
        print(f"Kept the previous version as {backup.name}", file=sys.stderr)
    extra, req_line = "", None
    if not revising and not args.no_requirements:
        if req_items:
            print(f"Checking how the config scores each of the {len(req_items)} "
                  "items ...", file=sys.stderr)
            rows, stray, audit_failed, unreadable = audit_requirements(
                chat_fn, bare, req_items, merged_from_text(text), local=local)
            extra = requirements.notes_section(rows, stray)
            if req_failed:
                extra += (f"The model's list could not be made ({req_failed}); "
                          "the items above are the template's headings only.\n")
            for n_ in template_notes:
                extra += f"Template {n_}.\n"
            if audit_failed:
                extra += f"The audit was incomplete: {audit_failed}.\n"
            if unreadable:
                raw = out.with_name(out.stem + ".audit.txt")
                raw.write_text(unreadable)
                extra += f"The unreadable audit reply is in {raw.name}.\n"
            n = {s: sum(r["status"] == s for r in rows)
                 for s in ("not scored", "check", "not accounted")}
            req_line = (f"requirements: {n['not scored']} not scored, {n['check']} to "
                        f"check, {n['not accounted']} not accounted for, of "
                        f"{len(rows)}; read \"Requirements\" in the notes")
        else:
            extra = requirements.notes_section([], failed=req_failed)
            req_line = f"requirements: no list ({req_failed}); check by hand"
    if revising:
        text = carry_solicitation_line(out.read_text(), text)
    else:
        text = solicitation_line(numbers) + text
    notes_path = write_outputs(out, text, notes, args.model, trace,
                               revising=revising, extra=extra)
    print(f"Wrote {out} and {notes_path.name}", file=sys.stderr)
    if req_line:
        print(f"  check: {req_line}", file=sys.stderr)
    for w in warnings + (trace.errors if trace else []):
        print(f"  check: {w}", file=sys.stderr)
    for name in (trace.ours if trace else []):
        print(f"  check: weight chosen by the model: {name}", file=sys.stderr)
    for cid, _ in criteria_drops(text):
        print(f"  check: base criterion dropped: {cid}", file=sys.stderr)

    if proposal:
        report, _ = run_dry_run(merged_from_text(text), proposal)
        print(f"\nDry run against {proposal.name}:\n\n{report}")
        unread = re.search(r"(?m)^Sections no criterion reads.*$", report)
        if unread:
            with notes_path.open("a") as f:
                f.write("\n## Sections no criterion reads\n\n"
                        f"From the dry run against {proposal.name}: {unread.group(0)}\n\n"
                        "Check that each holds nothing a criterion asks about, "
                        "such as references or front matter.\n")
        print("If any criterion shows `NO` or an implausible word count, run:\n"
              f"  python draft_config.py --revise {shlex.quote(str(out))} "
              f"--proposal {shlex.quote(str(proposal))}")
    elif base:
        print("\nNext: read any `check:` lines above, and the \"Requirements\", "
              "\"Trace check failures\", \"Weights we chose\", \"Program context "
              "sources\" and \"Base criteria dropped\" sections of "
              f"{notes_path.name}, then dry-run it:\n"
              f"  python proposal_reviewer.py DRAFT --config {shlex.quote(str(out))} "
              "--dry-run\n"
              "If a criterion shows `NO` or an implausible word count, run:\n"
              f"  python draft_config.py --revise {shlex.quote(str(out))} "
              "--proposal DRAFT")
    else:
        print("\nNext: check the criteria and points against the solicitation "
              f"(the table is in {notes_path.name}), and read its \"Requirements\" "
              "section, then dry-run it:\n"
              f"  python proposal_reviewer.py DRAFT --config {shlex.quote(str(out))} "
              "--dry-run\n"
              "If a criterion shows `NO` or an implausible word count, run:\n"
              f"  python draft_config.py --revise {shlex.quote(str(out))} "
              "--proposal DRAFT")


if __name__ == "__main__":
    main()
