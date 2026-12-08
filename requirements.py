"""The solicitation's requirements, and how a drafted config accounts for each.

Drafting misses some of a solicitation's requirements, and which ones changes from
run to run. Prompt rules cannot make a sampled step reliable, so a missed
requirement is made visible instead, for the person who checks each config once:

1. `LIST_PROMPT` asks the model for everything a reviewer would expect a proposal
   to contain. `parse_list` numbers the items itself (R1, R2, ...), since the
   model's own numbering may restart or repeat.
   The sponsor's proposal template, when given (`--template`), adds one item per
   section heading, copied word for word by `template_headings`: the model may
   shorten a heading ("Risk Mitigation/Contingency Plans and Alternative
   Approaches" came back without its last three words in 2 of 3 lists).
2. The list is attached to the drafting prompt (`DRAFT_NOTE`).
3. `AUDIT_PROMPT` gives the model the list and the drafted config and asks, for
   each item, which criterion or keyword scores it, with the words that do, or
   why nothing does. `account` checks each answer against the config: the named
   criterion or keyword must exist and the quoted words must be in it.
4. `notes_section` writes the result as a table for the notes, so that the person
   reads each item beside what scores it.

Every case `account` distinguishes:

| Case | Reply for an item                                   | Status        |
|------|-----------------------------------------------------|---------------|
| A1   | scored_by names a criterion; words in its look_for  | scored        |
| A2   | scored_by names a criterion; words not in look_for  | check         |
| A3   | scored_by names no criterion or keyword             | check         |
| A4   | scored_by names a keyword; words in label/pattern   | scored        |
| A5   | not_scored with a reason                            | not scored    |
| A6   | no entry for the item                               | not accounted |
| A7   | entry for an item not on the list                   | ignored, noted|
| A8   | both scored_by and not_scored, or neither           | check         |
| A9   | more than one entry for an item                     | first is used |
| A10  | a criterion's words shorter than MIN_WORDS words    | check         |
"""
import re

import yaml

MIN_ITEMS = 5      # a list shorter than this is taken as a failed call
MIN_WORDS = 2      # words quoted from a criterion's look_for

LIST_PROMPT = """Below is a funding solicitation. List everything a reviewer would expect a proposal to contain or address: requirements, stated preferences, the sections the proposal template asks for, and program activities the team will take part in.

Give a numbered list, one requirement per line, each followed by the solicitation's own words it rests on, in quotes.

SOLICITATION:
{text}"""

LIST_SYSTEM = "You read funding solicitations carefully."

DRAFT_NOTE = (
    "Also attached is a list, written from a first reading of this solicitation, "
    "of what a reviewer would expect a proposal to contain or address. Make sure the "
    "config scores each item on it that a reviewer would judge in the proposal: "
    "through a criterion's look_for (a base criterion's or one you add) or a keyword. "
    "Items about forms, formatting, submission or administration need no criterion. "
    "The quotes in this list are shortened, and some join passages with ...; do not "
    "copy them into source. Copy every source quote from the solicitation itself, "
    "each one a single continuous passage.")

AUDIT_SYSTEM = "You check grant-review configurations against a list of requirements."

AUDIT_PROMPT = """Below are a list of what a funding solicitation expects a proposal to contain (items R1, R2, ...) and the criteria and keywords of a review configuration written for it.

For every item on the list, say how the configuration scores it:
- `scored_by`: the `id` of the criterion (or its `name` if it has no id) whose `look_for` asks for this item, or `"keyword: <label>"` (in quotes) for a keyword. Give `words`: the words of that look_for, or of the keyword's label, that ask for it, copied exactly ({min_words} or more words for a criterion).
- `not_scored`: if no criterion or keyword asks for it, say why in a few words (for example: submission format, administrative, scored from a separate document, or missing from the configuration).

Name a criterion only when its look_for asks for this item itself, not for the broader topic it belongs to. Answer for every item, in order, in a single ```yaml block, as a list:

```yaml
- item: R1
  scored_by: "arpah.merit"
  words: "major technical risks identified"
- item: R2
  scored_by: "keyword: Data management plan"
  words: "Data management plan"
- item: R3
  not_scored: "submission format"
```

{list_name}:
{items}

CONFIGURATION:
{config}"""

_ITEM = re.compile(r"^\s*(?:[-*]\s*)?\**\s*(\d+)\s*[.)]\**\s+(.*\S)")
_FENCE = re.compile(r"```ya?ml[ \t]*\n(.*?)```", re.S | re.I)


def parse_list(text):
    """The numbered items of a requirement list, as [(id, text)] with ids R1, R2,
    ... in the order given. A wrapped line joins the item above it; lines before
    the first item, and headings between items, are left out."""
    items = []
    for line in (text or "").splitlines():
        m = _ITEM.match(line)
        if m:
            items.append(m.group(2).strip())
        elif items and line.strip() and not line.lstrip().startswith("#") \
                and line.startswith((" ", "\t")):
            items[-1] += " " + line.strip()
    return [(f"R{i}", t) for i, t in enumerate(items, 1)]


