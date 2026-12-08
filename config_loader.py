"""Load a proposal config, resolving an optional `extends` base config.

A config may name a base under configs/ (for example `agencies/nih-research.yaml`). The
base supplies shared rubric pieces; the child adds or overrides. This module only
merges YAML and knows nothing about any sponsor.
"""
import copy
import math
import sys
from pathlib import Path

import yaml

CONFIGS_DIR = Path(__file__).resolve().parent / "configs"

MERGE_KEYS = ("criteria_drop", "criteria_override", "heading_patterns_replace")
APPEND_LISTS = ("keywords", "heading_patterns", "required_elements")


class ConfigError(Exception):
    pass


def load_raw(path):
    data = yaml.safe_load(Path(path).expanduser().read_text())
    return data if data is not None else {}


def resolve_extends(child):
    """The child merged onto its base, or the child itself if it has no `extends`."""
    if not isinstance(child, dict):
        raise ConfigError("the config is not a mapping of keys to values")
    ext = child.get("extends")
    if not ext:
        return child
    base_path = CONFIGS_DIR / ext
    if not base_path.is_file():
        raise ConfigError(f"base config not found: {base_path} (extends: {ext})")
    base = load_raw(base_path)
    if not isinstance(base, dict):
        raise ConfigError(f"base config {ext} is not a mapping of keys to values")
    if base.get("extends"):
        raise ConfigError(f"base config {ext} has its own extends; "
                          "only one level is supported")
    return merge_configs(base, child)


def section_errors(crit, label):
    """Problems with how a criterion maps to proposal sections; empty when valid."""
    has_one, has_many = "section" in crit, "sections" in crit
    if has_one and has_many:
        return [f"{label}: give `section` or `sections`, not both."]
    if has_one and crit["section"] is None:
        return [f"{label}: section is empty; give a section id or \"*\" for the "
                "whole document."]
    if not has_many:
        return []
    secs = crit["sections"]
    if isinstance(secs, dict):
        ids, weights = list(secs), list(secs.values())
    elif isinstance(secs, list):
        ids, weights = list(secs), []
    else:
        return [f"{label}: `sections` must be a list of ids or a mapping of "
                f"id to weight, not {secs!r}."]
    if not ids:
        return [f"{label}: `sections` is empty."]
    errors = []
    # YAML reads an unquoted 4.10 as the number 4.1, so a numeric id may already
    # name the wrong section.
    unquoted = [i for i in ids if not isinstance(i, str)]
    if unquoted:
        errors.append(f"{label}: `sections` ids must be quoted strings, such as "
                      f"\"4.10\"; quote {', '.join(repr(i) for i in unquoted)}.")
    ids = [str(i) for i in ids]
    if any(i in ("*", "all") for i in ids):
        errors.append(f"{label}: `sections` cannot include \"*\"; "
                      "use `section: \"*\"` for the whole document.")
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        errors.append(f"{label}: `sections` repeats {', '.join(dupes)}.")
    for i, w in zip(ids, weights):
        if (isinstance(w, bool) or not isinstance(w, (int, float))
                or not math.isfinite(w) or w <= 0):
            errors.append(f"{label}: weight for section {i} must be a positive "
                          f"number, not {w!r}.")
    if len(ids) > 1 and not crit.get("group"):
        errors.append(f"{label}: a criterion with several `sections` needs a `group`.")
    return errors


def check_unscored(cfg):
    """`unscored_sections`, when given, is a list of quoted section ids: parts of
    the draft the solicitation does not score, such as references, which no
    criterion needs to read."""
    v = cfg.get("unscored_sections")
    if v is None:
        return
    if not isinstance(v, list) or not all(isinstance(s, str) for s in v):
        raise ConfigError("unscored_sections must be a list of quoted section ids, "
                          'as ["8", "9"]')


def load_config(path):
    cfg = resolve_extends(load_raw(path))
    check_unscored(cfg)
    errors = []
    for c in cfg.get("criteria") or []:
        if isinstance(c, dict):
            errors += section_errors(c, c.get("name") or c.get("id") or "(unnamed)")
    if errors:
        raise ConfigError("\n".join(errors))
    return cfg


