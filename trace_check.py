"""Check that a drafted config traces to the solicitation it was drafted from.

Every criterion carries a `source` quote that must appear in the solicitation, and a
published point value must appear in that quote. See docs/superpowers/specs/
2026-12-07-agency-base-configs-design.md, section 6.
"""
import re
import unicodedata
from dataclasses import dataclass, field

import yaml

# Tuned 2026-12-07 on 40 correct and 40 wrong quotes from NSF, NIH, DOE SC, CDMRP, Gates,
# Simons, Sloan and RWJF solicitations, matched through strip_page_furniture and
# quote_found against pdftotext -layout text. Correct quotes passed 37 of 40 at gaps 0, 1,
# 2 and 3, and wrong quotes passed 0 of 40; at gap 6, 6 wrong quotes passed (5-word
# omissions). Gaps 0 to 3 tie on that data; 3 is the smallest that keeps the unit
# fixtures (an inline 3-token header, a 2-token skip). A table cell that -layout
# interleaves with its neighbour column is matched through read_columns (added
# 2026-12-08). Known misses: a running header over 120
# characters (a long Chrome print title, NSF), and a Chrome print title that mentions
# criteria or points (NIH), which strip_page_furniture keeps. All become `trace: unverified`.
MAX_GAP = 3
MIN_WORDS, MAX_WORDS = 8, 60
# An rfa_context statement and its quote must both match, so a short complete
# sentence ("Applications must not include preliminary data.") is safe to accept.
MIN_CONTEXT_WORDS = 5
BASES = ("published", "split", "ours")
MAPPING_KEYS = {"section", "sections", "group"}

_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"',
                         "–": "-", "—": "-", "−": "-"})