MAX_HEADINGS = 60
_SKIP_HEADINGS = {"table of contents", "contents"}
_ATX = re.compile(r"^#{1,6}\s+(.*)$")
_CAPS = re.compile(r"^\s*(?:(?:\d+(?:\.\d+)*|[A-Z])[.)]\s+)?([A-Z][A-Z0-9/&,()'’\- ]{5,118}[A-Z)])\s*(?:\d+)?\s*$")


def _clean_heading(s):
    s = re.sub(r"\[([^\]]*)\]\{[^}]*\}", r"\1", s)   # [text]{.smallcaps}
    s = re.sub(r"\{[#.][^}]*\}", "", s)            # pandoc attributes
    s = re.sub(r"[*_`\\]", "", s)
    return re.sub(r"\s+", " ", s).strip(" .:-")


def template_headings(text):
    """(headings, note): the section headings of a proposal template, in order,
    each once. Markdown headings (a .docx or .md template) are used when there are
    any; otherwise lines in capitals of two or more words (a PDF template), with
    an optional number or letter in front. `note` says when none were found or
    the list was cut at MAX_HEADINGS."""
    lines = (text or "").splitlines()
    atx = [m.group(1) for m in map(_ATX.match, lines) if m]
    if atx:
        raw = atx
    else:
        raw = [m.group(1) for m in map(_CAPS.match, lines)
               if m and len(re.findall(r"[A-Z]{2,}", m.group(1))) >= 2]
    out, seen = [], set()
    for h in raw:
        h = _clean_heading(h)
        key = _flat(h)
        if len(key) < 3 or key in _SKIP_HEADINGS or key in seen:
            continue
        seen.add(key)
        out.append(h)
    note = None
    if not out:
        note = "no section headings were found in the template"
    elif len(out) > MAX_HEADINGS:
        note = (f"the template has {len(out)} headings; the first {MAX_HEADINGS} "
                "were added")
        out = out[:MAX_HEADINGS]
    return out, note


def template_items(headings, start=1):
    """List items for template headings, numbered on from `start`."""
    return [(f"R{i}", f'The proposal template asks for a section: "{h}"')
            for i, h in enumerate(headings, start)]


def format_items(items):
    return "\n".join(f"{rid}. {t}" for rid, t in items)


def audit_prompt(items, cfg, list_name="REQUIREMENTS"):
    return AUDIT_PROMPT.format(min_words=MIN_WORDS, list_name=list_name,
                               items=format_items(items), config=config_digest(cfg))


def config_digest(cfg):
    """The criteria and keywords of a merged config, as YAML: what the audit reads."""
    crits = [{k: c[k] for k in ("id", "name", "look_for") if c.get(k)}
             for c in cfg.get("criteria") or []]
    kws = [{k: kw[k] for k in ("label", "pattern") if kw.get(k)}
           for kw in cfg.get("keywords") or [] if isinstance(kw, dict)]
    return yaml.safe_dump({"criteria": crits, "keywords": kws}, sort_keys=False,
                          allow_unicode=True, width=100)


_FIELD = re.compile(r"^(\s*(?:-\s+)?(?:item|scored_by|not_scored|words)\s*:\s+)(.*\S)\s*$")


def _quote_fields(body):
    """Quote each field value that is not already quoted. A model writes
    `scored_by: keyword: X`, which is not valid YAML; quoted, it reads as meant."""
    out = []
    for line in body.splitlines():
        m = _FIELD.match(line)
        if m and not m.group(2).startswith(("'", '"')):
            line = m.group(1) + "'" + m.group(2).replace("'", "''") + "'"
        out.append(line)
    return "\n".join(out)


def parse_audit(reply):
    """The audit reply's list of entries, or None when it has no readable list.
    A block that does not parse is read again with its field values quoted."""
    blocks = _FENCE.findall(reply or "")
    for body in sorted(blocks, key=len, reverse=True) or [reply or ""]:
        for text in (body, _quote_fields(body)):
            try:
                data = yaml.safe_load(text)
            except yaml.YAMLError:
                continue
            if isinstance(data, list) and all(isinstance(e, dict) for e in data):
                return data
    return None


def _flat(text):
    return " ".join(re.findall(r"[a-z0-9]+", str(text or "").casefold()))


def _contains(hay, words):
    w = _flat(words)
    return bool(w) and f" {w} " in f" {_flat(hay)} "


def _find(cfg, ref):
    """(kind, label, haystack) for a scored_by reference, or None."""
    ref = str(ref or "").strip()
    m = re.match(r"(?i)keywords?\s*:\s*(.+)", ref)
    if m:
        want = _flat(m.group(1))
        for kw in cfg.get("keywords") or []:
            if isinstance(kw, dict) and want in (_flat(kw.get("label")),
                                                 _flat(kw.get("pattern"))):
                hay = f"{kw.get('label', '')} {re.sub(r'[^A-Za-z0-9]+', ' ', str(kw.get('pattern', '')))}"
                return "keyword", kw.get("label") or kw.get("pattern"), hay
        return None
    for c in cfg.get("criteria") or []:
        if ref and (str(c.get("id", "")) == ref or _flat(c.get("name")) == _flat(ref)):
            return "criterion", c.get("id") or c.get("name"), c.get("look_for", "")
    return None


