# ADR-0032: Steps and Workflows declare typed inputs and outputs in the process vocabulary

- Status: Proposed (drafted 2026-10-27, night, for Johannes's acceptance in the morning).
  Built provisionally tonight as far as the MVP rows need ([plan](../plans/frontend-f19-f40.md)).
- Date: 2026-10-27
- Decider: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-WF-5, FR-WF-6, FR-THREAD-5 ([requirements](../requirements.md)).
- Decisions: [F28](../decisions-frontend.md#f28--starting-a-workflow-inputs-decide-what-can-start-and-the-form-follows-them)
  (the core), and F21 (pinned tool arguments), F31 (generated inputs), F32 (a model as an input),
  F33 (swap a step for one with the same input and output), F36, F37 (matching Workflows),
  F40 (port types).
- Amends: [workflows.md](../components/workflows.md) W-4, W-6 and W-7; [processes.md](../components/processes.md)
  P-2; [process-governance.md](../components/process-governance.md) PG-1 and PG-3, under
  [ADR-0021](0021-the-process-library-is-a-governed-data-model.md).

## Context

Johannes, 27 Oct: "we are failing to actually capture the use of the vocabulary we have and the
states and definitions of what inputs and outputs are … Each step of a workflow would in my
opinion have input and outputs clarified, what is required, what might be default if not set, and
what is the datatypes for an output"
([his words](../sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)).

What exists:

- An input slot is `{accepts: [PartKind], required}`, with four part kinds: `text`, `choice`,
  `annotations` and `change_set` (W-4, W-6).
- A tool step has typed scalar `parameters` with defaults (P-2).
- What a Thread works on (document, segment, corpus, content version) is a *binding*, not an
  input. A step reads it through a selector (W-5).
- A Workflow has no top-level input contract. The step-run API takes no input values
  (`.local/ux-review/thread-run-view/report.md` R-2a). Guessing a form from unconnected graph
  ports is unreliable (same report).
- The vocabulary already has the shapes for this: `p-plan:Variable`, `wfdesc:Input`/`Output`
  and `schema:FormalParameter` (PG-1). They are not used for kinds, requiredness or defaults.

So the start dialog lists every Workflow. Import guesses eligibility in its own code (SB-14).
The graph shows port types only in tooltips (F40).

## Options

1. **A · Explicit declarations on every step and Workflow version, with one closed set of data
   kinds (recommended).** Exact, checkable by shapes, and queryable in the process graph. Old
   versions get declarations derived on read, so no stored file changes.
2. **B · Infer inputs from the graph's unconnected ports.** No format change, but it cannot tell
   a document input from a selector read, and it has no defaults. R-2a rejects it.
3. **C · JSON Schema per step as the stored contract.** It is standard and renders forms, but it
   loses DMW's kinds (a segment *of a type*, an item *of a kind*), which matching and the
   vocabulary need. JSON Schema stays an export for form rendering (option A, D7).

## Decision

Option A.

- **D1 · One closed set of data kinds, `DataKind`, versioned in code like selectors.**
  - Results: `text`, `choice`, `annotations`, `change_set`.
  - Subjects: `document`, `segment` (with a segment type), `document_set`, `corpus`.
  - Items: `item` (with an item kind such as prompt, step, label list or ontology module).
  - Routes: `model` (an agent or API route).
  - Scalars for tool parameters: `string`, `integer`, `number`, `boolean`, `enum`.

  A project refines an item kind with its own classes through P-18's `types`. DMW adds no
  corpus-specific kinds.
- **D2 · Every step version declares `inputs` and `outputs`.** An input is
  `{name, kind, required, default?, label, description}`; an output is `{name, kind}`. Selectors
  stay how a step reads bound data. A declared subject input says which binding a selector
  reads, so "takes a document" can be seen. Old versions without the fields get declarations
  derived from their placeholders, output contract and parameters when they are read. Their
  bytes and versions don't change, as with P-18.
- **D3 · Every Workflow version declares its exposed inputs and their destinations**
  (`step key.input`), plus its outputs (its exports). Its start form is these inputs. A Workflow
  can start from a context when the context's kinds fill all of its required inputs. A
  Workflow's first step therefore decides what it starts from, as he said.
- **D4 · Defaults name their source,** from the most general to the most specific: the step's
  default, the Workflow's, the project's saved preset (later, R-5), then this run's value. Every
  value in a form shows where it came from. Having all inputs defaulted never changes the step's
  start policy (W-7, T-7).
- **D5 · Tools handed to an agent can carry pinned arguments:**
  `tools: [{tool: VersionRef, pinned: {parameter: value}}]`. The agent fills in the rest (F21).
  A tool step keeps P-2's parameters, now described by the same descriptor shape.
- **D6 · In the vocabulary,** inputs and outputs are `p-plan:Variable` with `wfdesc:Input` or
  `wfdesc:Output`, plus `dmwp:dataKind`, `dmwp:required` and `dmwp:defaultValue`. PG-3's shapes
  check declarations against wiring: a wired output's kind must fit the input it fills.
- **D7 · One owner answers "what fits".** Module B's process service offers
  `compatible_processes(available kinds, wanted output kind)` and `prepare(intent)`. `prepare`
  returns the eligible Workflows, the required inputs with their value sources, readiness, and
  the reasons Run is disabled. The step-run request takes input values, and T-4 freezes them in
  the turn. The web app renders forms from `prepare`'s result (a JSON Schema export), never from
  its own rules.

## Consequences

- One answer to "which Workflow fits" serves start (F28, F31), import (SB-14), authoring (F37),
  step swapping (F33), the Workflows page's step list (F36) and the graph's port labels (F40).
- Run can be disabled with a precise reason ("Needs a document"), so the "Due" label goes (F33).
- Semantic version bumps for Workflows and steps can be judged against declared inputs and
  outputs ([ADR-0033](0033-readable-versions-and-lineage.md)).
- Cost: a format extension, vocabulary terms, shape rules, a derivation for old versions, and a
  migration of the library's seed items to explicit declarations (with U6's seed lane).
- **Built provisionally, awaiting acceptance:** D1 to D3 and D7 tonight, enough for start
  eligibility and generated forms. D5 and the shapes in D6 follow after acceptance.
- **Built provisionally, awaiting acceptance (Johannes, 27 Oct, point 8):** D4's order
  extended by wiring. A default fills a wired input whose step gave nothing. An input a step
  that has not run will fill reads "Filled by ‹step› when it runs", and the step waits for
  it. What that step lacks is asked at the waiting step, through the chain. Tool parameters
  take run values ([workflows.md](../components/workflows.md#w-7--a-workflow-is-a-sequence-now-with-room-for-graphs)).
- **Accepted (Johannes, 27 Oct, after lunch; not awaiting acceptance):** W-7's rule that
  every required slot is bound is amended, option B. A required slot nothing binds is valid
  when the Workflow declares it as given by a person; undeclared holes are refused. DMW asks
  for it where it is needed: at its step, which does not start by itself until then, or
  recursively at a step waiting for it ([workflows.md](../components/workflows.md#w-7--a-workflow-is-a-sequence-now-with-room-for-graphs)).
  The rest of this ADR keeps its own status.
