**FICTIONAL PRACTICE PROPOSAL.** Written for training on proposal-reviewer. The
project, people, organizations, data and results are invented. It follows the
outline of ARPA-H's IGoR Technical and Management Proposal (Appendix C.1) and has
known weaknesses, listed in this folder's README.

# 1. Proposal Summary

LOOM (Linked Open Orchestration of Models) will build a closed-loop research system
for acute kidney injury (AKI), a condition that affects roughly one in five
hospitalized adults and for which no drug has been approved to prevent or reverse
the injury. AKI is a good test bed for IGoR because its biology spans scales, from
tubular epithelial cell stress over minutes, to nephron loss over weeks, to chronic
kidney disease over years, and because standardized in vitro systems for it
already exist.

LOOM addresses all four Technical Areas. In TA1 we will build modular, mechanistic,
multiscale digital twins of the injured kidney that couple a cell-level model of
proximal tubule stress to a tissue-level model of inflammation and repair. In TA2 a
New Science Engine will compare twin predictions with incoming data, find the
knowledge gaps where the twins disagree with experiment or with each other, generate
hypotheses, and design the experiments that would resolve them, explaining its
reasoning at every step. In TA3 we will express those experiments in a layered
protocol format, separating the scientific intent from the protocol steps, the
calibration of each instrument and the hardware that runs it, so that one experiment
can run unchanged in different laboratories. In TA4 two partner laboratories,
Cedar Ridge Laboratory and the Northfield Institute screening core, will execute
those protocols and return model-ready data.

Our targets follow the program's metrics. By the end of Phase I we will close the
loop within our own team: the New Science Engine proposes an experiment, a partner
lab runs it, and the result updates the twin without manual data handling. By Phase
II we will reach at least 85% inter-laboratory concordance on repeated assays across
three laboratories, and by Phase III we expect a 10x reduction in experimental cycle
time compared with the same question answered by our current manual workflow.

The novelty of LOOM lies in treating disagreement between models as the main signal.
Most AI systems for science rank hypotheses by plausibility. LOOM ranks them by how
much an experiment would reduce the disagreement between mechanistic twins, which
gives the system a quantitative reason for each experiment it requests.

# 2. Goals and Impact

Acute kidney injury is common, costly and poorly treated. Patients who survive an
episode carry a higher lifetime risk of chronic kidney disease and dialysis. The
basic biology of the injury is studied in many laboratories, but results are hard
to compare: protocols differ, cell sources differ, and readouts are reported in
incompatible formats. Progress is slow because each laboratory answers its own
questions in its own way.

LOOM's goal is to change how AKI research is done. A shared set of digital twins,
a reasoning engine that decides which experiments matter, and laboratories that run
standardized protocols would let a question that now takes a season of work be
answered in weeks. We believe this could transform the field and, in time, help
patients.

The team has worked toward this for several years. The PI's group built KidneyFlow,
a published ordinary differential equation model of proximal tubule energy
metabolism, which will be the starting point for the cell-level twin. The Northfield
Institute group developed an open data format for high-content imaging that will be
extended for TA3. LOOM builds on both, but neither the closed loop nor the protocol
layer exists today; both are new work under this award.

# 3. Gantt Chart Timeline

The full schedule is in section 10. In summary: Phase I (months 1 to 18) builds the
components and closes the loop within the team; Phase II (months 19 to 36) adds a
third laboratory, multicellular systems and cross-team interoperability; Phase III
(months 37 to 60) scales the marketplace and opens the system to outside
researchers.

# 4. Technical Plan

## System architecture and interfaces

LOOM has four components that exchange data through versioned, documented
interfaces. The twins (TA1) expose a prediction service: given conditions and a
readout, they return a predicted value with uncertainty. The New Science Engine
(TA2) reads predictions and observations, writes experiment requests, and records
the reasoning behind each request. Experiment requests are written in the TA3
protocol format and sent to the marketplace (TA4), which returns results with full
provenance. Every interface is defined in a public schema so that other IGoR teams
can connect to any component.

All components run as containers, so that the Independent Verification and
Validation partner can rebuild and rerun any result. Each model release ships with a
model card describing its intended use, training data and known limits.

## TA1. Mechanistic digital twins of kidney injury

The TA1 twins are modular, mechanistic and multiscale. The cell-level module extends
KidneyFlow to represent mitochondrial stress, ATP depletion and the switch between
repair and cell death in proximal tubule cells. The tissue-level module is an
agent-based model of a tubule segment, with immune cell recruitment and fibroblast
activation. The two modules are coupled through shared state variables, so either
can be replaced by an alternative implementation without changing the other.