def account(items, entries, cfg):
    """One row per list item: dict(id, text, status, by, words, why).

    status is "scored", "not scored", "check" or "not accounted"; see the case table
    in the module docstring. Returns (rows, stray), where stray lists the item ids
    the reply gave that are not on the list."""
    known = {rid for rid, _ in items}
    first, stray = {}, []
    for e in entries or []:
        rid = str(e.get("item", "")).strip().upper()
        if re.fullmatch(r"\d+", rid):
            rid = "R" + rid
        if rid not in known:
            stray.append(rid or "?")                       # A7
        elif rid not in first:
            first[rid] = e                                 # A9: the first is used
    rows = []
    for rid, text in items:
        row = {"id": rid, "text": text, "by": "", "words": "", "why": ""}
        e = first.get(rid)
        if e is None:
            row["status"] = "not accounted"                # A6
        elif bool(e.get("scored_by")) == bool(e.get("not_scored")):
            row["status"] = "check"                        # A8
            row["why"] = "the reply gives both scored_by and not_scored, or neither"
        elif e.get("not_scored"):
            row["status"], row["why"] = "not scored", str(e["not_scored"])  # A5
        else:
            row["by"], row["words"] = str(e["scored_by"]), str(e.get("words") or "")
            found = _find(cfg, e["scored_by"])
            if not found:
                row["status"] = "check"                    # A3
                row["why"] = f"the config has no criterion or keyword {row['by']!r}"
            else:
                kind, label, hay = found
                row["by"] = f"keyword: {label}" if kind == "keyword" else str(label)
                if kind == "criterion" and len(_flat(row["words"]).split()) < MIN_WORDS:
                    row["status"] = "check"                # A10
                    row["why"] = (f"the quoted words are fewer than {MIN_WORDS}; "
                                  "check that the criterion asks for this item")
                elif _contains(hay, row["words"]):
                    row["status"] = "scored"               # A1, A4
                else:
                    row["status"] = "check"                # A2
                    row["why"] = (f"the quoted words are not in {row['by']}'s "
                                  + ("label" if kind == "keyword" else "look_for"))
        rows.append(row)
    return rows, stray


def missing(rows):
    return [r["id"] for r in rows if r["status"] == "not accounted"]


def merge_rows(rows, more):
    """Rows from a follow-up audit replace the not-accounted rows they cover."""
    by_id = {r["id"]: r for r in more if r["status"] != "not accounted"}
    return [by_id.get(r["id"], r) if r["status"] == "not accounted" else r
            for r in rows]


def _cell(s):
    return str(s).replace("|", "/").replace("\n", " ").strip()


def notes_section(rows, stray=(), failed=None):
    """The notes' "Requirements" section: every item and how the config scores it."""
    out = ["\n## Requirements\n"]
    if failed:
        out.append(f"The requirement list could not be made: {failed}. Check the "
                   "config against the solicitation by hand.\n")
        return "\n".join(out) + "\n"
    counts = {s: sum(r["status"] == s for r in rows)
              for s in ("scored", "not scored", "check", "not accounted")}
    out.append(
        f"A first reading of the solicitation found {len(rows)} things a reviewer "
        f"would expect. Scored: {counts['scored']}. Not scored: {counts['not scored']}. "
        f"To check: {counts['check']}. Not accounted for: {counts['not accounted']}.\n\n"
        "Read the \"Not scored\" and \"To check\" lists first. An item a reviewer "
        "would judge in the proposal that no criterion asks for is a gap in the "
        "config: add it to a criterion's `look_for`, or add a criterion. For a "
        "scored item, check that the quoted words ask for the item itself, not only "
        "its broader topic.\n")
    groups = [("Not accounted for", "not accounted"), ("To check", "check"),
              ("Not scored", "not scored")]
    for title, status in groups:
        sel = [r for r in rows if r["status"] == status]
        if sel:
            out.append(f"### {title}\n")
            out += [f"- {r['id']}. {_cell(r['text'])}"
                    + (f"  \n  {r['by']}: \"{_cell(r['words'])}\"" if r["by"] else "")
                    + (f"  \n  ({_cell(r['why'])})" if r["why"] else "")
                    for r in sel]
            out.append("")
    sel = [r for r in rows if r["status"] == "scored"]
    if sel:
        out.append("### Scored\n")
        out.append("| Item | Requirement | Scored by | Words |")
        out.append("|---|---|---|---|")
        out += [f"| {r['id']} | {_cell(r['text'])} | {_cell(r['by'])} | "
                f"{_cell(r['words'])} |" for r in sel]
        out.append("")
    if stray:
        out.append(f"The audit also answered for items not on the list, ignored: "
                   f"{', '.join(stray)}.\n")
    return "\n".join(out) + "\n"
