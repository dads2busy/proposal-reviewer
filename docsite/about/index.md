# About

Desk Reject is a proposal reviewer. It scores a grant proposal draft against the
rubric of the funding opportunity it answers, and writes a report of strengths,
gaps and recommended fixes. It is built for UVA researchers and runs on UVA's research computing.

## Drafts never reach a commercial provider

An unpublished proposal must not be sent to a commercial third party. The reviewer
uses two kinds of model, and both stay inside UVA:

- **UVA RC GenAI** (Kimi K2.5), a service that UVA Research Computing hosts. Its
  API answers from some Rivanna nodes and not from outside UVA (see
  [UVA RC GenAI access](../reference/uva-access.md)).
- **A local model** (`qwen2.5:32b` or `gemma3:27b`) run with Ollama on a Rivanna GPU
  node that your job holds, or on your own computer.

The configs in this repository name only these two, and the project does not add
OpenAI, Anthropic, Google or any other commercial API. A config names its models,
so do not point one at a commercial service. The solicitation is public, so it may
go anywhere; the draft goes only to these two.

## How a review works

```mermaid
flowchart TB
    A[Proposal file] --> B[Extract the text and<br/>split it into numbered sections]
    B --> D{Dry run: does every<br/>criterion find its section?}
    D -- no --> E[Fix the config]
    E --> D
    D -- yes --> F[Model A scores each criterion]
    F --> G[Model B scores each criterion]
    G --> H[Keyword scan for required phrases]
    H --> I[One model ranks the top recommendations]
    I --> J[Combined report: md, html, pdf]
```

The config names, for each criterion, what reviewers look for, its points and the
section of the proposal it reads. Each model sees one criterion and its section at a
time, scores it on a stated scale and lists strengths and gaps, twice by default.
The keyword scan checks for exact phrases a sponsor requires and does not change any
score. One model then ranks the fixes worth making first, and the combined report
puts both models' scores side by side. Details are in
[Read the report](../guide/report.md).

Two models from different families give two independent opinions. The default
review uses Kimi in both slots, which shows whether its scores are stable rather
than whether a second model agrees; a [hybrid review](../guide/run.md#choosing-the-models)
adds a local model from another family.

## Source and history

The code is at
[github.com/dads2busy/proposal-reviewer](https://github.com/dads2busy/proposal-reviewer).
It grew out of a script written for one DOE proposal that used two commercial
models, and was rebuilt to work for any funding opportunity from a config file and
to keep drafts at UVA.

## Contact

Aaron D. Schroeder, Research Associate Professor, Social and Decision Analytics
Division, Biocomplexity Institute, University of Virginia:
[ads7fg@virginia.edu](mailto:ads7fg@virginia.edu). Write with questions, problems
or a sponsor you would like a base config for, or open an
[issue on GitHub](https://github.com/dads2busy/proposal-reviewer/issues).