Each twin reports uncertainty quantification for every prediction, using ensembles
of parameter sets fitted to existing public datasets. Disagreement between ensemble
members, and between alternative modules, is passed to TA2 as a measure of where the
twins are least reliable.

In Phase I we will calibrate the cell-level module against cisplatin and
ischemia-reperfusion injury in proximal tubule cell lines. In Phase II we will add
kidney organoids, which bring multicellular structure, and extend the tissue module
to match. Twin outputs use community ontologies for cell types and readouts, so that
results can be compared across teams.

## TA2. New Science Engine

The New Science Engine has three stages. The first finds knowledge gaps: conditions
where twin predictions disagree with each other or with recent data by more than
their stated uncertainty. The second generates candidate hypotheses that would
explain each gap, drawing on the twins' mechanisms and on the literature. The third
designs experiments, choosing the one whose expected result would most reduce the
disagreement, subject to cost and laboratory availability.

The engine is built on an open-weight language model for literature reasoning, so
that its behavior can be inspected and reproduced. Every request it makes carries a
written rationale: the gap it targets, the hypotheses it distinguishes, and the
predicted outcome under each. Researchers can accept, edit or reject a request
before it is sent to a laboratory; the engine is designed to help human
investigators, not to replace them.

We will measure the engine's value with a usability study in Phase II, in which
domain scientists compare its experiment choices with their own on the same
knowledge gaps, scored by an expert panel blinded to the source.

## TA3. Interoperable experimental procedures

TA3 separates each experiment into four layers. The intent layer states the
scientific question and the measurement required, independent of any laboratory.
The protocol layer gives the steps. The calibration layer records how each
instrument's readings map to physical units, so that values from different sites are
comparable. The hardware layer maps steps to the specific instruments at each site.

A protocol written once can therefore run at any laboratory that supports the
hardware layer for its steps. We will start with three experimental modalities:
viability and ATP assays, high-content imaging of mitochondrial morphology, and
targeted transcriptomics. Quality control checks run at each layer, and any deviation
is logged as an exception against the experiment, so that we can report exceptions
per experiment as a measure of protocol robustness.

## TA4. Experiment marketplace

In Phase I the marketplace has two laboratories. Cedar Ridge Laboratory runs cell
line assays on an automated liquid-handling platform, and the Northfield Institute
screening core runs high-content imaging. Both will implement the TA3 hardware layer
for their instruments. In Phase II a third laboratory joins, chosen with the program
team, and we will measure inter-laboratory concordance on a shared panel of
reference assays, with a target of at least 85%.

Laboratories return results with full provenance, including protocol version,
calibration record and raw instrument files, deposited in a public repository after
quality control. The marketplace scheduler assigns each request to a laboratory by
capability, queue length and cost.

## Integration, IV&V, collaboration, and management

We will work with the IV&V partner from the start. Every software release is
containerized and accompanied by model cards and test data, and we will take part in
the biannual reviews. We will follow the program's request for comment (RFC) process
for shared interfaces and take part in bake-offs between teams, and we will sign the
Associate Performer Agreement to share data and interfaces with other performers.

# 5. Mitigation/Contingency Plans and Alternative Approaches

**Risk: the twins are too slow for the closed loop.** The agent-based tissue module
may take hours per simulation, slowing the engine's experiment design. Mitigation:
we will train surrogate models on twin outputs for use during experiment design, and
run the full twin only to confirm the chosen experiment.

**Risk: inter-laboratory concordance falls short of 85%.** Differences in cell
handling may dominate. Mitigation: the calibration layer and shared reference
standards are designed to expose these differences, and we will add a shared cell
source if needed. Alternative approach: if concordance is still below 85% at month 12,
we will move the disputed assays to the Northfield screening core alone for Phase I
and measure concordance on a reduced panel of three assays with tighter tolerances.

**Risk: the New Science Engine proposes hypotheses the twins do not support.** The
language model that reads the literature may produce claims with no mechanistic
basis. Mitigation: every candidate hypothesis must be expressed as a change to a TA1
model parameter or structure and simulated before it is ranked; candidates that
cannot be expressed this way are discarded. Alternative approach: if more than 30% of
ranked hypotheses fail this check at month 9, we will replace free-text generation
with a constrained search over model perturbations, using the language model only to
rank candidates by literature support.

