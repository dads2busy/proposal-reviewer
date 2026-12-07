"""Check that a drafted config traces to the solicitation it was drafted from.

Every criterion carries a `source` quote that must appear in the solicitation, and a
published point value must appear in that quote. See docs/superpowers/specs/
2026-12-07-agency-base-configs-design.md, section 6.
"""
import re
import unicodedata
from dataclasses import dataclass, field

import yaml

MAX_GAP = 6
MIN_WORDS, MAX_WORDS = 8, 60
BASES = ("published", "split", "ours")
MAPPING_KEYS = {"section", "group"}

_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"',
                         "–": "-", "—": "-", "−": "-"})


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("­", "")
    text = re.sub(r"-\n\s*", "", text)
    text = text.translate(_QUOTES).replace(" ", " ")
    return re.sub(r"\s+", " ", text.casefold()).strip()


def _tokens(norm):
    return re.findall(r"\w+", norm)


def quote_found(quote, norm_text, max_gap=MAX_GAP):
    nq = normalize(quote)
    if not nq:
        return False
    if nq in norm_text:
        return True
    q = _tokens(nq)
    if not q:
        return False
    t = _tokens(norm_text)
    pos = {}
    for i, w in enumerate(t):
        pos.setdefault(w, []).append(i)
    for start in pos.get(q[0], []):
        cur = start
        for w in q[1:]:
            nxt = next((p for p in pos.get(w, []) if cur < p <= cur + max_gap + 1), None)
            if nxt is None:
                break
            cur = nxt
        else:
            return True
    return False


@dataclass
class TraceResult:
    errors: list = field(default_factory=list)
    unverified: list = field(default_factory=list)
    ours: list = field(default_factory=list)


def _num(x):
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x)


def _has_number(n, text):
    return re.search(rf"(?<![\w.]){re.escape(_num(n))}\b", text) is not None


def check_trace(child, solicitation_text):
    norm = normalize(solicitation_text)
    res = TraceResult()
    items = [(c.get("name", "?"), c, True) for c in child.get("criteria") or []]
    for cid, fields in (child.get("criteria_override") or {}).items():
        if set(fields) - MAPPING_KEYS:
            items.append((str(cid), fields, False))

    splits = {}
    for name, c, is_new in items:
        bad = False

        def err(msg):
            nonlocal bad
            bad = True
            res.errors.append(f"{name}: {msg}")

        src = c.get("source")
        if not isinstance(src, str) or not src.strip():
            err("no source quote")
        else:
            n = len(src.split())
            if not MIN_WORDS <= n <= MAX_WORDS:
                err(f"source is {n} words; it must be {MIN_WORDS} to {MAX_WORDS}")
            elif not quote_found(src, norm):
                err("source quote not found in the solicitation")
        basis = c.get("points_basis")
        if basis is None:
            if is_new or "max" in c:
                err("missing points_basis")
        elif basis not in BASES:
            err(f"points_basis {basis!r} is not one of {', '.join(BASES)}")
        elif basis == "published":
            if "max" in c and isinstance(src, str) and not _has_number(c["max"], src):
                err(f"max {_num(c['max'])} does not appear in the source")
        elif basis == "split":
            if not c.get("parent"):
                err("points_basis split needs a parent")
            else:
                splits.setdefault(c["parent"], []).append((name, c))
        elif basis == "ours":
            res.ours.append(name)
        if bad and is_new:
            res.unverified.append(name)

    for parent, members in splits.items():
        if any("max" not in c for _, c in members):
            continue
        total = sum(c["max"] for _, c in members)
        for name, c in members:
            src = c.get("source")
            if isinstance(src, str) and not _has_number(total, src):
                res.errors.append(f"{name}: parts of {parent!r} sum to {_num(total)}, "
                                  "which does not appear in the source")
                if name not in res.unverified and any(n == name for n, _, new in items if new):
                    res.unverified.append(name)

    for d in child.get("criteria_drop") or []:
        if not isinstance(d, dict):
            continue
        src = d.get("source")
        if src:
            if not quote_found(src, norm):
                res.errors.append(f"drop {d.get('id')}: source quote not found in the solicitation")
        elif not d.get("drop_reason"):
            res.errors.append(f"drop {d.get('id')}: needs a source or a drop_reason")
    return res


def mark_unverified(yaml_text, names):
    """Insert `trace: unverified` after the `name:` line of each named criterion."""
    lines = yaml_text.split("\n")
    todo = set(names)
    out, in_criteria = [], False
    for line in lines:
        out.append(line)
        if re.match(r"\S", line) and not line.startswith("#"):
            in_criteria = re.match(r"criteria\s*:", line) is not None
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
    result = "\n".join(out)
    marked = {c.get("name") for c in (yaml.safe_load(result) or {}).get("criteria") or []
              if isinstance(c, dict) and c.get("trace") == "unverified"}
    missing = [n for n in names if n not in marked]
    if missing:
        raise ValueError(f"could not mark criteria: {', '.join(map(str, missing))}")
    return result