def normalize(text, keep_line_hyphens=False):
    """Casefolded text with whitespace collapsed. A hyphen at a line break is
    taken as a word broken across the line ("pro-\nposal") unless
    `keep_line_hyphens`, which keeps it for a compound ("high-\nquality")."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("­", "")
    text = re.sub(r"-\n\s*", "-" if keep_line_hyphens else "", text)
    text = text.translate(_QUOTES).replace(" ", " ")
    return re.sub(r"\s+", " ", text.casefold()).strip()


def _tokens(norm):
    return re.findall(r"\w+", norm)


NEGATIONS = frozenset({"not", "no", "nor", "never", "without", "except", "unless",
                       "neither", "none", "cannot", "nobody", "nothing"})


def quote_found(quote, norm_text, max_gap=MAX_GAP):
    """Exact match on token boundaries, else an in-order match that skips at most
    `max_gap` text tokens in total, none of them a negation word."""
    nq = normalize(quote)
    if not nq:
        return False
    if re.search(rf"(?<!\w){re.escape(nq)}(?!\w)", norm_text):
        return True
    q = _tokens(nq)
    if not q:
        return False
    t = _tokens(norm_text)
    pos = {}
    for i, w in enumerate(t):
        pos.setdefault(w, []).append(i)
    for start in pos.get(q[0], []):
        cur, budget = start, max_gap
        for w in q[1:]:
            nxt = next((p for p in pos.get(w, []) if p > cur), None)
            if nxt is None:
                break
            skipped = t[cur + 1:nxt]
            if len(skipped) > budget or NEGATIONS.intersection(skipped):
                break
            budget -= len(skipped)
            cur = nxt
        else:
            return True
    return False


FURNITURE_MAX_CHARS = 120
_KEEP = re.compile(r"point|pts|%|criteri", re.I)
_PAGE_NO = re.compile(r"^\s*(?:(?:page\s+)?\d+(?:\s+of\s+\d+)?|-\s*\d+\s*-)\s*$", re.I)


def strip_page_furniture(text):
    """Drop running headers, footers and bare page numbers from extracted text.

    Pages are split on form feed (pdftotext emits one per page). A line under
    FURNITURE_MAX_CHARS characters that appears on 3 or more pages, compared with
    digits masked so that "Page 7" and "Page 8" match, is page furniture, unless it
    mentions points, criteria or a negation word (masking digits would merge
    "Criterion 1 (40 points)" with "Criterion 2 (30 points)", and a removed "Do not
    fund duplicates." would stop vetoing). Lines that are only a page number go too.
    Text with no form feed keeps everything but bare page-number lines."""
    def key(ln):  # layout padding is not content; digits are masked
        return re.sub(r"\d+", "#", re.sub(r"\s+", " ", ln.strip()))

    def furniture_candidate(ln):
        k = key(ln)
        return (bool(k) and len(k) < FURNITURE_MAX_CHARS and not _KEEP.search(k)
                and not NEGATIONS.intersection(_tokens(k.casefold())))

    pages = text.split("\f")
    seen = {}
    for pg in pages:
        for k in {key(ln) for ln in pg.split("\n") if furniture_candidate(ln)}:
            seen[k] = seen.get(k, 0) + 1
    out = []
    for pg in pages:
        keep = [ln for ln in pg.split("\n")
                if not _PAGE_NO.match(ln)
                and not (furniture_candidate(ln) and seen.get(key(ln), 0) >= 3)]
        out.append("\n".join(keep))
    return "\f".join(out)


MIN_TABLE_LINES = 3
MIN_GUTTER = 2


def read_columns(text):
    """`text` with side-by-side columns read one after another.

    pdftotext -layout keeps a table's cells side by side, so a cell's text reaches
    the matcher interleaved line by line with its neighbours'. In each block of at
    least MIN_TABLE_LINES consecutive non-blank lines, a gutter is a run of at least
    MIN_GUTTER character positions that are blank on every line of the block, with
    text on both sides. A block with gutters is cut at them and each column is read
    top to bottom; a block without one (prose) is left as it is. Only the order of
    the text changes, so a quote still has to match the solicitation's own words."""
    pages = []
    for page in text.split("\f"):
        lines, out, block = page.split("\n"), [], []

        def flush():
            out.extend(_columns(block) if len(block) >= MIN_TABLE_LINES else block)
            block.clear()

        for ln in lines:
            if ln.strip():
                block.append(ln.rstrip())
            else:
                flush()
                out.append(ln)
        flush()
        pages.append("\n".join(out))
    return "\f".join(pages)


def _columns(block):
    width = max(len(ln) for ln in block)
    blank = [all(i >= len(ln) or ln[i] == " " for ln in block) for i in range(width)]
    used = [i for i, b in enumerate(blank) if not b]
    cuts, run = [], 0
    for i in range(used[0], used[-1] + 1):
        if blank[i]:
            run += 1
        else:
            if run >= MIN_GUTTER:
                cuts.append(i)
            run = 0
    if not cuts:
        return block
    bounds = [0] + cuts + [width]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        out.extend(ln[a:b].strip() for ln in block if ln[a:b].strip())
    return out


@dataclass
class TraceResult:
    errors: list = field(default_factory=list)
    unverified: list = field(default_factory=list)
    ours: list = field(default_factory=list)
    unverified_overrides: list = field(default_factory=list)  # override ids
    unverified_drops: list = field(default_factory=list)      # dropped ids
    unverified_context: list = field(default_factory=list)    # "statement N", ...
    context_sources: list = field(default_factory=list)       # (says, source) pairs


# Words of rfa_context that may go without a `says` entry: joins and stray
# punctuation, not claims.
MAX_UNCOVERED_WORDS = 3


def _flat(text):
    return " ".join(re.findall(r"[a-z0-9]+", normalize(text)))


MAX_QUOTES = 3


def _found(quote, norms):
    """quote_found against any of the solicitation's normalized forms."""
    return any(quote_found(quote, n) for n in norms)


def _sentences_found_apart(quote, norms):
    """True when a quote not found as one passage is made of sentences that are
    each in the solicitation: passages joined from different places."""
    pieces = [s for s in re.split(r"(?<=[.;:])\s+|\s*\u2022\s*", quote)
              if len(s.split()) >= 4]
    return len(pieces) >= 2 and all(_found(s, norms) for s in pieces)


def source_problems(src, norms, min_words=MIN_WORDS):
    """Problems with a `source`: one quote, or a list of up to MAX_QUOTES quotes
    when the text rests on passages in different places. Each quote must be
    `min_words` to MAX_WORDS long and found in the solicitation."""
    single = isinstance(src, str)
    quotes = [src] if single else src
    if (not isinstance(quotes, list) or not quotes
            or any(not isinstance(q, str) or not q.strip() for q in quotes)):
        return ["no source quote"]
    if len(quotes) > MAX_QUOTES:
        return [f"source gives {len(quotes)} quotes; give at most {MAX_QUOTES} quotes"]
    problems = []
    for i, q in enumerate(quotes, 1):
        tag = "source" if single else f"source quote {i} of {len(quotes)}"
        n = len(q.split())
        if not min_words <= n <= MAX_WORDS:
            problems.append(f"{tag} is {n} words; it must be {min_words} to {MAX_WORDS}")
        elif not _found(q, norms):
            if single:
                msg = "source quote not found in the solicitation"
                if _sentences_found_apart(q, norms):
                    msg += ("; its sentences are in the solicitation but not next to "
                            "each other, so give them as a list of quotes")
            else:
                msg = f"{tag} not found in the solicitation"
            problems.append(msg)
    return problems


def source_text(src):
    """A `source` as one string, for finding a number in it."""
    return "\n".join(src) if isinstance(src, list) else str(src or "")


def check_context(child, norms, res):
    """Each statement of the child's own `rfa_context` must be one `says` entry
    of `rfa_context_sources`, with a `source` quote found in the solicitation.

    The check confirms that a quote exists, not that the statement stays within
    it: a narrower quote can still sit behind a broader claim. The notes list
    each pair so a reader can see that."""
    ctx = child.get("rfa_context")
    if not isinstance(ctx, str) or not ctx.strip():
        return
    entries = child.get("rfa_context_sources")
    if not isinstance(entries, list) or not entries:
        res.errors.append("rfa_context: no rfa_context_sources; give each statement "
                          "a quote from the solicitation")
        res.unverified_context.append("all statements")
        return
    remaining = f" {_flat(ctx)} "
    for i, e in enumerate(entries, 1):
        label = f"statement {i}"
        says = e.get("says") if isinstance(e, dict) else None
        src = e.get("source") if isinstance(e, dict) else None
        problems = []
        if not isinstance(says, str) or not says.strip():
            problems.append("no `says` text")
        else:
            flat = f" {_flat(says)} "
            if flat.strip() and flat in remaining:
                remaining = remaining.replace(flat, " ", 1)
            else:
                problems.append("its `says` text is not in rfa_context")
        problems += source_problems(src, norms, MIN_CONTEXT_WORDS)
        res.context_sources.append((str(says or ""),
                                    src if isinstance(src, list) else str(src or "")))
        if problems:
            res.errors.append(f"rfa_context {label}: " + "; ".join(problems))
            res.unverified_context.append(label)
    left = remaining.split()
    if len(left) > MAX_UNCOVERED_WORDS:
        res.errors.append("rfa_context: text with no entry in rfa_context_sources: "
                          + " ".join(left[:25]) + (" ..." if len(left) > 25 else ""))
        res.unverified_context.append("text without a source")


def _num(x):
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x)


