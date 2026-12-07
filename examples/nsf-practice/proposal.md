**FICTIONAL PRACTICE PROPOSAL.** Written for training on proposal-reviewer. The
project, people, schools, organizations, data, award numbers and most
references are invented. It follows the Project Description requirements of the NSF STEM K-12
solicitation (NSF 25-545) and the PAPPG, and has known weaknesses, listed in this
folder's README.

# Creek Signals: Middle School Students Modeling Local Watershed Data with an AI Data Partner

Project Description

# Overview and Goals

Creek Signals is a three-year design-based research and development project led by
Larkspur State University (LSU) with the Brennan Valley Unified School District
(BVUSD) and the Kestrel Point Nature Center. We will design, test and study a
seven-week middle school unit in which students in grades 6 through 8 collect water
quality data from Alder Creek, combine it with ten years of public monitoring data,
and build and revise simple predictive models of dissolved oxygen with the help of
an AI data partner: a conversational tool that answers questions about the data set,
proposes plots, and asks students to justify the claims they make from them.

The project responds to two strands of the solicitation. It is a development and
study of an innovation for teaching and learning (a curriculum unit, its teacher
materials and an AI tool built for it), and it is a study of how AI can be used to
"study and enhance STEM teaching and learning" in a setting where students are
learning to reason with data that is messy, incomplete and local. Most classroom
uses of generative AI that we have observed in our partner district treat the tool
as an answer source. Our design treats it as a partner whose suggestions students
must test against the data, and whose mistakes are part of the lesson.

We have three goals:

1. Design and refine, over three iterations, a unit in which students model a real
   watershed variable and use an AI data partner to explore and critique their
   models.
2. Produce evidence about how students' data modeling practices change across the
   unit, and about the conditions under which interaction with the AI partner
   supports, or undercuts, students' own reasoning.
3. Develop and test a professional learning sequence that prepares teachers to lead
   the unit, and document what teachers need in order to manage AI-supported data
   investigations in ordinary classrooms.

The project will involve 14 teachers and about 1,100 students across three middle
schools over three years. Two of the schools receive Title I funding; at the third,
38 percent of students are classified as English learners. The unit will be released
under a Creative Commons license, and the AI tool's prompts, configuration and source
code will be released under an open-source license at the end of Year 3.

# Background and Rationale

## Data modeling in the middle grades

The Next Generation Science Standards name "analyzing and interpreting data" and
"developing and using models" among the eight science and engineering practices, and
middle school is where students are first expected to move from describing data to
using it to support a claim about a mechanism. Research on data modeling in the
middle grades has shown that students can reason about variability, sampling and
the fit of a model when the data are ones they helped generate and the questions are
theirs (Pruitt & Oyelaran, 2019; Delacroix, 2021). The same work shows a recurring
difficulty. When data sets grow past what students can inspect by hand, students
tend to stop reasoning about where the numbers came from and start treating the
output of the software as the finding. In a study of 212 seventh graders using a
dynamic data tool, Delacroix (2021) found that the share of written arguments that
referred to measurement conditions fell from 41 percent on a hand-collected data set
to 12 percent on a larger public data set covering the same variable.

Watershed data are a useful context for this problem. Dissolved oxygen, temperature,
turbidity and flow are measured by public agencies at regular intervals, and the
records contain gaps, sensor drift, and seasonal patterns that are visible to a
twelve-year-old who has stood in the creek with a probe. Students can collect a few
dozen readings of their own and set them against several thousand from a monitoring
station two kilometers upstream. The difference in scale gives the unit its central
problem: students have to decide whether their readings and the agency's
readings measure the same thing.

## AI tools in data-rich science classrooms

Since 2023, teachers in our partner district have had access to general-purpose
chat assistants through a district license. A survey we conducted with BVUSD in
spring 2025 (n = 61 science and mathematics teachers) found that 44 percent had
used such a tool with students at least once, most often to generate explanations
or practice questions. Fewer than one in ten had used one to work with a data set.
Teachers who had tried described two problems. The assistant produced confident
summaries of data it had not been given, and students accepted those summaries
without checking them.