def _base_criteria(base):
    crits = copy.deepcopy(base.get("criteria") or [])
    seen = []
    for c in crits:
        cid = c.get("id")
        if not cid:
            raise ConfigError(f"base criterion without an id: {c.get('name', c)}")
        if cid in seen:
            raise ConfigError(f"duplicate base criterion id: {cid}")
        seen.append(cid)
    return crits, seen


def merge_configs(base, child):
    out = copy.deepcopy(base)
    for k, v in child.items():
        if k in MERGE_KEYS or k in APPEND_LISTS or k in ("criteria", "rfa_context"):
            continue
        out[k] = copy.deepcopy(v)

    if base.get("rfa_context") and child.get("rfa_context"):
        out["rfa_context"] = base["rfa_context"] + "\n\n" + child["rfa_context"]
    elif "rfa_context" in child:
        out["rfa_context"] = child["rfa_context"]

    for k in APPEND_LISTS:
        if k == "heading_patterns" and child.get("heading_patterns_replace"):
            if k in child:
                out[k] = copy.deepcopy(child[k])
            continue
        if k in base or k in child:
            out[k] = (copy.deepcopy(base.get(k) or [])
                      + copy.deepcopy(child.get(k) or []))
    if out.get("required_elements"):
        # A child may repeat an attachment its base already requires.
        seen, kept = set(), []
        for r in out["required_elements"]:
            key = str(r).strip().lower()
            if key not in seen:
                seen.add(key)
                kept.append(r)
        out["required_elements"] = kept

    crits, ids = _base_criteria(base)
    valid = ", ".join(ids)
    drops = set()
    for d in child.get("criteria_drop") or []:
        if not isinstance(d, dict):
            raise ConfigError(
                f"criteria_drop entry {d!r} must be a mapping: {{id: ..., source: ...}} "
                "or {id: ..., drop_reason: ...}")
        did = d.get("id")
        if did not in ids:
            raise ConfigError(f"criteria_drop names unknown id {did!r}; "
                              f"valid ids: {valid}")
        drops.add(did)
    overrides = child.get("criteria_override") or {}
    for oid, ov in overrides.items():
        if oid not in ids:
            raise ConfigError(f"criteria_override names unknown id {oid!r}; "
                              f"valid ids: {valid}")
        if ov is not None and not isinstance(ov, dict):
            raise ConfigError(f"criteria_override {oid!r} must be a mapping of "
                              f"fields to values, not {ov!r}")
    merged = []
    for c in crits:
        if c["id"] in drops:
            continue
        ov = copy.deepcopy(overrides.get(c["id"]) or {})
        if "sections" in ov:
            c.pop("section", None)
        if "section" in ov:
            c.pop("sections", None)
        c.update(ov)
        merged.append(c)
    merged += copy.deepcopy(child.get("criteria") or [])
    if merged or "criteria" in base or "criteria" in child:
        out["criteria"] = merged

    for k in MERGE_KEYS:
        out.pop(k, None)
    return out


def unverified_criteria(cfg):
    """Names of criteria marked `trace: unverified`, plus `dropped: <id>` for each
    id in `unverified_drops` and `rfa_context: <statement>` for each entry in
    `unverified_context`."""
    names = [c.get("name") or c.get("id") or "(unnamed)"
             for c in cfg.get("criteria") or []
             if isinstance(c, dict) and c.get("trace") == "unverified"]
    return (names + [f"dropped: {d}" for d in cfg.get("unverified_drops") or []]
            + [f"rfa_context: {c}" for c in cfg.get("unverified_context") or []])


def main(argv):
    """Shell entry point for run_review.sh.

    --has-provider NAME CONFIG: exit 0 if the merged config declares it, else 1.
    --unverified CONFIG: print unverified criterion names, one per line; exit 1
    if there are any, else 0. A ConfigError prints to stderr and exits 2."""
    usage = "usage: config_loader.py --has-provider NAME CONFIG | --unverified CONFIG"
    try:
        if len(argv) == 4 and argv[1] == "--has-provider":
            cfg = load_config(argv[3])
            return 0 if argv[2] in (cfg.get("providers") or {}) else 1
        if len(argv) == 3 and argv[1] == "--unverified":
            names = unverified_criteria(load_config(argv[2]))
            for n in names:
                print(n)
            return 1 if names else 0
    except (ConfigError, OSError, yaml.YAMLError) as e:
        print(e, file=sys.stderr)
        return 2
    print(usage, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