def _has_number(n, text):
    return re.search(rf"(?<![\w])(?<!\d[.,]){re.escape(_num(n))}(?!\w)(?![.,]\d)", text) is not None


def check_trace(child, solicitation_text):
    body = strip_page_furniture(solicitation_text)
    norms = (normalize(body), normalize(body, keep_line_hyphens=True))
    cols = read_columns(body)
    if cols != body:    # tables, read column by column
        norms += (normalize(cols), normalize(cols, keep_line_hyphens=True))
    res = TraceResult()
    items = [(c.get("name", "?"), c, True) for c in child.get("criteria") or []]
    for cid, fields in (child.get("criteria_override") or {}).items():
        if set(fields) - MAPPING_KEYS - {"trace"}:
            items.append((str(cid), fields, False))

    is_new_by_name = {n: new for n, _, new in items}
    splits = {}
    for name, c, is_new in items:
        bad = False

        def err(msg):
            nonlocal bad
            bad = True
            res.errors.append(f"{name}: {msg}")

        src = c.get("source")
        for problem in source_problems(src, norms):
            err(problem)
        basis = c.get("points_basis")
        if basis is None:
            if is_new or "max" in c:
                err("missing points_basis")
        elif basis not in BASES:
            err(f"points_basis {basis!r} is not one of {', '.join(BASES)}")
        elif basis == "published":
            if "max" in c and src and not _has_number(c["max"], source_text(src)):
                err(f"max {_num(c['max'])} does not appear in the source")
        elif basis == "split":
            if not c.get("parent"):
                err("points_basis split needs a parent")
            else:
                splits.setdefault(c["parent"], []).append((name, c))
        elif basis == "ours":
            res.ours.append(name)
        if bad:
            (res.unverified if is_new else res.unverified_overrides).append(name)

    for parent, members in splits.items():
        if any("max" not in c for _, c in members):
            continue
        total = sum(c["max"] for _, c in members)
        for name, c in members:
            src = c.get("source")
            if src and not _has_number(total, source_text(src)):
                res.errors.append(f"{name}: parts of {parent!r} sum to {_num(total)}, "
                                  "which does not appear in the source")
                lst = res.unverified if is_new_by_name.get(name) else res.unverified_overrides
                if name not in lst:
                    lst.append(name)

    # Every drop is listed for a person, even one whose quote is found: a found
    # quote shows only that the passage exists, not that it says the sponsor's
    # standing criterion does not apply, and a dropped base criterion takes its
    # reviewed look_for out of every review of the proposal.
    for d in child.get("criteria_drop") or []:
        if not isinstance(d, dict):
            continue
        src = d.get("source")
        if src:
            quotes = src if isinstance(src, list) else [src]
            if not all(isinstance(q, str) and _found(q, norms) for q in quotes):
                res.errors.append(f"drop {d.get('id')}: source quote not found in the solicitation")
        elif not d.get("drop_reason"):
            res.errors.append(f"drop {d.get('id')}: needs a source or a drop_reason")
        res.unverified_drops.append(str(d.get("id")))
    check_keywords(child, norms, res)
    check_context(child, norms, res)
    return res