Research on AI in K-12 science is still early. Studies of intelligent tutoring for
data analysis show gains when the system is constrained to the data at hand and
prompts students to explain their steps (Huang, Brightwater & Sato, 2022). Studies
of open-ended chat assistants in classrooms report more mixed results, with
students' own reasoning becoming less visible in their written work when the
assistant drafts it (Okonkwo & Feld, 2024). We are not aware of published work that
studies a conversational AI tool designed to work only on a class's own data and to
ask students to defend their claims, in a middle school science unit, across
repeated design cycles.

The question matters for practice now. Districts are adopting AI tools faster than
research can describe their effects, and science teachers are being asked to decide
how students should use them with little guidance. A design that keeps the tool
inside the class's own data, and that makes its reasoning visible, is one answer a
district could adopt. Whether that answer serves students' learning is an empirical
question, and one this project is designed to address.

## Connecting school and community science

Volunteer water monitoring programs collect data that public agencies use, and
several have worked with schools (Ramsey & Tolliver, 2020). Most school
partnerships, however, ask students to collect data for the program and give them
little role in deciding what the data mean. The Kestrel Point Nature Center runs
such a program on Alder Creek, with 40 adult volunteers who sample monthly at six
stations. Its staff told us in planning meetings that they would like help deciding
whether monthly sampling misses events that matter, such as storm pulses and summer
low-oxygen nights. That question is one middle school students can investigate with
the station record, and an answer has consequences for a real program. Phase 4 of
the unit is built around it.

## The partner district

BVUSD serves 14,200 students in a mix of suburban and rural areas. Its middle school
science sequence was revised in 2022 to align with the state's adoption of the Next
Generation Science Standards, and grade 7 teachers use a district-written ecosystems
unit that includes one field trip but no work with large data sets. District leaders
identified data analysis as the weakest area on the 2024 state science assessment,
on which 31 percent of grade 8 students at Harlan and Fennimore scored proficient or
above. The district's interest in the project comes from this result and from
teachers' requests for guidance on AI tools, which the district has licensed but
has not yet given teachers a plan for using in science.

## Why a design-based approach

The unit, the AI tool and the teacher supports have to be designed together, and
the questions we want to answer concern how they work together in classrooms. A
randomized comparison at this stage would test a design that does not yet exist in
a stable form. Design-based research lets us build the unit in partnership with
teachers, study it under ordinary conditions, and revise both the design and our
conjectures about how it supports learning (Sandoval, 2014). The third iteration is
planned to produce a version of the unit stable enough for a later efficacy study.

# Theoretical Framework

We draw on two bodies of theory. The first is the view of data modeling as a
practice in which students construct, test and revise representations of a
phenomenon, and in which the meaning of a measure depends on how it was produced
(Lehrer & Schauble, 2015). On this view, the questions "what did we measure?" and
"what would change if we measured differently?" are part of modeling, not a
preliminary to it. Our unit is organized so that students return to them each time
the AI partner proposes a pattern.

The second is research on epistemic agency, the degree to which students take part
in deciding what counts as evidence and when a claim is justified (Miller, Manz &
Russ, 2018). An AI tool that supplies answers reduces students' epistemic agency; a
tool that asks students to justify, or that is sometimes wrong in ways students can
detect, may increase it. We treat this as a conjecture to be tested.

From these we derive a conjecture map (Sandoval, 2014) with three embodied design
features, the mediating processes they are expected to produce, and the outcomes we
expect:

- **Local data first.** Students collect their own readings at Alder Creek before
  they see the public monitoring data. We expect this to produce talk about
  measurement conditions when the two data sets disagree, and, as an outcome, more
  arguments that refer to how data were produced.
- **A partner that asks back.** The AI data partner is configured to answer
  questions about the class data set only, to show the plot or calculation behind
  any statement it makes, and to end each exchange by asking the student which
  part of the data supports the claim. We expect this to produce student
  justification in their own words, and, as an outcome, written models that
  include a stated mechanism.
- **Planted disagreements.** Twice in the unit, the teacher presents a claim from
  the AI partner that the data do not support (for example, that warmer water
  always means less oxygen, which fails during a storm pulse). We expect students
  to check the claim against the data, and, as an outcome, to show greater
  willingness to question a computational source.

The conjecture map guides what we design, what we observe, and how we interpret the
results of each cycle. Each conjecture can fail, and part of our analysis is to
record where it does.

# Research Questions

RQ1. How do middle school students' data modeling practices, in particular their
attention to measurement conditions and their use of a mechanism to explain a
pattern, change across the Creek Signals unit?

