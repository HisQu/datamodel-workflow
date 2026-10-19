# MVP 2 · Scope and acceptance

Status: proposed, 2026-10-20 · Source: Johannes's request
([johannes-intent-2026-10-20.md, "MVP 2"](../sources/johannes-intent-2026-10-20.md#mvp-2-a-second-demo-with-annual-reports-same-day))

## In one paragraph

MVP 2 is a second, self-contained demo on a new source: annual reports (Geschäftsberichte)
of large German listed companies, for a researcher who studies how LLMs can analyse
disclosures of intangible assets across companies, years and report parts. It shows four
things: setting DMW up from scratch with this source; creating process steps; creating
versioned artifacts; and linking Workflows. It proves that MVP 1's machinery carries a
new domain without domain code: what is new is a converter outside the server, and data.

## Audience and story

The researcher's difficulty is volume (several years, several companies, about 500 pages
each) and linkage (the same intangible appears in the management report, the notes and the
sustainability statement, as figures and as text). Johannes's view: the data model is the
hard part; once it exists, filling it with LLMs is quick. So the demo spends most of its
time on starting the model and shaping the process, and ends by filling the model for
one chapter.

## What is reused from MVP 1, unchanged

- Corpus import, versioning, change sets, review with checks (SHACL, competency
  questions, consistency) and conflict check; curators.
- Threads, the runner, agent, human and tool steps, the Node tool runtime, built-in
  `run_checks`, skills over MCP, process items over MCP, `validate_definition`,
  `propose_change_set`.
- Modelling mode and extraction mode as two Workflows; annotation sets; knowledge data
  with provenance.
- Items: the guideline tool and Workflow, the assistant step, "Improve this process",
  "Draft competency questions", the skills `ontology-lookup` and `dmw-authoring`.
- The Workflow view (React Flow), the review page, the Sources view.

## What is new

| Area | New | Document |
|---|---|---|
| Source | Converter `tools/annual-reports/` (PDF → chapters, Markdown-like text, pre-split segments, page map) and six public reports, local only | [ingestion.md](ingestion.md) |
| Model | Seed module `intangibles-core`, shapes, eight competency questions, a label list of 13 labels, built on standards by identifier | [datamodel.md](datamodel.md) |
| Processes | One tool, two skills, three artifacts, seven Workflows for the domain | [demo-workflows.md](demo-workflows.md) |
| Authoring | Step form, artifact form and page, graph edit mode, library, "Ask the agent" entry points, readable review diffs | [authoring-ui.md](authoring-ui.md), [mockups](mockups/) |
| Server (generic) | Pre-split segments in the import (Q-31), validation and step catalogue over HTTP, seed directory option, artifact usage read | [build-plan.md](build-plan.md) |

## Acceptance

MVP 2 is accepted when, in the browser on a local stack:

| ID | Criterion |
|---|---|
| A2-1 | Six real annual reports (three companies, two years) are converted outside the server and imported as one corpus. Each chapter opens with its segments; a segment shows its printed and PDF page and opens the public PDF there. |
| A2-2 | A new project starts from reused MVP 1 processes and gets its own model, shapes, competency questions and label list through reviewed change sets; the checks run on them. |
| A2-3 | One artifact is made by hand (glossary) and one by a Workflow (checklist). Both have versions with diffs; the page shows who or what made each version and what reads it. |
| A2-4 | Steps of all three kinds (agent, human, tool) are created and reviewed: at least one through a form and one through the agent in a Thread. If the forms are not ready, all through the agent, with the forms shown as mockups. |
| A2-5 | Workflows are linked: a sub-workflow's export feeds a step of another Workflow, and an artifact made by one Workflow is read by another; the graph shows both and opens the producing Workflow. |
| A2-6 | "Analyse a chapter" runs on one real chapter end to end: tool step, agent annotation, human review, model change with an ABox example and evidence, checks, and links across report parts and years. |
| A2-7 | Nothing in the server, connector or web app is specific to annual reports (FR-CORPUS-1). Everything domain-specific is data or the external converter. |

The step-by-step script is in [build-plan.md](build-plan.md#demo-script-about-35-minutes).

## Out of scope for MVP 2

- Structured figures (values, units, dates as triples) in extraction mode: figures are
  annotated rows with a note; structured values appear in modelling-mode examples
  ([Q-91](../open-questions.md#q-91--figures-as-structured-data-in-extraction-mode)).
- Corpus-wide runs and the orchestrator (FR-DATA-2); source scopes over many documents
  (W2-1); embeddings.
- ESEF / inline XBRL figures as a cross-check; OCR; a PDF viewer with highlights
  ([Q-92](../open-questions.md#q-92--page-and-position-attributes-on-segments)).
- Importing the IFRS or ESRS taxonomies as ontology modules
  ([Q-90](../open-questions.md#q-90--ifrs-taxonomy-for-research-use)).
- Editing tool code in the browser, and editing an existing skill (a **new** skill has a form
  since 2026-10-19, at Johannes's request); trial runs of unreviewed tools (Q-82);
  non-sequence Workflows.
- "Use in my project" copying between projects (W-12): MVP 2 loads reused items by seed.
- Publishing the reports or their text anywhere outside the local demo project.

## Decisions for Johannes

[Q-89](../open-questions.md#q-89--annual-reports-in-the-mvp-2-demo) (which reports),
Q-90 (IFRS taxonomy), Q-91 (structured figures), Q-92 (page attributes). Until answered,
the build follows the proposals.