def check_keywords(child, norms, res):
    """Each of the child's own keyword patterns must match the solicitation, so
    that a keyword names something the solicitation asks for, in its words,
    rather than a label the model made up."""
    for kw in child.get("keywords") or []:
        if not isinstance(kw, dict) or not isinstance(kw.get("pattern"), str):
            continue
        pat = kw["pattern"]
        try:
            hit = any(re.search(pat, n, re.IGNORECASE) for n in norms)
        except re.error as e:
            res.errors.append(f"keyword {pat!r}: not a valid regex ({e})")
            continue
        if not hit:
            res.errors.append(f"keyword {pat!r}: not found in the solicitation; "
                              "copy the phrase from the solicitation's own words")


def _top_key(line):
    m = re.match(r"([A-Za-z_][\w-]*)\s*:", line)
    return m.group(1) if m else None


def _mark_override(lines, oid):
    """Put `trace: unverified` inside criteria_override[oid]; True if found."""
    in_block, base = False, None
    for i, line in enumerate(lines):
        if re.match(r"\S", line) and not line.startswith("#"):
            in_block = _top_key(line) == "criteria_override"
            continue
        m = re.match(r"^(\s+)([^\s#][^:]*?)\s*:(.*)$", line)
        if not (in_block and m):
            continue
        if base is None:
            base = len(m.group(1))
        if len(m.group(1)) != base:
            continue
        try:
            key = yaml.safe_load(m.group(2))
        except yaml.YAMLError:
            continue
        if str(key) != str(oid):
            continue
        rest = m.group(3).split("#")[0].strip()
        if rest.startswith("{"):
            j = line.index("{") + 1
            tail = line[j:]
            sep = "" if tail.lstrip().startswith("}") else ", "
            lines[i] = line[:j] + "trace: unverified" + sep + tail.lstrip() if sep \
                else line[:j] + "trace: unverified" + tail
            return True
        if rest:
            return False
        indent = base + 2
        for nxt in lines[i + 1:]:
            if nxt.strip() and not nxt.lstrip().startswith("#"):
                indent = len(nxt) - len(nxt.lstrip())
                break
        lines.insert(i + 1, " " * indent + "trace: unverified")
        return True
    return False