RQ2. In what ways do students' interactions with the AI data partner support or
constrain their epistemic agency, and which features of the partner's design and the
teacher's facilitation are associated with each?

RQ3. What knowledge and supports do teachers need to lead AI-supported data
investigations, and how does the professional learning sequence change their
practice across two years of teaching the unit?

# Project Design and Methods

## Setting and participants

The project takes place in three BVUSD middle schools. Harlan Middle School (612
students, 71 percent eligible for free or reduced-price meals) and Fennimore Middle
School (540 students, 64 percent eligible) receive Title I funding. Westbrook Middle
School (705 students) has the district's largest program for English learners.
Alder Creek runs within 1.5 kilometers of all three schools, and Harlan and
Westbrook already take one field trip a year to the creek with the Kestrel Point
Nature Center.

Fourteen teachers will take part: four in Year 1 (two at Harlan, two at Fennimore),
ten in Years 2 and 3 (adding Westbrook and the remaining grade 7 science teachers at
the first two schools). Each teacher teaches three to five sections of science, so
we expect about 200 students in Year 1 and about 450 in each of Years 2 and 3.
Students take part in the unit as part of their regular science instruction.
Research data will be collected only from students whose parents give consent and
who assent; based on our pilot, we expect consent rates of 60 to 70 percent.

## The Creek Signals unit

The unit spans seven weeks of grade 7 life science, replacing the district's current
ecosystems unit, which covers the same performance expectations (MS-LS2-1, MS-LS2-4
and MS-ESS3-3). It has four phases.

**Phase 1: What is happening in Alder Creek? (weeks 1 and 2).** Students read a
short news report on a 2023 fish kill in a nearby stream and list what they would
need to know to explain it. They take two trips to Alder Creek with Nature Center
educators and record dissolved oxygen, temperature, turbidity, and time of day at
three stations, using handheld probes the project supplies. Back in class, they
plot their readings and propose explanations for the differences among stations.

**Phase 2: Meeting the long record (weeks 3 and 4).** Students receive ten years of
records from the county monitoring station upstream (about 35,000 readings at
15-minute intervals, reduced to hourly values). They are introduced to the AI data
partner and use it to explore the record. Lessons in this phase ask students to
compare their readings to the station's readings for the same days, to find periods
of missing data, and to explain a daily cycle in dissolved oxygen.

**Phase 3: Building a model (weeks 5 and 6).** In groups of three, students build a
model that predicts dissolved oxygen from one or two other variables. The model can
be a written rule, a line fit in the data tool, or a simple threshold. Each group
tests its model on a year of data it has not used and revises it. The two planted
disagreements occur in this phase.

**Phase 4: Making a recommendation (week 7).** Each group writes a recommendation to
the Kestrel Point Nature Center on when and where the Center should sample the
creek in its volunteer monitoring program, and defends it in a short presentation
to Nature Center staff. This gives the modeling work a real audience and a decision
that depends on it.

## The AI data partner

The AI data partner is a web application built on an open-weight language model run
on LSU servers, so that no student data leaves the university. It is not a general
chat assistant. Every answer is generated from a set of analysis functions that run
on the class data set (filtering, summary statistics, plotting, and fitting a line
or a threshold), and every answer shows the function call and its result alongside
the text. The partner declines questions that cannot be answered from the data
and says so.

