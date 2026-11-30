# Prompt: draft a config for a new solicitation

`draft_config.py` sends this prompt for you, with the files below attached, so on
Rivanna you do not need this page. It is for drafting a config in a chat window
instead. The steps around it are in the README under
[Creating a config for a new proposal](../README.md#creating-a-config-for-a-new-proposal).

The script reads both prompts from between the `---` lines below, so keep that layout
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
  criterion, point value and requirement in the config.
- **Three example configs.** `cdc-ip-26-0102.yaml` scores numbered proposal sections
  against a published point table. `arpa-h-igor.yaml` handles a solicitation that
  gives no point values and a draft whose headings carry no numbers, so it uses
  `heading_patterns`. `doe-genesis-16a.yaml` scores the whole document at once with
  `section: "*"`.
- **`writing-configs.md`**, the schema. It defines every key and the mistakes to
  avoid. Follow it where it differs from the examples.

Write a complete config for this solicitation. Start from whichever example fits
best and say which one you chose and why.

Rules:

1. **Take the rubric from the solicitation only.** Every criterion, `max` value and
   subtotal must trace to the solicitation's evaluation section. Do not invent
   criteria. If the solicitation lists criteria without points, choose weights that
   follow its stated order of importance, and explain them in a YAML comment, as
   `arpa-h-igor.yaml` does.
2. **Leave out criteria scored from a separate document**, such as a budget or cost
   volume, and add a comment saying which were omitted and why.
3. **Split broad criteria** into several narrower ones when the solicitation lists
   sub-elements, so each has a focused `look_for`. Keep each criterion's `max` summing
   to the published subtotal.
4. **Write `look_for` from the solicitation's own language**: what reviewers reward,
   what a strong response contains, and any explicit must-haves.
5. **Map each criterion to a section.** Use the section numbers in the outline the
   solicitation asks proposals to follow. I have not shown you the draft, so these
   are a first guess; I will correct them from a dry run. If the required outline has
   unnumbered headings, write `heading_patterns` from those heading names. Use
   `section: "*"` only for criteria that span the whole proposal, and give each such
   criterion a `group`.
6. **`required_elements`**: list only attachments the solicitation explicitly
   requires. Do not copy the list from the CDC example. Omit the key if nothing is
   required.
7. **`keywords`**: add regex entries for exact, checkable requirements: named
   programs or platforms, required activities, mandated phrases, required
   attachments. Patterns are lowercase regexes. Keep them specific enough to avoid
   false matches.
8. **`rfa_context`**: one or two paragraphs summarizing the program's goals, scope
   and anything out of scope, in plain language.
9. **`reviewer_role`**: describe the reviewer this sponsor uses, for example "an NSF
   panelist reviewing a CAREER proposal".
10. **`models` and `providers`**: copy them unchanged from `arpa-h-igor.yaml`. Never
    add an API key; keys come from the environment.
11. **`stop_marker`**: if the solicitation's outline ends with references or
    appendices, set it to that heading so the last scored section does not absorb
    them.
12. **Length limits**: if the solicitation allows long sections (more than about
    3,500 words), raise `max_section_chars` and `num_ctx` together as the schema
    describes.

Put the whole config in a single ```yaml code block. After it, give me:

- a table of every criterion with its `max`, its `section`, and the page or
  paragraph of the solicitation it came from, so I can check it;
- a list of anything in the solicitation you were unsure how to encode.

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

[paste dry-run output here]

---

If "Parsed numbered sections" comes back nearly empty, the draft's headings are not
numbered and the fix is `heading_patterns`. That needs the draft's actual heading
text. In a commercial chat, share the heading lines only if they repeat the
solicitation's outline; otherwise write the patterns yourself or move to UVA's
service.
