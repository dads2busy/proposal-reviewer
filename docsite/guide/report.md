# Read the report

The reports are written next to the proposal, or in `--outdir`. Open
`compliance_report_combined_<timestamp>.pdf` in Open OnDemand's file browser, or
copy it to your computer:

```bash
scp "<computing-id>@login.hpc.virginia.edu:~/path/to/compliance_report_combined_<timestamp>.pdf" .
```

## The files

Each run writes these files, stamped with the same `YYYYMMDD-HHMMSS` so repeated runs
do not overwrite each other:

- `compliance_report_combined_<ts>.md`, `.html` and `.pdf`: the report to read.
- `compliance_report_<model>_<ts>.md`: each model's full review, one per model.
- `compliance_report_keywords_<ts>.md`: which required phrases were found.

## What the combined report contains

1. **Overall scores:** each model's subtotal per rubric section, and its total.
2. **Top recommendations:** the most valuable fixes, ranked by one model after both
   have finished.
3. **Per-criterion scores** side by side. Each slot scores every criterion twice by
   default, so each column gives the mean of its samples, with the lowest and
   highest in brackets, as `7.5 (6–9)`. A ★ marks criteria where the models are 2 or
   more points apart; those scores deserve the least trust. "(attachment-based)"
   beside a name marks a criterion that rests mostly on attachments the engine
   does not read, so its score reflects only what the narrative says about them.
   "(N of M sections unparsed: MODEL)" means that model's reply for some of a
   criterion's sections could not be read; its score is the weighted mean of the
   sections that were read.
4. **Priority gaps:** criteria where both models took off points, ranked by points
   lost, with each model's reasons.
5. **Strengths:** criteria where both models gave at least 80% of the points.
6. **Required phrases** the keyword scan did not find.

## An example report

These are parts of the HTML report from one review of the
[IGoR practice proposal](../practice/igor.md) with `configs/arpa-h-igor.yaml`, run
on 2026-12-10 with the default models (Kimi in both slots). The PDF has the same
content. Long sections are cut where marked.

<figure markdown="span">
  ![The report heading and the overall scores table: subtotals for criteria C1, C2 and C3, keyword coverage 78%, and totals of 38.0 and 37.5 of 104](report-images/overall-scores.png){ loading=lazy }
  <figcaption>The heading says both columns are the same model run twice, and that each score is the mean of 2 samples. Then 1, Overall scores: a subtotal for each of the solicitation's criteria, and the total.</figcaption>
</figure>

<figure markdown="span">
  ![The first of the top recommendations, with a Do paragraph and a Why paragraph, and 15.5 points at stake](report-images/top-recommendations.png){ loading=lazy }
  <figcaption>2, Top recommendations: each names a criterion and the section it reads (§7.1), the points both columns lost on it, what to do and why. This is the first of seven.</figcaption>
</figure>

<figure markdown="span">
  ![The per-criterion scores table: sixteen criteria with their maximum points and each run's mean score with its range, such as 5.5 (4–7)](report-images/per-criterion.png){ loading=lazy }
  <figcaption>3, Per-criterion scores: the mean of each slot's samples, with the lowest and highest in brackets. No criterion has a ★, because the two columns are never 2 or more points apart.</figcaption>
</figure>

<figure markdown="span">
  ![The first priority gap, team expertise across all four technical areas, with the gaps each run named](report-images/priority-gaps.png){ loading=lazy }
  <figcaption>4, Priority gaps: the reasons each run gave for the points it took off, ranked by points lost. The report lists every reason; seven of the first gap's are shown here.</figcaption>
</figure>

<figure markdown="span">
  ![The missing phrases table, ten phrases such as project manager and software architect, followed by the final totals](report-images/missing-phrases.png){ loading=lazy }
  <figcaption>6, Missing phrases, and 7, Final. Section 5, Strengths, is empty in this review: no criterion got 80% of its points from both columns, which is expected for a practice draft written with weaknesses. The missing "project manager" and "software architect" match recommendation 2 and the kit's answer key.</figcaption>
</figure>

For each criterion, a model sees only the criterion, what reviewers look for (from
the config), and the matching section of the proposal. It awards 0 to the maximum
points and lists strengths and gaps. A criterion whose section cannot be found gets
0 without a model call. The keyword scan is reported separately and does not change
any score.

## The scoring scale

Since 2026-12-09 the models score on a stated scale:

| Score | When |
|---|---|
| Full points | everything the criterion asks for is addressed with specifics |
| About three quarters | all of it is addressed, with minor gaps |
| About half | required elements are missing or only asserted |
| About a quarter | the topic is only touched on |
| 0 | it is not addressed |

Before, they were told only to be critical, and Kimi scored weak proposals lower. Do
not compare a score from before that date with one from after it; review the
earlier draft again instead.

## UVA-only reviews

The default review scores each criterion four times with Kimi (two slots of two
samples). That shows whether its scores are stable, not whether a second,
independent model agrees, and the combined report says so. For a second opinion,
run a [hybrid review](run.md#choosing-the-models): Kimi plus a local model on a GPU
node.

## Hybrid reviews

In a hybrid review, the two models' totals are not on the same footing.
`qwen2.5:32b` rarely scores low, so the gap is largest on weak drafts: on the weak
IGoR practice proposal Kimi gave 39 and qwen 67.5 of 104. Use the gaps that both models name, which are what the priority gaps and
recommendations are built from, rather than either total.

Before you act on a score, read [What a review can tell you](limits.md).