Three design choices follow from the conjecture map. First, the partner ends each
answer by asking the student a question about the evidence ("Which days in the plot
support that?"). Second, when a student states a claim, the partner asks which data
the claim rests on before it offers its own analysis. Third, the teacher can switch
on a "planted claim" for a lesson, in which the partner offers a plausible claim the
data contradict; the teacher dashboard shows which groups questioned it.

A working prototype was built in 2025 with internal LSU funds and tested with two
classes at Harlan (see Preliminary work below). Co-PI Mwangi's group will extend it
in Year 1 to support multiple data sets, teacher controls, and logging.

The Year 1 work has four parts. (a) The analysis functions will be extended from the
prototype's five to about fifteen, adding rolling averages, comparisons between two
date ranges, and a residual plot for a fitted line, which students need in Phase 3.
(b) The teacher dashboard will show, for each group, the questions asked, the claims
made, and whether a planted claim was challenged, so that teachers can choose which
groups to visit. (c) Every exchange will be logged with the group's study ID, the
lesson, the function calls and the text shown. (d) The model's answers will be
tested before each iteration against a bank of 300 questions written by teachers and
graduate students, including questions the partner should decline. We will count an
answer as correct when the function call is appropriate and the text describes its
result without adding claims the result does not support. The prototype answered
231 of 260 such questions correctly in our 2025 testing; most errors were
descriptions of a plot that overstated a trend. We will not deploy a version that
scores below 95 percent on the bank, and we will report the error types in the design
narrative.

The partner uses a model with about 8 billion parameters, small enough to run on one
GPU server and to answer in under four seconds for a class of 32. A larger model
would answer more fluently, but the analysis functions do the computing, and the
model's task is to choose a function and describe its result in language a seventh
grader can follow. We will compare two open-weight models of similar size on the
question bank in Year 1 and choose the one with fewer errors.

## Preliminary work

In spring 2025, PI Halvorsen and two Harlan teachers ran a three-week version of
Phases 2 and 3 with two grade 7 classes (52 students, 37 consented). Students used
the prototype partner for four class periods. Three findings shaped this proposal.
First, in post-unit interviews, 11 of 18 students described checking the partner's
claims against a plot, while 5 described accepting what it said because "it has all
the data." Second, groups that had collected their own creek readings the previous
fall (one of the two classes) made more references to measurement in their final
models (mean 2.4 per model against 0.9). The groups were not randomly assigned and
the classes differed in other ways, so we treat this as a reason to build Phase 1
into the full unit, not as evidence of an effect. Third, both teachers asked for
help knowing when to step into a student-partner exchange and when to leave it
alone, which led to the facilitation focus of the professional learning.

## Design cycles

The project runs three iterations of the unit, one per school year.

**Iteration 1 (Year 1, 4 teachers, about 200 students).** The research team and
teachers co-design the full unit in summer of Year 1. Teachers enact it in the
spring. We collect all data sources (below) and hold a design review in June in
which teachers and researchers revise the unit and the partner against the
conjecture map.

**Iteration 2 (Year 2, 10 teachers, about 450 students).** The revised unit is
taught by all ten teachers. Six are new to the unit and complete the full
professional learning sequence. We focus classroom observation on the six new
teachers, to see what the materials and professional learning convey without the
design team present.

**Iteration 3 (Year 3, 10 teachers, about 450 students).** The unit is taught a
second time by the Year 2 teachers, with changes limited to those the Year 2 design
review supports. This iteration provides the most stable estimate of pre-post change
and the case material for the teacher study.

## An example lesson: the storm pulse

Lesson 5.2 shows how the design features work together. The day before, each group
has fitted a line predicting dissolved oxygen from water temperature, using the
summer months of the station record. The teacher opens the lesson by switching on a
planted claim. When a group asks the partner how well its line works, the partner
answers that "warmer water always holds less oxygen, so your model should work all
year," shows the fitted line, and asks which days support the statement.

The group is then asked to test the line on a week in April 2022, which the teacher
has chosen because it contains a storm. During the storm, temperature falls and
dissolved oxygen falls with it, the reverse of the summer pattern. In the pilot,
groups that noticed this asked the partner for a plot of flow and turbidity for the
same week, and several proposed that sediment and runoff, not temperature, drove the
drop. Groups that did not notice it accepted the partner's statement and moved on.
The teacher's guide tells the teacher which groups to visit (those whose dashboard
shows no challenge to the planted claim after ten minutes) and gives three questions
to ask them, none of which names the storm.

The lesson closes with a class discussion of what the line can and cannot predict,
and each group writes one sentence on its model's limits. These sentences are part
of the final model scored for RQ1. The planted claim is explained to the class at
the end of the lesson, and students are told that the partner will not be set to
make false claims without the class being told afterward.

## Data sources

| Source | What it measures | When | RQ |
|---|---|---|---|
| Data Modeling Assessment (DMA) | modeling practices, attention to measurement | pre and post unit | 1 |
| Final group models and recommendations | use of mechanism, reference to data production | end of unit | 1 |
| AI partner logs | student questions, claims, responses to prompts and planted claims | continuous | 2 |
| Screen and audio recordings of focal groups | talk during partner use | 6 lessons per focal group | 2 |
| Student interviews | views of the partner and of evidence | after unit, 24 students per year | 2 |
| Classroom observation | teacher facilitation | 8 lessons per teacher | 3 |
| Teacher interviews and design-review notes | teacher knowledge and needs | 3 per teacher per year | 3 |