**Risk: other teams do not adopt the protocol format.** Interoperability depends on
agreement across performers. Mitigation: we will bring the format to the
Domain-Driven Design workshop as a draft, not a finished standard, and revise it
through the RFC process. Alternative approach: if no consensus forms by month 15, we
will write translators between our format and each other team's format, so that our
laboratories can still run their protocols.

**Risk: coordination across three organizations slows integration (managerial).**
Mitigation: a single integration backlog, a monthly integration test that runs one
full loop end to end, and a project manager with authority to reassign work across
TAs. Alternative approach: if two monthly integration tests in a row fail, the
software architect freezes interface changes until the loop runs again.

For the first risk, the alternative approach to surrogate models is to restrict the
closed loop to the cellular scale, where a simulation takes minutes, and to run the
tissue scale only at the phase reviews.

# 6. Commercialization Strategy Narrative

We expect LOOM to be of wide interest. Pharmaceutical companies developing kidney
therapies, contract research organizations, and academic laboratories could all use
its components. The protocol format could become a standard for automated
laboratories, and the New Science Engine could be applied to other diseases.

The software will be released as open source under the Apache 2.0 license. Revenue
will come from a hosted service: academic laboratories use it free of charge, and
companies pay an annual subscription for private workspaces and priority access to
the marketplace laboratories, with a fee per experiment run through the marketplace.
Two partners have signed letters of intent. Halvern Therapeutics, which is developing
two kidney injury therapies, will pilot the hosted service in Phase II and has
committed USD 250,000 in kind (assay time and compound libraries). Corvel Automation,
which sells laboratory robots, will build the hardware layer of the protocol format
into its control software. We estimate that 40 companies and 120 academic groups
work on kidney injury in the United States, and plan for 8 paying subscribers by the
end of Phase III, which would cover the hosted service's operating cost. Lakeside
University's technology transfer office will form the company in Phase II.

# 7. Capabilities/Management Plan

## 7.1 Team expertise

The team covers all four Technical Areas. TA1 is led by the PI, whose group built
KidneyFlow and has published on kidney metabolism for over a decade, with a
co-investigator in agent-based tissue modeling. TA2 is led by a machine learning
group at Lakeside University with experience in language models for scientific
literature. TA3 is led by the Northfield Institute data standards group, which
developed an open imaging data format now used by several consortia. TA4 is
delivered by Cedar Ridge Laboratory and the Northfield screening core, which together
have run more than two million automated assays.

## 7.2 Principal investigator and organization

Dr. Jordan Avery, Professor of Biomedical Engineering at Lakeside University, is the
principal investigator and is responsible for the technical direction of LOOM.
Lakeside University is the prime performer; the Northfield Institute and Cedar Ridge
Laboratory are subcontractors. The leads of the four Technical Areas meet weekly.
Dr. Priya Raman, a project manager at Lakeside University's research operations
office with eight years of experience on multi-site federal awards, is responsible
for day-to-day project management, cross-team integration, delivery tracking and
reporting. Dr. Tomas Lindqvist of the Northfield Institute, who designed the
institute's open imaging data format, is the software architect, responsible for
interface design, cross-team interoperability and architectural consistency; he has
final authority over changes to shared interfaces.

# 8. Biographical Information

Biographies for the PI and the four Technical Area leads are provided separately.

# 10. Project Schedule

| Phase | Months | Milestone |
|---|---|---|
| I | 1 to 6 | Twin modules and interfaces defined; protocol format draft |
| I | 7 to 12 | First automated experiment requested by the engine and run at a partner lab |
| I | 13 to 18 | Closed loop within the team on cell line assays |
| II | 19 to 27 | Third laboratory joins; organoid models added to TA1 |
| II | 28 to 36 | At least 85% concordance across three laboratories; usability study |
| III | 37 to 48 | Marketplace scaled; outside researchers onboarded |
| III | 49 to 60 | 10x cycle-time improvement demonstrated |

# 11. Task Description Document (digest)

- Task 1: Twin development (TA1). Deliverables: cell-level and tissue-level modules,
  calibration reports, model cards. Milestones as in section 10.
- Task 2: New Science Engine (TA2). Deliverables: gap finding, hypothesis generation
  and experiment design services; usability study report.
- Task 3: Protocol architecture (TA3). Deliverables: four-layer protocol
  specification, protocol library for three modalities, quality control reports.
- Task 4: Marketplace (TA4). Deliverables: two laboratories online in Phase I, three
  in Phase II; concordance reports.
- Task 5: Integration and IV&V. Deliverables: containerized releases, biannual
  review materials.

# 9. References Cited

References are omitted from this practice proposal.
