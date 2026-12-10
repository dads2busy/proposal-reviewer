---
title: Desk Reject - A Proposal Reviewer
hide:
  - toc
---

<div class="pr-hero" markdown="0">
  <div>
    <h1>Score your proposal against its rubric before you submit.</h1>
    <p>Two model reviews of every criterion in the funding opportunity, with the gaps each one finds and the fixes worth making first. It runs on UVA's own models, so your draft stays at UVA.</p>
    <div class="pr-hero__actions">
      <a class="md-button md-button--primary" href="get-started/">Get started</a>
      <a class="md-button" href="practice/">Try a practice proposal</a>
    </div>
  </div>
  <figure class="pr-hero__fig">
    <div class="pr-bars" role="img" aria-label="Three criteria of the IGoR practice proposal before and after a revision: risk mitigation 1.25 to 4.0 of 4; management roles 2.25 to 6.0 of 10; commercialization 1.75 to 3.0 of 6.">
      <div class="pr-bars__row"><span class="pr-bars__name">Risk and alternatives</span><span class="pr-bars__track"><i class="pr-bars__before" style="width:31%"></i><i class="pr-bars__after" style="width:100%"></i></span><span class="pr-bars__val">1.25 → 4.0 / 4</span></div>
      <div class="pr-bars__row"><span class="pr-bars__name">Management roles</span><span class="pr-bars__track"><i class="pr-bars__before" style="width:22.5%"></i><i class="pr-bars__after" style="width:60%"></i></span><span class="pr-bars__val">2.25 → 6.0 / 10</span></div>
      <div class="pr-bars__row"><span class="pr-bars__name">Commercialization</span><span class="pr-bars__track"><i class="pr-bars__before" style="width:29%"></i><i class="pr-bars__after" style="width:50%"></i></span><span class="pr-bars__val">1.75 → 3.0 / 6</span></div>
      <div class="pr-bars__key"><span><i class="pr-bars__before"></i>first draft</span><span><i class="pr-bars__after"></i>revised</span></div>
    </div>
    <figcaption>Three criteria of the fictional IGoR practice proposal, before and after a revision that addressed the gaps the review named. Mean of four scores each.</figcaption>
  </figure>
</div>

<div class="pr-counts" markdown="0">
  <span><b>4</b> scores per criterion</span>
  <span><b>9</b> sponsor base configs</span>
  <span><b>3</b> practice proposals with answer keys</span>
  <span>runs on Rivanna with UVA RC GenAI</span>
</div>

<div class="pr-blocks" markdown="0">
  <section class="pr-block" style="--swatch:var(--pr-ramp-1)">
    <h2>Get started</h2>
    <p>What you need (a Rivanna account, an allocation, RC GenAI access), your API key, and a one-command install.</p>
    <a class="pr-block__link" href="get-started/">Set it up</a>
  </section>
  <section class="pr-block" style="--swatch:var(--pr-ramp-2)">
    <h2>Practice</h2>
    <p>Review a fictional ARPA-H, NIH or NSF proposal with known weaknesses, then compare your report with the answer key.</p>
    <a class="pr-block__link" href="practice/">Pick a practice kit</a>
  </section>
  <section class="pr-block" style="--swatch:var(--pr-ramp-3)">
    <h2>Make a config</h2>
    <p>Draft a config from the solicitation, check its criteria and points against the solicitation, and fix the section mapping.</p>
    <a class="pr-block__link" href="guide/config/">Make a config</a>
  </section>
  <section class="pr-block" style="--swatch:var(--pr-ramp-3)">
    <h2>Run a review</h2>
    <p>Submit the review as a batch job, choose the models, and follow it. You can log out while it runs.</p>
    <a class="pr-block__link" href="guide/run/">Run a review</a>
  </section>
  <section class="pr-block" style="--swatch:var(--pr-ramp-4)">
    <h2>Read your report</h2>
    <p>Scores with their range, the gaps both models name, and the fixes ranked first. Know what a high score does and does not mean.</p>
    <a class="pr-block__link" href="guide/report/">Read the report</a>
  </section>
  <section class="pr-block" style="--swatch:var(--pr-muted)">
    <h2>When something fails</h2>
    <p>Each error message the scripts print, what it means, and how to fix it.</p>
    <a class="pr-block__link" href="reference/troubleshooting/">Troubleshooting</a>
  </section>
</div>

## Why your draft stays at UVA

An unpublished proposal should not go to a commercial AI provider. The reviewer
sends your draft to UVA's RC GenAI service, which UVA hosts, or to a model running on
a GPU node your job holds. The configs in this repository name only those, and the
project does not add commercial providers such as OpenAI, Anthropic or Google. See
[About](about/index.md) for how a review works.

## What a review is for

A review tells you which of the rubric's requirements your draft leaves out or only
asserts, so you can fix them before submission. It is a weaker judge of whether
your methods are sound; have a colleague read the science. See
[What a review can tell you](guide/limits.md).