The Data Modeling Assessment is a 12-item instrument adapted from items developed by
Pruitt and Oyelaran (2019). Eight items are constructed response, scored with a
rubric on four levels; four are multiple choice. We will check the adapted form in
Year 1 with cognitive interviews (n = 12) and a reliability analysis, and revise
items before Year 2. We do not have reliability estimates for the adapted form.

Focal groups are four groups per teacher in Year 1 and two per teacher in Years 2 and
3, chosen with teachers to include a range of prior achievement and language
background. Recording uses classroom laptops and is limited to consented students.

## Analysis

**RQ1.** We will score the DMA and the group models with a rubric that codes
reference to measurement conditions, use of a mechanism, and treatment of
variability. Two coders will score 20 percent of the work independently, and we will
report Cohen's kappa for each code, resolving disagreements by discussion and
revising code definitions when kappa falls below 0.70. We will estimate pre-post
change with multilevel models (students within classes within teachers), with
English learner status and prior science grade as covariates. With about 300
consented students per year in Years 2 and 3 and an intraclass correlation of 0.15,
we will be able to detect a pre-post change of 0.25 standard deviations with power
above 0.80. Without a comparison group, these analyses describe change within the
unit; they do not estimate the unit's effect relative to other instruction.

**RQ2.** We will code partner logs for the type of student question (factual,
analytic, or justification-seeking), whether a student challenged a partner claim,
and whether the student's next claim cited data. For focal groups, we will align the
logs with recordings and analyze episodes in which students accepted or rejected a
partner claim, using interaction analysis to identify the moves (by students, the
partner and the teacher) that preceded each outcome. We will compare patterns
across iterations as the partner's design changes.

Students who miss the pre- or post-assessment will be retained in the multilevel
models through full-information maximum likelihood, and we will report the share of
missing data by school. Because the partner logs record every exchange, log-based
measures will be available for all consented students who used the partner,
including those who missed an assessment day.

**RQ3.** We will analyze observation notes and teacher interviews thematically,
starting from codes derived from the professional learning goals and adding codes
as they arise. For each Year 2 and 3 teacher, we will write a case profile that
traces changes in facilitation across the two years.

**Design review.** At the end of each iteration, we will compare evidence for each
conjecture with what the conjecture map predicted, and record which design features
were changed and why. These records form a design narrative that will accompany the
released unit.

## Professional learning

Teachers will complete a 30-hour professional learning sequence: a four-day summer
institute (24 hours) and three after-school sessions during the unit (6 hours).
The institute includes a day at Alder Creek with Nature Center staff, two days
working through the unit as learners, including using the AI partner on the creek
data, and a day on facilitation, using video from the pilot classes. The after-school
sessions use clips from teachers' own classes. Teachers are paid a stipend for summer
hours at the district rate.

The facilitation day centers on four teacher moves we saw in the pilot: asking a
group what the partner's last plot shows before the group reads its text; asking
which data a claim rests on; pointing a group to a period of the record without
saying what is in it; and deciding to let a group continue with a mistaken claim
until the test on held-out data. Teachers practice each move with pilot video and
then with each other, using the partner. During the unit, the after-school sessions
return to the moves, using clips teachers choose from their own classes. The moves
are a starting list; we expect teachers to add others, and the Year 2 and 3 case
profiles will record which moves they use and when.

Returning teachers in Year 3 take part in a shorter
institute and serve as mentors to colleagues new to the unit at their school.

## Risks and alternatives

**Consent rates fall below our estimate.** If fewer than half of students consent in
a class, the RQ1 analyses lose power and the focal groups may not represent the
class. We will send consent materials in English and Spanish, hold an evening
session at each school with the Nature Center, and, if rates in Year 1 are below 50
percent, shift resources from the pre-post analysis to the focal-group analysis,
which needs fewer students.

**The partner makes errors students cannot detect.** Testing against the question
bank lowers this risk but does not remove it. Teachers will be able to review the
log of any group, and the dashboard will flag answers in which the function result
and the text disagree on the direction of a trend. If an error reaches students
outside a planted-claim lesson, the teacher will discuss it with the class, and we
will treat the episode as data for RQ2.

