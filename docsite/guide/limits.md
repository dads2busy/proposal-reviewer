# What a review can tell you

## What it finds and what it misses

A review checks whether the proposal covers what the criteria ask for. It is a
weaker judge of how well the proposal argues its methods. We tested this on the
three fictional [practice proposals](../practice/index.md), each written with known
weaknesses:

- Weaknesses that a criterion names, or that the proposal itself states, were
  flagged in nearly every report: a missing project manager, risks without
  alternative approaches, computing paid for two of three years, an assessment
  with no reliability evidence.
- Subtler gaps in method were flagged less often. A missing power estimate for one
  sub-analysis of the NIH proposal appeared in 1 report of 3.
- A paragraph that addresses a requirement weakly usually passes. The NIH
  proposal argues that no biological variable matters beyond sex, and the models
  mostly accepted that argument.
- Something no criterion asks for is not reported, such as an advisory board
  described by role rather than by name.

A high score therefore means that the proposal has no gap the criteria name, not
that it has no weakness. The NIH practice proposal scored 85 to 92 of 100 with five
known weaknesses. Use the report to find what is missing, and have a colleague judge
the science.

The engine reads only the narrative text. A criterion that depends on attachments it
does not read (an org chart, letters of support, a separate data management plan)
can only be judged by what the narrative says about them; the report marks such
criteria "(attachment-based)". To have an attachment scored, merge it in (see
[Proposals in several files](several-files.md)).

## Comparing a revision with an earlier draft

A revision shows in the scores when the fix is large enough and sits in a section
the criterion reads. On the IGoR practice proposal, the three criteria whose
sections were fixed rose by 1 to 4 points, while the 13 unchanged criteria moved by
0.15 points on average.

How far a score moves between runs of the same draft depends on the proposal. In one
review of the NIH practice proposal, Innovation's four samples ranged from 7 to 11
of 12. This is why a review scores each criterion four times by default and prints
the range of those scores beside the mean. A change smaller than that range is
noise. A larger one may still be noise, because a whole review of an unchanged draft
can land higher or lower than another. Before you act on a change, review the
unchanged draft a second time and compare the revision with both reviews.

Use the same config for every review of a proposal; a new config is a new rubric
(see [Make a config](config.md#before-you-start)).

## A fix has to be where the criterion reads

Each criterion reads only its own sections; the dry run shows which. If a fix
belongs in a section that the criterion does not read, change the mapping with
`draft_config.py --revise` or by hand rather than move the text. On one real
proposal, a commercialization criterion got no credit for two revisions that added
commercialization material, until it was mapped to the sections where they had put
it.
