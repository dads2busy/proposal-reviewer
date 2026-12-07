# Prompt: draft a config for a new solicitation

`draft_config.py` sends this prompt for you, with the files below attached, so on
Rivanna you do not need this page. It is for drafting a config in a chat window
instead. The steps around it are in the README under
[Creating a config for a new proposal](../README.md#creating-a-config-for-a-new-proposal).

The script reads all three prompts from between the `---` lines below, so keep that layout
when editing them.

Attach or paste these five files along with the prompt:

1. The solicitation (NOFO, RFA, BAA or ISO), or at least its evaluation criteria,
   required outline and program description
2. `configs/cdc-ip-26-0102.yaml`
3. `configs/arpa-h-igor.yaml`
4. `configs/doe-genesis-16a.yaml`
5. `.claude/rules/writing-configs.md` (the `.claude` folder is hidden in most file
   browsers; in a terminal, `cat .claude/rules/writing-configs.md`)

Do not attach the proposal draft unless the chat runs on UVA's RC GenAI service
(open-webui.rc.virginia.edu). Drafts must not go to a commercial provider such as
ChatGPT, Claude or Gemini.

## The prompt

Copy everything between the lines.

---

I need a YAML config for a grant-proposal compliance reviewer. The reviewer scores a
proposal against a rubric that the config defines. Two LLMs score each criterion, a
regex pass checks for required phrases, and the results are merged into one report.

Attached are:

- **The solicitation** for the funding opportunity. This is the source for every
  criterion, point value and requirement in the config. It may include the
  sponsor's proposal template, the outline a proposal must follow; if it does, take
  the sections and `heading_patterns` from the template's headings.
- **Three example configs.** `cdc-ip-26-0102.yaml` scores numbered proposal sections
  against a published point table. `arpa-h-igor.yaml` handles a solicitation that
  gives no point values and a draft whose headings carry no numbers, so it uses
  `heading_patterns`. `doe-genesis-16a.yaml` scores the whole document at once with
  `section: "*"`.
- **`writing-configs.md`**, the schema. It defines every key and the mistakes to
  avoid. Follow it where it differs from the examples.

Write a complete config for this solicitation. Start from whichever example fits
best and say which one you chose and why.

The example configs predate rules 8, 13 and 14, so they carry no `source`,
`points_basis` or `rfa_context_sources`. Every criterion you write must still
carry the first two, and your `rfa_context` the third.

Rules:

1. **Take the rubric from the solicitation only.** Every criterion, `max` value and
   subtotal must trace to the solicitation's evaluation section. Do not invent
   criteria. If the solicitation lists criteria without points, choose weights that
   follow its stated order of importance (a criterion ranked lower never gets more
   points than one ranked higher; one described as equal to another gets the same
   points), and explain them in a YAML comment, as
   `arpa-h-igor.yaml` does.
2. **Leave out criteria scored from a separate document**, such as a budget or cost
   volume, and add a comment saying which were omitted and why. Some solicitations list criteria that receive no score of their
   own but count toward the overall evaluation ("unscored criteria"). Keep those
   judged from the application itself, such as personnel or environment, with a
   small weight (`points_basis: ours`) below that of every scored criterion, and
   quote them like any other. Leave out those judged from a separate document,
   such as the budget, and any on the writing or presentation of the application,
   and say in your notes which you left out.
3. **Split broad criteria** into several narrower ones when the solicitation lists
   sub-elements, so each has a focused `look_for`. Keep each criterion's `max` summing
   to the published subtotal.
4. **Write `look_for` from the solicitation's own language**: what reviewers reward,
   what a strong response contains, and any explicit must-haves.
5. **Map each criterion to a section.** Use the section numbers in the outline the
   solicitation asks proposals to follow, or in the attached template if there is
   one. Where the outline lists separate parts (for example one subsection per
   technical area), give each part its own criterion and section. I have not shown you the draft, so these
   are a first guess; I will correct them from a dry run. If the required outline has
   unnumbered headings, write `heading_patterns` from those heading names. Use
   `section: "*"` only for criteria that span the whole proposal, and give each such
   criterion a `group`.
6. **`required_elements`**: list only attachments the solicitation requires of
   every proposal. Leave out conditional ones ("if applicable", "as appropriate")
   and mention them in your notes instead. Do not copy the list from the CDC
   example. Omit the key if nothing is required.
7. **`keywords`**: add regex entries for exact, checkable requirements: named
   programs or platforms, required activities, mandated phrases, required
   attachments. Each pattern must be a phrase that a compliant proposal itself
   contains. Do not turn an instruction to applicants, such as "list five
   keywords", into a pattern, and do not add topic words that only some proposals
   would use. Avoid abbreviations of three letters or fewer, such as "ai", which
   match inside other words. Never add a pattern for something the solicitation
   prohibits: the scan reports a pattern it does not find as missing, so it
   would flag every compliant proposal. State prohibitions in `rfa_context`
   instead. Patterns are lowercase regexes. Keep them specific
   enough to avoid false matches.
8. **`rfa_context`**: one or two paragraphs summarizing the program's goals, scope
   and anything out of scope, in plain language. Every statement must come from
   the solicitation. Take it from the program description, eligibility and review
   sections. Under `rfa_context_sources`, give each statement of `rfa_context` as
   `says`, copied from `rfa_context`, with `source`, a quote of 5 to 60 words
   copied word for word from the passage it rests on. Make each statement no
   broader than its quote: if the quote is about one topic area, say so. Leave out funding conditions and award terms, such as policy
   restrictions on what an award may fund or post-award requirements, and list
   them in your notes instead: the reviewing models read `rfa_context` with every
   criterion, and these are not review criteria.
9. **`reviewer_role`**: describe the reviewer this sponsor uses, for example "an NSF
   panelist reviewing a CAREER proposal".
10. **`models` and `providers`**: copy them unchanged from `arpa-h-igor.yaml`. Never
    add an API key; keys come from the environment.
11. **`stop_marker`**: if the solicitation's outline ends with references or
    appendices, set it to that heading so the last scored section does not absorb
    them. The models do not see text after it, so list any criterion scored from
    that material in your notes under "Not reviewed". Keywords still search the
    whole document.
12. **Length limits**: if the solicitation allows long sections (more than about
    3,500 words), raise `max_section_chars` and `num_ctx` together as the schema
    describes.

13. **Quote your source.** Every criterion carries `source`, a quote of 8 to 60
    words copied word for word from the solicitation, from the passage that
    states the criterion or its points. Do not paraphrase.
14. **State where the points come from.** Every criterion carries `points_basis`:
    `published` if its `max` appears in the quote (a `%` after the number counts),
    `split` if the solicitation gives one figure for several criteria you made from
    it (add `parent`, the solicitation's name for that criterion, and make the
    parts sum to the figure, which must appear in each quote), or `ours` if the
    solicitation gives no points and the weight is yours.

Put the whole config in a single ```yaml code block. After it, give me:

- a table of every criterion with its `max`, its `section`, and the page or
  paragraph of the solicitation it came from, so I can check it;
- a list of anything in the solicitation you were unsure how to encode;
- a list of each funding condition or award term you left out of
  `rfa_context`, one line each, in the solicitation's words where it is short.

---

## Follow-up: fixing the section mapping

After you run `--dry-run` against the draft, paste its output back into the same chat
with this prompt. The output lists section numbers, word counts and keyword hits; it
contains no proposal text.

---

Here is the `--dry-run` output for the config you wrote. A criterion with `found: NO`
did not match any section; a criterion with very few words probably matched the wrong
one; `⚠ TRUNCATED` means the section is longer than `max_section_chars`. "Parsed
numbered sections" lists the section IDs the parser found in the draft. Fix the config
so every criterion maps to a section that exists. Return the complete corrected config
in a single ```yaml code block, then explain each change.

If the config has an `extends:` line, edit only that file, and change the mapping
only: `heading_patterns`, `heading_patterns_replace`, `stop_marker`, and
`criteria_override` entries that hold only `section` and `group`. A merged copy is
attached for reference. Do not edit the base, and do not change any other field of an
override or a criterion; a reply that does will be sent back. Keep every
`trace: unverified` line and the `unverified_drops` list as they are.

Work in this order:

1. **Name the sections.** The heading lines of the draft are attached. If a numbered
   section holds unnumbered subheadings that a criterion would score separately
   (for example one subheading per technical area), write `heading_patterns` that
   give each its own id, such as `4.1`, `4.2`. Make each pattern match only its
   heading line, and let it accept whatever markup comes before the label: a
   heading may be a `##` line, a bold line or plain text, so write
   `'^[#*\s]*TA1\.\s'`, not `'^## TA1\.'`. The lines attached are as the draft
   has them; a heading shown in bold may have no `#` at all. Do not end a pattern
   with `$` unless the heading line ends at the label: Word headings often carry
   markup (`]{.underline}`, `**`) or a page note after it.
2. **Split where a criterion spans several sections.** A criterion with
   `section: "*"`, or one whose section holds several of the sections named in step
   1, is scored on more text than it should be, or on the opening pages only. In a
   config's own `criteria` list, you may replace it with two or more parts, one for
   each section that covers a part of it. A base criterion (from the merged config)
   may be split the same way: add `{id: <its id>, drop_reason: "split into
   section-mapped parts"}` to `criteria_drop`, and put the parts in this file's
   `criteria`, with the merged config's `name`, `source`, `group` and
   `points_basis` for that criterion as the parent's. Each part gets its
   own `name`, a `section` that exists in the draft, a `look_for` for what reviewers
   seek in that section, and `parent:` set to the name of the criterion it
   replaces. Copy the parent's `source` and `group` unchanged. Set `points_basis` to
   `split` if the parent's was `published` or `split`, and otherwise keep the
   parent's. The parts' `max` values must sum to the parent's `max`; divide them by
   how much of the criterion each section carries.
3. **Cover the proposal.** "Sections no criterion reads" in the dry run lists
   sections that no criterion scores. Give a part to each that holds material a
   criterion asks about; leave out references and administrative sections.
4. **Fit the largest section.** If a section is still `⚠ TRUNCATED`, raise
   `max_section_chars` above its length and `num_ctx` with it: at least
   `max_section_chars / 4 + 2500`.

List each change in your explanation, part by part.

[paste dry-run output here]

---

If "Parsed numbered sections" comes back nearly empty, the draft's headings are not
numbered and the fix is `heading_patterns`. That needs the draft's actual heading
text. In a commercial chat, share the heading lines only if they repeat the
solicitation's outline; otherwise write the patterns yourself or move to UVA's
service.

## Prompt for a sponsor with a base config

When the sponsor has a base under `configs/agencies/`, `draft_config.py` sends this
prompt instead of the first one. The base already holds the sponsor's standing
criteria, keywords and context, so the model writes only what this solicitation
adds or changes. Attach the solicitation, the base config, and
`.claude/rules/writing-configs.md`. In the prompt, `<base>` stands for the base's
path under `configs/`, which the script fills in.

---

I need a YAML config for a grant-proposal compliance reviewer, for a sponsor that
already has a base config. The base is attached. It holds criteria, keywords and
context that apply to every solicitation from this sponsor. Write a config that
extends it for the attached solicitation. If the solicitation files include a
proposal template whose outline differs from the base's, add `heading_patterns`
for the template's headings.

Return only an extending config. It must start with `extends: <base>` and then give
a `name`, and it holds only what differs from the base. Rules:

1. **Never repeat a base criterion.** The base's criteria are included
   automatically. Refer to them by `id`.
2. **Change a base criterion** with `criteria_override`, a map from the criterion's
   `id` to the fields that differ, for example `max` or `look_for`. Fields you do
   not list are kept.
3. **Omit a base criterion** that this solicitation does not score with
   `criteria_drop`, a list of `{id, source}` entries. If no passage supports the
   omission, use `{id, drop_reason}`, and name in the reason the separate document
   that the solicitation says scores it. The base's `stop_marker` hides
   everything after it from the models: a criterion the solicitation scores from
   an appendix there cannot be reviewed, so list it in your notes under "Not
   reviewed" instead of adding it. Drop a criterion only when the
   solicitation says it does not apply or is scored elsewhere. A criterion that
   reviewers consider but that receives no separate score still applies; keep it.
4. **Add criteria** the solicitation scores that the base lacks, under `criteria`,
   with the usual keys (`section`, `name`, `max`, `look_for`, `group`). Some solicitations list criteria that receive no score of their
   own but count toward the overall evaluation ("unscored criteria"). Keep those
   judged from the application itself, such as personnel or environment, with a
   small weight (`points_basis: ours`) below that of every scored criterion, and
   quote them like any other. Leave out those judged from a separate document,
   such as the budget, and any on the writing or presentation of the application,
   and say in your notes which you left out.
5. **Quote your source.** Every criterion you write, and every override that changes
   more than `section` or `group`, carries `source`: 8 to 60 words copied word for
   word from the solicitation. Do not paraphrase.
6. **State where the points come from.** Each of those also carries `points_basis`:
   `published` (the `max` appears in the quote), `split` (one published figure
   divided among several criteria; add `parent`, the solicitation's name for that
   criterion, and make the parts sum to a figure that appears in each quote), or
   `ours` (the solicitation gives no points and the weight is yours).
7. **Map sections.** Use the numbers in the outline the solicitation requires. A
   draft is not attached; the mapping will be corrected from a dry run.
8. Add `keywords` and `required_elements` only for requirements this solicitation
   states and the base does not already cover. A keyword must be a phrase that a
   compliant proposal itself contains, not an instruction to applicants such as
   "list five keywords", and not a topic word that only some proposals would use.
   Avoid abbreviations of three letters or fewer, such as "ai", which match inside
   other words. Never add a keyword for something the solicitation prohibits: the
   scan reports a pattern it does not find as missing, so it would flag every
   compliant proposal. State prohibitions in `rfa_context` instead.
   `required_elements` lists only what every proposal must
   include; leave out conditional items ("if applicable", "as appropriate") and
   mention them in your notes. Do not set `models` or `providers`; the base
   supplies them.
9. **Describe the program.** Write `rfa_context`: one or two paragraphs on this
   program's goals, scope and what it does not fund, in plain language. Every
   statement must come from the solicitation; if it does not say what the program
   excludes, leave that out. Take it from the program description, eligibility
   and review sections. Leave out funding conditions and award terms, such as
   policy restrictions on what an award may fund or post-award requirements, and
   list them in your notes instead: the reviewing models read `rfa_context` with
   every criterion, and these are not review criteria. The script adds it after
   the base's sponsor framing. Write it even when the solicitation adds no
   criteria. Under `rfa_context_sources`, give each statement of `rfa_context`
   as `says`, copied from `rfa_context`, with `source`, a quote of 5 to 60 words
   copied word for word from the passage it rests on. Make each statement no
   broader than its quote: if the quote is about one topic area, say so.
10. **Follow the solicitation's ranking.** When you choose a weight
   (`points_basis: ours`) and the solicitation ranks its criteria, for example
   "listed in descending order of importance", a criterion ranked lower never
   gets more points than one ranked higher. A criterion the solicitation
   describes as equal in significance to another gets the same points as that
   criterion has, or would have if the base scored it.
11. **Keep the totals right.** The base's `total_points` and `section_totals` carry
   over, and a value you set replaces the base's wholesale. When you add, drop or
   re-weight criteria, set `total_points` to the new sum. If you set
   `section_totals`, repeat the entry of every base group, with its new total, and
   add the entry for any new group.

Here is the shape of a reply. The ids and text are invented:

```yaml
extends: agencies/nsf.yaml
name: "Example program, 2027"
rfa_context: >
  <First statement about the program, in your own words.> <Second statement,
  also taken from the solicitation.>
rfa_context_sources:
  - says: "<First statement about the program, in your own words.>"
    source: "<the passage it rests on, 8 to 60 words copied word for word from the solicitation>"
  - says: "<Second statement, also taken from the solicitation.>"
    source: "<another passage of 8 to 60 words copied word for word from the solicitation>"
total_points: 100
section_totals:
  "Intellectual Merit": 60
  "Broader Impacts": 40
criteria_override:
  broader_impacts:
    max: 40
    source: "Broader Impacts will be weighted at 40 percent of the total panel score for this program, as stated here"
    points_basis: published
criteria_drop:
  - id: project_management
    drop_reason: "The solicitation scores management in a separate cost volume."
criteria:
  - section: "2.1"
    name: "Community partnership"
    max: 10
    group: "Intellectual Merit"
    look_for: "Named partners with a role in the work plan."
    source: "Applicants must describe the community partners and the role each partner will play in the project"
    points_basis: ours
```

Put the config in a single ```yaml code block. After it, give me:

- a table of every criterion you added or changed, with its `max`, its `section`,
  and the page or paragraph of the solicitation it came from;
- a list of anything in the solicitation you were unsure how to encode;
- a list of each funding condition or award term you left out of
  `rfa_context`, one line each, in the solicitation's words where it is short.

---