**District technology changes.** BVUSD is moving its middle schools to a new
laptop model in 2027. The partner runs in a web browser and does not depend on the
device, and the district has agreed to keep the partner's address on its allowed
list.

**Weather prevents creek trips.** Each school schedules a fall and a spring window
for the two trips. If both are lost, students use readings collected by another
school's classes during the same week, and the Nature Center provides a recorded
walk of the three stations.

## Human subjects and data security

The LSU Institutional Review Board reviewed the pilot study (protocol 2025-0417) and
we will submit the full study before the start of Year 1. The AI partner runs on LSU
servers. Logs are stored under student study IDs, the key linking IDs to names is
held only by the project's data manager, and recordings are stored on encrypted
university storage. No student data is sent to a commercial AI provider. The Data
Management and Sharing Plan describes the release of de-identified assessment data
and coded log data.

# Evaluation

The project's external evaluator is Fieldmark Evaluation Group, an independent firm
that has evaluated four NSF-funded education projects. Dr. Helena Voss of Fieldmark
will lead the evaluation, which will have a formative and a summative component.

The formative evaluation asks whether the project is carried out as planned and
whether the design process uses evidence. Fieldmark will attend each design review,
observe two professional learning sessions per year, and interview teachers and
partners each spring. It will report to the team each July with recommendations.

The summative evaluation asks whether the project met its goals. For Goal 1, the
evaluator will review the final unit against a checklist built from the
solicitation's criteria for development projects. For Goal 2, it will audit the
research team's coding reliability and review whether the conclusions follow from
the evidence. For Goal 3, it will survey all participating teachers on their
readiness to teach the unit without the research team, and track how many teachers
continue to teach it after the project. An advisory board of three members (a data
science education researcher, a middle school science coordinator from another
district, and a specialist in AI in education) will meet once a year to review
progress.

The evaluation plan sets three benchmarks for success. The unit and partner are
taught in 10 classrooms in Year 2, with at least 80 percent of planned lessons
completed. The reliability of the DMA reaches 0.80 or above by the end of Year 1.
At least 8 of 10 teachers report, in Year 3, that they could teach the unit without
project support. If a benchmark is missed, the evaluator's July report will say why,
and the design team will decide at the following design review whether to change
the plan or the benchmark.

# Timeline

| Period | Activities |
|---|---|
| Year 1, summer | co-design with four teachers; IRB; extend AI partner |
| Year 1, fall | DMA cognitive interviews; partner testing; creek trips planned |
| Year 1, spring | Iteration 1 in four classrooms; data collection |
| Year 1, June | design review; advisory board meeting |
| Year 2, summer | revise unit and partner; professional learning for ten teachers |
| Year 2, spring | Iteration 2 in ten classrooms; data collection |
| Year 2, June | design review; formative evaluation report |
| Year 3, summer | final revisions; shorter institute; mentor roles |
| Year 3, spring | Iteration 3; data collection |
| Year 3, summer | analysis; release of unit and partner code; dissemination |

# Expected Outcomes and Dissemination of Findings

The project is designed to produce three kinds of knowledge. The first is evidence
on how middle school students' data modeling changes when they work with a local
data set at two scales, and on which parts of that change can be traced to the
design features in the conjecture map. The second is evidence on how a constrained,
questioning AI tool affects students' epistemic agency in science, a question on
which classroom research is scarce and on which districts are making decisions now.
The third is a description of the teacher knowledge needed to lead such work,
grounded in two years of classroom cases.

We expect some conjectures to hold and others to fail. A finding that students
challenge planted claims at higher rates as the unit progresses, but do not carry
that habit into their written models, would be informative for the design of AI
tools in science classrooms, even though it would not support our third conjecture.
For this reason, the design narrative will report conjectures that were not
supported alongside those that were.

We will report findings in the learning sciences and science education literatures,
with at least three journal articles planned: one on RQ1, one on RQ2, and one on the
teacher study. We will present at the annual meetings of the International Society
of the Learning Sciences and the National Association for Research in Science
Teaching. Graduate students will lead at least one paper each. The coded log data
and the coding manual will be deposited in a public data repository at the end of
the project, as the Data Management and Sharing Plan describes, so that other
researchers can test their own analyses of student-AI interaction against ours.

