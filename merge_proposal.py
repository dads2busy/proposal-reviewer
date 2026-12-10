#!/usr/bin/env python3
"""Merge a proposal's narrative and its attachments into one file for review.

    python merge_proposal.py NARRATIVE ATTACHMENT... --out MERGED.md [--config CONFIG]

The engine reviews one file. This keeps the narrative (the first file) as it is and
adds each attachment as a numbered top-level section that continues the narrative's
numbering: after a narrative ending at section 8, the attachments become sections 9,
10, and so on, titled from their file names. A config criterion scores an attachment
by naming that number, for example `section: "9"`.

Headings inside an attachment become bold lines, so they do not start sections of
their own. With --config, the attachments go where the config's stop_marker cuts the
text (before the references), so that they are scored; without it they go at the end.

Reads .docx, .pdf, .md, .txt and .tex as the review does, and .xlsx (each sheet as a
table). Run it again whenever any of the files changes.
"""

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from config_loader import load_config
from proposal_reviewer import (cut_at_stop_marker, extract_text, parse_sections,
                               stop_marker_pos)

SUFFIXES = {".docx", ".pdf", ".md", ".txt", ".tex", ".xlsx"}
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

# The two heading forms parse_sections recognises (see proposal_reviewer.py).
MD_HEADING = re.compile(r"^#+\s+(.*)$")
PANDOC_ATTRS = re.compile(r"\s*\{[^}]*\}\s*$")   # "# Intro {#intro .unnumbered}"
PLAIN_HEADING = re.compile(r"^(\d+\.\d+(?:\.\d+)?)[.):]?\s+([A-Za-z].{1,})$")


def title_from(path):
    return " ".join(re.split(r"[_+\-\s]+", path.stem)).strip()


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _cell_text(c, shared):
    kind = c.get("t")
    if kind == "s":
        return shared[int(c.find("m:v", NS).text)]
    if kind == "inlineStr":
        return "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
    v = c.find("m:v", NS)
    if v is None or v.text is None:
        return ""
    if kind == "b":
        return "TRUE" if v.text == "1" else "FALSE"
    return v.text


def xlsx_text(path):
    """Each sheet as a Markdown table, standard library only."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = ["".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t"))
                      for si in root.findall("m:si", NS)]
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = {r.get("Id"): r.get("Target") for r in rels}
        book = ET.fromstring(z.read("xl/workbook.xml"))
        out = []
        for sheet in book.find("m:sheets", NS):
            t = target[sheet.get(REL)].lstrip("/")
            part = t if t.startswith("xl/") else "xl/" + t
            rows = []
            for row in ET.fromstring(z.read(part)).iter(f"{{{NS['m']}}}row"):
                cells = {}
                for i, c in enumerate(row.findall("m:c", NS)):
                    col = _col(c.get("r")) if c.get("r") else i
                    cells[col] = _cell_text(c, shared).replace("|", "\\|").replace("\n", " ")
                if any(v.strip() for v in cells.values()):
                    rows.append(cells)
            out.append(f"**Sheet: {sheet.get('name')}**\n")
            if not rows:
                out.append("(empty)\n")
                continue
            width = max(max(r) for r in rows) + 1
            lines = ["| " + " | ".join(r.get(i, "") for i in range(width)) + " |" for r in rows]
            lines.insert(1, "|" + "---|" * width)
            out.append("\n".join(lines) + "\n")
        return "\n".join(out)


def read(path):
    if path.suffix.lower() == ".xlsx":
        return xlsx_text(path)
    return extract_text(path)


def demote_headings(text):
    """Bold every line parse_sections would take as a heading."""
    out = []
    for ln in text.splitlines():
        # Indented too: the engine's stop_marker cut takes an indented `#` line.
        m = MD_HEADING.match(ln.lstrip())
        if m:
            ln = "**" + PANDOC_ATTRS.sub("", m.group(1)).strip() + "**"
        elif PLAIN_HEADING.match(ln) and "...." not in ln:
            ln = f"**{ln.strip()}**"
        out.append(ln)
    return "\n".join(out).strip()


def top_number(sections):
    nums = [int(s.split(".")[0]) for s in sections if s.split(".")[0].isdigit()]
    return max(nums, default=0)


def merge(paths, cfg=None):
    """Merged text, and one record per file: name, words, section (None for the
    narrative). Prints a warning for an attachment whose section does not hold it."""
    cfg = cfg or {}
    patterns = cfg.get("heading_patterns")
    narrative = read(paths[0])
    n = top_number(parse_sections(narrative, patterns))
    records = [{"name": paths[0].name, "words": len(narrative.split()), "section": None}]
    parts = []
    for p in paths[1:]:
        n += 1
        body = demote_headings(read(p))
        parts.append((str(n), body))
        records.append({"name": p.name, "words": len(body.split()), "section": str(n)})
    block = "\n\n".join(f"# {sid}. {title_from(p)}\n\n{body}"
                        for (sid, body), p in zip(parts, paths[1:]))
    marker = cfg.get("stop_marker")
    pos = stop_marker_pos(narrative, marker)
    if pos is None:
        merged = narrative.rstrip() + "\n\n" + block + "\n"
    else:
        # Without a `#` heading holding the marker (a PDF narrative), the engine
        # cuts at its first mention, which could now fall inside an attachment.
        # Making the narrative's cut point a heading keeps the cut there.
        tail = narrative[pos:]
        if not tail.lstrip().startswith("#"):
            tail = "# " + tail
        merged = narrative[:pos].rstrip() + "\n\n" + block + "\n\n" + tail

    sections = parse_sections(cut_at_stop_marker(merged, marker), patterns)
    for (sid, body), p in zip(parts, paths[1:]):
        if body and body not in sections.get(sid, {}).get("body", ""):
            print(f"warning: section {sid} does not hold all of {p.name}. A heading "
                  "in it, or a heading_patterns entry in the config, starts another "
                  "section inside it. Run the dry run and check that section.",
                  file=sys.stderr)
    return merged, records


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="+", type=Path,
                    help="the narrative first, then each attachment")
    ap.add_argument("--out", required=True, type=Path, help="the merged file to write")
    ap.add_argument("--config", type=Path,
                    help="the review's config: places attachments before its stop_marker")
    args = ap.parse_args(argv)

    if len(args.files) < 2:
        sys.exit("Give at least two files: the narrative, then its attachments.")
    for p in args.files:
        if not p.is_file():
            sys.exit(f"File not found: {p}")
        if p.suffix.lower() not in SUFFIXES:
            sys.exit(f"Unsupported file type: {p.name} (use {', '.join(sorted(SUFFIXES))})")
        if p.resolve() == args.out.resolve() or (
                args.out.exists() and os.path.samefile(p, args.out)):
            sys.exit(f"--out would overwrite an input file: {p.name}")
    cfg = load_config(args.config) if args.config else None
    if cfg is None:
        print("warning: without --config the attachments go at the end, and a review "
              "config's stop_marker may cut them. Merge again with --config once the "
              "config exists (run_review.sh does).", file=sys.stderr)

    merged, records = merge(args.files, cfg)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(merged)
    for r in records:
        where = "narrative" if r["section"] is None else f"section {r['section']}"
        print(f"  {r['name']}: {r['words']} words, {where}")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