def _set_top_list(out, key, items):
    """Set top-level `key: [items]` in the YAML lines `out`, merged with any
    existing value. JSON is valid YAML, so the list is written as JSON."""
    import json
    have = (yaml.safe_load("\n".join(out)) or {}).get(key) or []
    allids = list(dict.fromkeys([str(x) for x in have] + [str(x) for x in items]))
    new = f"{key}: {json.dumps(allids)}"
    idx = next((i for i, l in enumerate(out) if _top_key(l) == key), None)
    if idx is not None:
        out[idx] = new
    else:
        while out and out[-1] == "":
            out.pop()
        out += [new, ""]


def mark_unverified(yaml_text, names, overrides=(), drops=(), contexts=()):
    """Mark a child config's failed trace checks in its YAML text, keeping comments.

    names: `criteria` items; `trace: unverified` goes after each `name:` line.
    overrides: ids in `criteria_override`; `trace: unverified` goes inside that mapping.
    drops: ids from `criteria_drop`; recorded in a top-level `unverified_drops: [..]`.
    contexts: failed `rfa_context` statements; recorded in `unverified_context: [..]`.
    Reloads the result and raises ValueError if anything was not marked."""
    lines = yaml_text.split("\n")
    todo = set(names)
    out, in_criteria = [], False
    for line in lines:
        out.append(line)
        if re.match(r"\S", line) and not line.startswith(("#", "- ")):
            in_criteria = _top_key(line) == "criteria"
            continue
        m = re.match(r"^(\s*)(- )?name\s*:\s*(.*)$", line)
        if not (in_criteria and m):
            continue
        try:
            val = yaml.safe_load(m.group(3))
        except yaml.YAMLError:
            continue
        if val in todo:
            todo.discard(val)
            indent = len(m.group(1)) + (2 if m.group(2) else 0)
            out.append(" " * indent + "trace: unverified")
    for oid in overrides:
        _mark_override(out, oid)

    drops = [str(d) for d in drops]
    if drops:
        existing = (yaml.safe_load(yaml_text) or {}).get("unverified_drops") or []
        allids = list(dict.fromkeys([str(x) for x in existing] + drops))
        new = "unverified_drops: [" + ", ".join(allids) + "]"
        idx = next((i for i, l in enumerate(out) if _top_key(l) == "unverified_drops"), None)
        if idx is not None:
            out[idx] = new
        else:
            while out and out[-1] == "":
                out.pop()
            out += [new, ""]
    if contexts:
        _set_top_list(out, "unverified_context", contexts)
    result = "\n".join(out)

    data = yaml.safe_load(result) or {}
    marked = {c.get("name") for c in data.get("criteria") or []
              if isinstance(c, dict) and c.get("trace") == "unverified"}
    ov = data.get("criteria_override") or {}
    missing = [n for n in names if n not in marked]
    missing += [o for o in overrides
                if not (isinstance(ov.get(o), dict) and ov[o].get("trace") == "unverified")]
    missing += [d for d in drops if d not in [str(x) for x in data.get("unverified_drops") or []]]
    missing += [c for c in contexts
                if str(c) not in [str(x) for x in data.get("unverified_context") or []]]
    if missing:
        raise ValueError(f"could not mark: {', '.join(map(str, missing))}")
    return result
