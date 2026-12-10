# Make a config

A config holds one funding opportunity's criteria, point values, the section of the
proposal each criterion reads, and the phrases the keyword scan looks for. The review
scores your proposal against it, so a review is only as good as its config.

The short version, on a Rivanna login node:

```bash
cd ~/git/proposal-reviewer
module load miniforge
python draft_config.py SOLICITATION.pdf --out configs/<short-name>.yaml \
    --proposal PROPOSAL.docx
```

Then read `configs/<short-name>.notes.md` against the solicitation, and fix the
section mapping until every criterion in the dry run shows `found: yes`. The rest of
this page explains each step.

## Before you start

Copy your proposal and the solicitation to Rivanna, with `scp` or Open OnDemand's
file browser at [ood.hpc.virginia.edu](https://ood.hpc.virginia.edu). If the
proposal is split across several files, such as a narrative and attachments, merge
them first and use the merged file wherever this page says `PROPOSAL` (see
[Proposals in several files](several-files.md)).

If `configs/` already has a config for your proposal, use it and skip this page.
Draft one config per proposal and use it for every review of every revised draft,
so that score changes come from your edits and not from a new rubric. Two drafts
from the same solicitation can differ a lot.

## 1. Draft the config

`draft_config.py` has a model write the config from the solicitation. It sends the
solicitation, the example configs, the config schema
([Config keys](../reference/config-keys.md)) and the
[drafting prompt](../reference/drafting-prompt.md) to UVA's Kimi, checks the YAML
that comes back, and writes it under `configs/`. Like a review, it must run on a
node the UVA API accepts, such as a login node or a `standard` or `gpu` job (see
[UVA RC GenAI access](../reference/uva-access.md)). `--model qwen2.5:32b` uses a
local Ollama model instead.

```bash
python draft_config.py SOLICITATION.pdf --out configs/<short-name>.yaml \
    --proposal PROPOSAL.docx
```

This takes a few minutes. With `--proposal`, it also dry-runs the new config
against your proposal; leave it out to draft without the dry run.

- If the solicitation is split across documents, such as a program description
  and a separate appendix of evaluation criteria, list them all.
- If the sponsor gives a proposal template (the outline a proposal must follow,
  such as ARPA-H's Appendix C.1), give it with `--template FILE`. The model takes
  the sections from it, and each of its section headings goes into the requirement
  list described in step 3, word for word.
- If the solicitation is long, send only the pages with the program description,
  the required outline and the evaluation criteria, for example `--pages 30-48`.

When the model's points do not add up, the script asks it once more, naming the
problem. All options are on the [Commands](../reference/commands.md#draft_configpy)
page.

### The existing-config check

Before it calls the model, the script looks for the solicitation's number (such as
`DE-FOA-0003612` or `NSF 25-545`) near the start of the solicitation, and stops if a
config in `configs/` already names it. Use that config if it is for your proposal.
A solicitation can cover several proposals that each need their own config, such
as two focus areas of one DOE RFA; then pass `--force` to draft anyway. The new
config's first line records the number (`# Solicitation: ...`) so that a later
draft finds it.

The check cannot find a config when the solicitation has no number the script
knows (ARPA-H's appendices carry none), or when an older config does not mention
it.

### Sponsor base configs

The script looks for the sponsor in the solicitation and prints `Base: ...` or
`No base: ...`. When a base exists under `configs/agencies/` (NSF, NIH, DOE Office
of Science, ARPA-H, DoD CDMRP, and the Gates, Sloan, Simons and Robert Wood Johnson
foundations), the model writes a config that starts with `extends:` and
lists only what this solicitation adds, changes or drops. The script checks that,
then saves the config with the base's criteria copied in and a `base_copied_from`
entry naming the base file, its checksum and the criteria dropped from it. Later
edits to the base therefore do not change the rubric of a proposal under review.
The check lines and the notes list what the solicitation changed, so you read the
differences and not the whole rubric.

Pass `--base NAME` (for example `--base nsf`) to choose a base yourself, or
`--no-base` to draft a full config.

### Source quotes and the trace check

Each criterion the model writes carries a `source` quote that the script looks up
in the solicitation text. A criterion whose quote is not found, or whose points do
not appear in it, is marked `trace: unverified`, and `run_review.sh` will not
submit the config until you have checked it. Each statement in the program summary
(`rfa_context`) carries a quote too, checked the same way; a statement without one
is listed under `unverified_context`, with the same effect. Every base criterion
the model drops is listed under `unverified_drops`, even when its quote is found,
because a dropped criterion takes what it asks out of every review.

## 2. Check the rubric

The model's notes are in `configs/<short-name>.notes.md`. Models sometimes miscopy
a point value or add a criterion the solicitation does not have, so check the
rubric by hand.

With a base, read the `check:` lines the script printed and these parts of the
notes: the table of changed criteria, "Trace check failures", "Weights we chose"
(the weights the model picked because the solicitation gave no points), "Program
context sources" and "Base criteria dropped". Check each against the solicitation.

When the solicitation states specific requirements, such as technical areas or
performance targets, the model adds one sub-criterion per requirement beside the
base criterion they fall under, in the same group, and lowers the base criterion's
points to the share the base sets for it (`keep`, 40% in the ARPA-H base) to make
room. A base without `keep` (NSF, NIH, DOE) takes nothing in its groups: the
solicitation's own criteria go in a new group, which raises the total by its
points. Either way each base group keeps the base's points, and the base criteria
keep their wording, so they still judge everything they ask; the script refuses a
reply that changes a base criterion's `look_for`, `name` or `group`, or a group's
points. The notes list each base criterion's sub-criteria and points, and any new
group; check that each requirement has a criterion and that the points follow the
solicitation's emphasis.

Without a base, check the notes' full table of criteria and point values against
the solicitation, and read the `check:` lines, such as point totals that do not add
up.

The trace check catches a quote that is not in the solicitation and a published
point value that is missing from its quote. It does not catch a criterion attached
to the wrong quote, or a statement broader than its quote, such as an exclusion
from one topic area written as if it applied to the whole program. "Program context
sources" puts each statement beside its quote so that you can see this.

## 3. Read the Requirements section

Drafting misses requirements, and which ones changes from draft to draft. So before
drafting, the script asks the model to list everything a reviewer would expect a
proposal to contain, adds each section heading of the `--template` file word for
word (a model's list shortens some), and attaches that list to the drafting prompt.
After drafting, it asks the model which criterion or keyword scores each item, with
the words that do, and checks that those words are in that criterion's `look_for`.

The notes' "Requirements" section gives the result, item by item:

- **Not accounted for:** the check got no answer for the item.
- **To check:** the answer named a criterion that does not exist, or words that are
  not in it.
- **Not scored:** no criterion asks for it, with the model's reason. Some are right
  (page limits, forms); an item reviewers would judge in the proposal is a gap.
- **Scored:** the item beside the criterion and words that score it. Check that the
  words ask for the item itself and not only its topic: "major technical risks
  identified" does not ask for alternative approaches.

The list and the audit reduce misses but do not remove them. In three IGoR drafts
on 2026-12-08, one list left out the solicitation's preference for open-source
licenses, so neither the config nor the notes mentioned it. The audit's reasons are
short and can be wrong: it called the template's "Goals and Impact" and "Risk
Mitigation/Contingency Plans and Alternative Approaches" sections "submission
format" in all three. Read every "Not scored" item, whatever its reason, and
compare the list with the solicitation's own requirements.

Add what is missing to a criterion's `look_for` by hand. The two calls take a few
more minutes; `--no-requirements` skips them.

### Example: checking the notes

These two examples come from a config drafted on 2026-12-10, as in
[exercise 2 of the IGoR kit](../practice/igor.md), from the public IGoR
solicitation and checked against the practice proposal. Each row puts a passage of
the notes beside the passage of the solicitation it has to match.

<div class="pr-check" role="table" aria-label="Four checks of configs/my-igor.notes.md against the IGoR solicitation">
  <div class="pr-check__head" role="row">
    <span role="columnheader">In configs/my-igor.notes.md</span>
    <span role="columnheader">In the solicitation</span>
    <span role="columnheader">Result</span>
  </div>
  <div class="pr-check__row" role="row">
    <div class="pr-check__notes" role="cell" data-label="In the notes">
      <p><em>Base criteria with sub-criteria</em><br>
      Criterion 1: New max: 20 (reduced from 50 to its keep value)<br>
      Criterion 2: New max: 12 (reduced from 30 to its keep value)<br>
      Criterion 3: New max: 8 (reduced from 20 to its keep value)</p>
      <p><em>Uncertain encoding</em><br>the solicitation provides no point values</p>
    </div>
    <div class="pr-check__sol" role="cell" data-label="In the solicitation">
      <p>All proposals will be evaluated using the following evaluation criteria, listed in
      descending order of importance.</p>
      <cite>Appendix C, p. 4</cite>
    </div>
    <div class="pr-check__verdict" role="cell" data-label="Result">
      <b>Matches</b>
      <p>No points are published, and the groups' 50, 30 and 20 points follow the stated order.</p>
    </div>
  </div>
  <div class="pr-check__row" role="row">
    <div class="pr-check__notes" role="cell" data-label="In the notes">
      <p><em>Requirements, Not scored</em><br>
      R45. Address Criterion 4: Assessment of Proposed Cost/Price<br>
      (missing from the configuration)</p>
    </div>
    <div class="pr-check__sol" role="cell" data-label="In the solicitation">
      <p>Criterion 4: Assessment of Proposed Cost/Price. All proposals will be evaluated to
      determine the reasonableness or value of the estimated price/cost proposed to
      accomplish the technical approach.</p>
      <cite>Appendix C, p. 5</cite>
    </div>
    <div class="pr-check__verdict" role="cell" data-label="Result">
      <b>Rightly left out</b>
      <p>Cost is judged from the separate cost proposal (Appendix C.3), not the narrative.</p>
    </div>
  </div>
  <div class="pr-check__row" role="row">
    <div class="pr-check__notes" role="cell" data-label="In the notes">
      <p><em>Trace check failures</em><br>
      TA3: Layered Protocol Architecture and Standards: source quote 1 of 3 not found in the
      solicitation</p>
      <p><em>The quote, in the config</em><br>
      TA3 performers should describe a protocol stack supporting, at a minimum, the following
      abstractions: Intent; Protocols; Calibration; Hardware.</p>
    </div>
    <div class="pr-check__sol" role="cell" data-label="In the solicitation">
      <p>TA3 performers should describe a protocol stack supporting, at a minimum, the
      following abstractions:<br>
      &bull; Intent: Specifies what needs to be done in declarative terms ...<br>
      &bull; Protocols: Define standard processes ...<br>
      &bull; Calibration: Standardizes parameters ...<br>
      &bull; Hardware: Contains machine-specific settings ...</p>
      <cite>Appendix A, p. 7</cite>
    </div>
    <div class="pr-check__verdict" role="cell" data-label="Result" data-kind="act">
      <b>Criterion right; fix the quote</b>
      <p>The model joined four bullets into one sentence. Cut the quote to the words before
      the first bullet.</p>
    </div>
  </div>
  <div class="pr-check__row" role="row">
    <div class="pr-check__notes" role="cell" data-label="In the notes">
      <p><em>Requirements, Not scored</em><br>
      R49. Demonstrate compliance with software component standards and open-source
      alignment<br>(missing from the configuration)</p>
    </div>
    <div class="pr-check__sol" role="cell" data-label="In the solicitation">
      <p>Technical solutions that contain software elements with commercial-friendly
      open-source licenses (e.g., Massachusetts Institute of Technology, Berkley Software
      Distribution, or Apache 2.0) are preferred.</p>
      <cite>Appendix C, section 3.3.3, p. 7</cite>
      <p>... the evaluation may take into consideration the extent to which the proposed
      intellectual property (IP) rights structure and software components will potentially
      impact the ability to commercialize the technology and adhere to open-source
      solutions and/or standards.</p>
      <cite>Appendix C, Criterion 1, p. 5</cite>
    </div>
    <div class="pr-check__verdict" role="cell" data-label="Result" data-kind="act">
      <b>Gap: add it</b>
      <p>Reviewers may weigh it under Criterion 1, and no criterion asks for a license.</p>
    </div>
  </div>
</div>

### Example: making a correction

The last row is a gap. Unlike the draft described above, this one's list did include
the open-source preference, but no criterion scored it. The steps below add it to the
config by hand.

<ol class="pr-steps">
  <li>
    <h4>Pick the criterion that reads the right section</h4>
    <p>A proposal states its license where it describes its commercialization plan.
    <code>igor.commercialization</code> reads section 6, the Commercialization Strategy,
    so the requirement goes there. The base criteria, such as <code>arpah.merit</code>,
    keep the wording the base gives them.</p>
  </li>
  <li>
    <h4>Add the requirement to <code>look_for</code>, and its quote to <code>source</code></h4>
    <p>Copy the quote from the solicitation word for word, so that it can be found there.</p>
<pre class="pr-diff"><code>- id: igor.commercialization
  section: '6'
  name: Commercialization and Transition Strategy
  max: 6
  look_for: Consideration of commercial path, partnerships, and expertise necessary for transition;
    plans for establishing public-private partnerships, academic funding models, or sustained
<span class="del">    adoption paths; alignment with open data and metadata layer for ecosystem sustainability.</span><span class="add">    adoption paths; alignment with open data and metadata layer for ecosystem sustainability;
    software released under a named commercial-friendly open-source license (MIT, BSD or Apache
    2.0).</span>  source:
  - proposers should submit a Commercialization Strategy Narrative that ...
  - A key ingredient in IGoR's long-term success will be the open data and metadata layer ...
<span class="add">  - Technical solutions that contain software elements with commercial-friendly open-source
    licenses (e.g., Massachusetts Institute of Technology, Berkley Software Distribution, or
    Apache 2.0) are preferred.</span></code></pre>
  </li>
  <li>
    <h4>Dry-run again</h4>
<pre><code>python proposal_reviewer.py examples/igor-practice/proposal.md \
    --config configs/my-igor.yaml --dry-run

 section  found   words    chars  criterion
       6    yes      85      575  Commercialization and Transition Strategy (/6)</code></pre>
    <p>The mapping is unchanged and the config still loads. The criterion now asks for a
    named license. The practice proposal's section 6 says only "The software will be
    released as open source.", so a review can now report the missing license as a gap.
    The kit's revised proposal names Apache 2.0.</p>
  </li>
</ol>

## 4. Fix the section mapping

In the dry run, every criterion should show `found: yes` with a plausible word
count, and none should be flagged `⚠ TRUNCATED`. If any is wrong, run

```bash
python draft_config.py --revise configs/<short-name>.yaml --proposal PROPOSAL.docx
```

which dry-runs the config, sends the result and the draft's headings to the model,
writes the corrected config (keeping the old one as `.yaml.bak`) and dry-runs it
again. Repeat until the mapping is clean, or edit the YAML by hand. `--revise`
cannot change criteria or points, and it adds its notes after the drafting notes.
Use it again whenever a revised draft's headings change.

The model names any unnumbered subheading a criterion needs by copying its line
into `section_headings`, and the script writes a `heading_patterns` entry for it.
The model then gives each criterion the sections it reads, with `section` for one
or `sections` for several (for a base criterion, through `criteria_override`). A
criterion with several sections is scored on each batch of sections that fits
`max_section_chars`, and its score is the weighted mean, out of its own `max`.

The dry run lists "Sections no criterion reads"; the model must have a criterion
read each of them, or list it in `unscored_sections` when the solicitation does not
score it, such as references. The script raises `max_section_chars` and `num_ctx`
to fit the largest mapped section. If the revised config still has a row with `NO`
or `⚠ TRUNCATED`, or a section that is neither read nor listed as unscored, the
script asks the model once more, naming them, and keeps the reply with fewer of
them.

Check `unscored_sections` too: a section listed there is not reviewed. Read the new
mapping to check that each criterion reads the parts of the proposal it should.
Each criterion reads only its own sections, so a fix you write later must be in a
section its criterion reads (see [What a review can tell you](limits.md)).

## What the script does with your draft

**When drafting**, the model writes the config from the solicitation alone; none of
your draft's text is sent to it. With `--proposal`, the script uses the draft on
Rivanna after the model replies, for two things:

1. **Fitting the section-size cap.** It splits the draft into sections, finds the
   largest section a criterion reads, and raises `max_section_chars` and `num_ctx`
   to hold it, so that the models do not see only the start of a long section.
2. **A dry run** of the new config against the draft. It shows the section each
   criterion reads, whether it was found, its word count and any truncation, and
   its list of sections no criterion reads goes into the notes.

`--proposal` saves a separate dry run and shows a bad mapping at once. You can
leave it out and draft from the solicitation alone.

**When revising** (`--revise`), the draft is required, and two things from it go to
the model:

- the dry-run report: criterion names, section numbers, `found`, word counts;
- the draft's heading lines: `#` lines, short lines that open with a number or a
  code such as "TA1.", and short lines that are wholly bold or underlined, up to 400
  of them, each cut to 160 characters.

The model uses them to map each criterion to the headings your draft has. It does
not receive the text under the headings. The script then dry-runs its reply
against the draft, and asks the model once more if rows are still unresolved.

In both cases the model is the one the script drafts with: UVA's Kimi by default,
or a local Ollama model with `--model`. Neither is a commercial service.

## 5. Keep the config

Commit the config if you work in a clone you push from, but never the proposal, its
reports, or the `.notes.md` and `.bak` files (`.gitignore` excludes those). Then
[run the review](run.md).

## Without HPC access

The same prompt works in a chat window; the
[drafting prompt](../reference/drafting-prompt.md) page says which files to attach.
UVA's web interface ([open-webui.rc.virginia.edu](https://open-webui.rc.virginia.edu))
may see the draft. A commercial chatbot such as ChatGPT, Claude or Gemini may see
the solicitation, which is public, but never the draft.