# Project Team and Resources

**Dr. Renata Halvorsen (PI)**, Associate Professor of Science Education at LSU,
studies students' reasoning with data in middle school science. She led the 2025
pilot and directs the College of Education's Learning Sciences Lab. She will lead
the project, the design cycles and the analysis for RQ1 and RQ3.

**Dr. Tobias Mwangi (co-PI)**, Assistant Professor of Computer Science at LSU, works
on language-model tools for education and built the prototype partner. He will lead
the development of the AI partner and the log analysis for RQ2.

**Dr. Celia Arbogast (co-PI)**, Professor of Environmental Science at LSU, has
monitored water quality in the Alder Creek watershed for 12 years. She will lead the
scientific content of the unit, prepare the monitoring data sets, and train teachers
and Nature Center staff to use the probes.

**Marcus Delgado**, Director of Science Curriculum at BVUSD, will coordinate the
district's participation, teacher recruitment and scheduling. **Joan Ferrante**,
Education Director of the Kestrel Point Nature Center, will lead the creek trips and
the Phase 4 recommendations.

Two graduate research assistants (one in education, one in computer science) and a
part-time project coordinator complete the team. The Learning Sciences Lab provides
space, recording equipment and qualitative analysis software. LSU Research Computing
provides the server that runs the AI partner, at no cost to the project for the
first two years.

**Management and communication.** The three PIs meet weekly during the school year
and every two weeks in summer. A design team (the PIs, the graduate assistants, Mr.
Delgado, Ms. Ferrante and two teacher representatives) meets monthly and holds the
June design reviews. Teachers are paid for design-team time. Decisions about changes
to the unit or the partner between iterations are made at the design review and
recorded in the design narrative; changes during an iteration are limited to fixing
errors. BVUSD's research office reviews all data requests involving the district and
receives a summary of findings each summer.

# Broader Impacts

The broader impacts of Creek Signals concern three groups: students in the partner
district, teachers in and beyond it, and the wider community of educators deciding
how AI tools should be used in science classrooms.

**Students in high-need schools.** About 1,100 students, most in schools that
receive Title I funding or serve large numbers of English learners, will take part
in a science unit built around a local creek and a data set they help produce. Our
goal is that these students leave the unit able to question a computational source
and to support a claim with data. The DMA and the analysis of final models (RQ1)
provide the measure of this outcome, broken down by school and by English learner
status. The unit's materials will be available in English and Spanish, and the AI
partner will accept questions and answer in both languages.

**Teachers.** Fourteen teachers will complete the professional learning sequence,
and the six Year 3 mentors will gain experience supporting colleagues. Beyond the
project, we will release the professional learning materials, including the video
cases from consented classrooms, so that other districts can run the institute. Our
target is that at least two other districts in the region adopt the unit within a
year of the project's end. We will track adoption through downloads and a short
follow-up survey of districts that request the materials.

**The Kestrel Point Nature Center and community science.** Students' recommendations
in Phase 4 will feed into the Nature Center's volunteer monitoring program, which
currently samples Alder Creek on a fixed monthly schedule. The Nature Center has
agreed to revise its sampling plan in Year 3 in light of the students' work, and to
publish the revised plan with credit to the participating classes.

**Summer creek internships.** In Years 2 and 3, the Nature Center will host eight
paid summer interns each year, recruited from students who completed the unit at
the two Title I schools. Interns will work alongside volunteer monitors for four
weeks, run the AI partner on the summer's new readings, and present their findings
at the Center's August open house. The goal is to give students who are rarely
offered paid science work an early experience of it. We will interview interns at the
end of each summer and record how many go on to enroll in elective science courses
in grade 8.

**Guidance on AI in science classrooms.** The project will produce a short practice
guide for teachers and district leaders on designing classroom AI tools that work
from students' own data and that ask students to justify claims. The guide will draw
on the design narrative and on what we learn about when such tools support or
undercut student reasoning. We will present it at the state science teachers'
association conference in Years 2 and 3, and BVUSD will share it with the five
districts in its regional consortium.

**Open materials.** The unit, assessment, teacher materials and practice guide will
be released under a Creative Commons Attribution license on the project website and
on a national repository for STEM education materials. The AI partner's source code,
system prompts and configuration will be released under the MIT license, with
documentation that allows a district or university to run it on its own servers.

**Families and the wider community.** Each school will hold a Creek Signals evening
in the spring of Years 2 and 3, at which students show their models and
recommendations to families and the AI partner is open for families to try on the
creek data. The Nature Center will host the Year 3 evening for all three schools.
We will provide interpretation in Spanish and childcare at each event. Attendance
will be recorded, and families will be asked two short questions about what they
learned about the creek.

| Activity | Outcome | Measure | When |
|---|---|---|---|
| Unit in high-need schools | students question computational sources | DMA and final models, by subgroup | each spring |
| Professional learning | teachers able to lead the unit | teacher survey; continued teaching | Years 2 and 3 |
| Summer internships | early paid science work | intern interviews; grade 8 enrollment | each August |
| Nature Center sampling plan | revised volunteer program | published plan | Year 3 |
| Open materials and practice guide | adoption beyond BVUSD | downloads; district survey | Year 3 and after |

**Plan and resources.** The PI is responsible for the broader impacts activities, and
the project coordinator manages the materials release and the dissemination
calendar. The budget includes translation of the unit (Year 2), the Nature Center's
staff time for creek trips and the Phase 4 presentations, and travel to two
practitioner conferences. The external evaluator will report on each broader
impacts activity in the annual formative report.

# Results from Prior NSF Support

**PI Halvorsen** was co-PI on NSF award DRL-2000000 (fictional number), "Seeing
Variability: Data Practices in Middle School Ecology" ($449,812; 2020 to 2023).

**Intellectual Merit.** The project studied how grade 6 and 7 students reasoned about
variability in ecological data collected outdoors and in class. It developed a
coding framework for students' attention to measurement and sampling, which we adapt
for RQ1 here, and found that students who compared repeated measurements of the same
site were more likely to attribute differences to measurement than to the
phenomenon. Publications: Halvorsen & Pruitt (2022); Pruitt, Halvorsen & Lin (2023).

**Broader Impacts.** The project's field-based activities were used by 22 teachers in
two districts and adapted by a regional science center for its summer programs. The
coding framework and teacher materials were released on the project website.
Two doctoral students supported by the award completed dissertations on the
project's data; one now teaches science methods at a regional university.

**Relation to the present proposal.** Seeing Variability worked with small data sets
that students collected themselves. Creek Signals asks what happens to the same
practices when students must connect their own readings to a large public record and
work with a computational partner. The coding framework from the earlier award gives
us a validated starting point for RQ1, and several teachers from that project have
offered to review the Creek Signals unit.

**Co-PI Mwangi** and **co-PI Arbogast** have not received NSF support in the past
five years.

# References Cited

Delacroix, M. (2021). Where did the numbers come from? Students' reasoning about
large public data sets. *Journal of Data Learning, 4*(2), 55-78.

Halvorsen, R., & Pruitt, K. (2022). Measurement talk in middle school ecology.
*Science Learning Quarterly, 18*(3), 201-219.

Huang, L., Brightwater, S., & Sato, Y. (2022). Constrained tutoring for data
analysis in grade 8 science. *Learning Technologies Review, 9*(1), 12-31.

Lehrer, R., & Schauble, L. (2015). The development of scientific thinking. In
*Handbook of Child Psychology and Developmental Science* (7th ed., Vol. 2).

Miller, E., Manz, E., Russ, R., Stroupe, D., & Berland, L. (2018). Addressing the
epistemic elephant in the room: Epistemic agency and the Next Generation Science
Standards. *Journal of Research in Science Teaching, 55*(7), 1053-1075.

Okonkwo, A., & Feld, J. (2024). Chat assistants and the visibility of student
reasoning. *Classroom AI Studies, 2*(1), 1-24.

Pruitt, K., & Oyelaran, T. (2019). Assessing data modeling in the middle grades.
*Journal of Data Learning, 2*(1), 3-29.

Pruitt, K., Halvorsen, R., & Lin, S. (2023). Repeated measures and students'
explanations of variability. *Science Learning Quarterly, 19*(4), 330-352.

Ramsey, D., & Tolliver, P. (2020). Schools in volunteer stream monitoring: A survey
of 48 programs. *Community Science Practice, 7*(2), 88-104.

Sandoval, W. (2014). Conjecture mapping: An approach to systematic educational
design research. *Journal of the Learning Sciences, 23*(1), 18-36.
