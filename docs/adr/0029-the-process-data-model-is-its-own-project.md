# ADR-0029: The process data model is its own project, which domain projects pin and extend

- Status: Accepted, Johannes, 2026-10-26 (D25). Nothing is built yet; hard decisions go to him
  ([his words](../sources/johannes-intent-2026-10-26.md#answers-to-d23d37-evening)).
- Date: 2026-10-26
- Decider: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-WF-7, FR-MODEL-2, FR-MODEL-4, FR-VERSION-1,
  NFR-4, NFR-13, NFR-16 ([requirements](../requirements.md)).
- Sources: Johannes, 20 Oct: “the same kind of primitives and thoughts apply also to the
  datamodel workflow and all the data in it itself, its kinda like its own data model”
  ([Intent20]); D8, 26 Oct: “the datamodel of the process itself though would be nice to
  have as its own project as well, while the on top extension can be done per
  domain/subproject the overall model might get bettered and improved over time”
  ([Intent26]).
- Would amend: [ADR-0021] (accepted), only where option V-b is chosen. Works with D5
  (one library, no copies) and [ADR-0026].

## Context: what the process data model is today

| Part | What it is | Where it lives | Changed by |
|---|---|---|---|
| Item formats | `dmw-step/2`, `dmw-workflow/2`, `dmw-tool/1` and the other process formats | code (`dmw.content.process`); described in the library artifact `process-item-formats.md` | a code release |
| Vocabulary `dmw-process@1` | the classes and relations of process items, aligned with PROV-O, P-Plan, wfdesc, schema.org | one Turtle file in the server, `content/process/graph/dmw-process.ttl`; deliberately **not** a versioned item ([PG-1][PG1]) | a code release |
| Process graph | every process item of a content version, in that vocabulary | derived per content version, never stored ([PG-2][PG2]) | nothing; it follows the items |
| Process rules | shapes PS-1 to PS-13, questions PCQ-1 to PCQ-9 | items in the **DMW library** project (`server/seed/library/`) | review in the library |
| Conventions | “Process modelling conventions” ([PG-7][PG7]) | artifact in the DMW library, bundled by `dmw-authoring` | review in the library |
| Generic processes | Workflows, steps, prompts, tools, skills | the same DMW library project | review in the library |

So the model's rules already are reviewed data, and projects already pin them: a project
that pins the library is checked against its process shapes without a copy (PG-3, PG-5).
But two things do not fit Johannes's D8:

- The rules sit in the same project as the generic Workflows. Pinning a newer library to
  get a better rule also pins new Workflows, and the other way round. Curators of
  Workflows and curators of the model are the same group.
- The vocabulary, the model's core, cannot be improved through DMW at all. A domain
  cannot extend it either: a project can add shapes and questions about process items,
  but no terms (for example “a vita-splitting step is a kind of tool step”).

The MVP 1 and MVP 2 seeds still copy the library (D5 removes the copies). This proposal
assumes D5 is done first.

## Options

**Project structure.**

1. **P-a · One library, as now**, with the model part documented as a section. No work.
   The coupling above stays.
2. **P-b · Two libraries (recommended).** A **DMW process model** project holds what
   describes and checks processes: the vocabulary (see V below), the process shapes and
   questions, the conventions and the formats artifact. The **DMW process library** holds
   the generic Workflows, steps, prompts, tools and skills, and pins the process model.
   Domain projects pin the process library, and through it the model; a domain project
   may also pin the model directly at a newer version.
3. **P-c · The model inside each domain project.** Copies; rejected by ADR-0021 and D5.

**The vocabulary.**

1. **V-a · Stays in code; the project holds only rules and conventions.** PG-1 unchanged.
   Improving the vocabulary stays a code pull request.
2. **V-b · Becomes a versioned item in the process-model project**; each server release
   pins the version its parser supports. Improvable by review, but every term the exporter
   writes still needs code, so a reviewed change could name terms nothing writes. Amends
   ADR-0021.
3. **V-c · A core in code plus reviewed extension modules (recommended).** The core stays
   in code, because the exporter writes it and the formats are code (PG-1's reasons
   hold). The process-model project pins the core as an upstream module at the server's
   release commit and SHA-256, with the mechanism that already pins Daniel's ontologies
   (“Import pinned ontology modules”, role `upstream_modules`): one truth, no copy. Next
   to it, the project holds an **extension module**, an ontology module with
   `graph: process`, reviewed there: subclasses, properties and alignments that only add
   to the core. A domain project adds its own extension module the same way. A process
   shape forbids an extension from redefining a core term.

## Proposal

P-b with V-c, built after D5 and after [ADR-0026] slice 2.

```mermaid
flowchart LR
  subgraph Code[DMW server release]
    CV[core vocabulary<br/>dmw-process@1]
  end
  subgraph PM[DMW process model]
    UP[core, pinned upstream<br/>by commit and SHA-256]
    EX[extension module<br/>graph: process]
    RS[process shapes,<br/>questions, conventions]
  end
  subgraph PL[DMW process library]
    GW[generic Workflows,<br/>steps, tools, skills]
  end
  subgraph DP[Domain project, e.g. RG]
    B[bindings: pins and roles]
    DX[own extension module<br/>and process shapes]
  end
  CV -.->|pinned, not copied| UP
  PL -->|pins| PM
  B -->|pins| PL
  B -->|may pin newer| PM
```

- **What a domain extends.** Its own process shapes and questions (possible today), and an
  extension module of terms for its steps and artifacts. The process check request uses
  as model the core plus every extension module in the pinned closure, and as rules every
  `graph: process` shapes and question item in that closure (PG-3 already gathers shapes
  from pinned libraries).
- **How the overall model improves.** A domain proposes a better rule or term to the
  process-model project, as a pull request to a dependency: reviewed there, then taken
  into the domain by a library bump. This is the library change path D5 recommends; it
  needs no second mechanism. A good domain extension can move up into the shared
  extension module.
- **How the core improves.** A code pull request that changes the formats, the exporter
  and the core Turtle together (unchanged), followed by a bump of the core pin in the
  process-model project, reviewed there.
- **Curators.** The process-model project has its own curators; [ADR-0028]'s policy treats
  its shapes, questions and extension terms as `data_model`, so in a team they never
  self-merge by default.
- **The process assistant.** D8's accepted part gives a plain `@agent` the assistant's
  read-and-propose tools; the assistant reads the conventions and the extension terms from
  the pinned closure, so it learns the domain's process terms without new code.

## Amendment 1 (28 Oct): the vocabulary lives in the DMW project; a project may replace it compatibly

- Status: **built provisionally, awaiting acceptance** (the orchestrator, under Johannes's
  overnight delegation of 28 Oct,
  [his words](../sources/johannes-intent-2026-10-26.md#overnight-decisions-and-memories-back-to-their-existing-design-28-oct-night)).
  Records F73 and M-3/M-4 ([decisions-frontend.md](../decisions-frontend.md)). Nothing of it is
  built yet.
- **Home.** The process vocabulary is the data model of the DMW project (ADR-0037 D5). With each
  release, the installation's load (ADR-0037 D1) writes the release's `dmw-process.ttl` there as
  an ontology module, versioned like a release. The server reads the same file. This replaces
  V-c's separate process-model project that pins the core as an upstream module. Still true: one
  truth, no copy; the item formats stay code (PG-1's reasons).
- **Inherit, extend or replace.** Every project inherits the vocabulary with the DMW basis
  (ADR-0037 D2, F63). It may extend it in its own extension module, as V-c says; an extension only
  adds. A project setting may instead pin a replacement vocabulary of its own ("I would allow a
  project setting to replace it with its own version if they want to separate stuff out",
  [his words](../sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)).
  A replacement:
  - may change labels, definitions and axioms of core terms;
  - keeps every term the running software writes;
  - adds no `dmwp:` term: new terms go in the project's extension module, under the project's own
    namespace (M-1, M-2);
  - is consistent under reasoning, passes the process shapes, and carries competency questions
    that verify it ([M-3](../sources/johannes-intent-2026-10-27-frontend.md#the-m-points-decided-m-1-to-m-5)).
- **Checks read the pin** (M-4). Process checks read the vocabulary the project pins, its basis or
  its replacement. A check confirms that it declares every term the current software writes; if
  not, the finding says "update your DMW basis".
- **Not authorised:** removing a software-written term, adding terms in the `dmwp:` namespace, or
  using a replacement that fails the gates above.
- **Open:** switching a project to a replacement is proposed as a reviewed bindings change
  (ADR-0028 class `governance`); a replacement is any ontology module item the project pins.

## Open within the proposal

- **Using extension terms on items.** A step cannot yet say “I am a vita-splitting step”.
  Either a new optional field on process items (a format change, `dmw-step/3`), or
  classification by SPARQL in a question. Decide when the first domain needs it.
- **Moving items between projects.** Item IDs are unique per server, and creating an item
  with an existing ID is refused. On a fresh instance the seeds load the new split
  directly. On an existing instance the library publishes a version without the rules;
  the process-model project creates them with new IDs and `derived_from` the old ones;
  projects take both through one bump. Old pins keep resolving.
- **Namespace.** Q-77 settled the shared vocabulary root on 20 October; project
  instance-data namespace policy is the separate Q-100.

## Consequences and size

- Better rules reach every project without new Workflows, and the other way round.
- Domains extend the model without forking it; the core stays tied to the code that
  parses the formats.
- One more project to curate and pin. Its curators are a small group.
- Estimated effort when built: 3–5 days (seed split and new IDs, pins and bump, upstream
  pin of the core, `graph: process` on ontology modules in the check request, one shape
  for extension direction, specs). No data migration.

## Decisions for Johannes

1. **ADR-0029-Q1 · Structure.** **Recommend P-b**: a process-model project separate from
   the process library.
2. **ADR-0029-Q2 · The vocabulary.** **Recommend V-c**: the core stays in code and is
   pinned, not copied; extension modules are reviewed data per project.
3. **ADR-0029-Q3 · Order.** **Recommend after D5 and ADR-0026 slice 2**, since both
   change the same library and its review path.

[Intent20]: ../sources/johannes-intent-2026-10-20.md#the-process-library-as-its-own-data-model-same-day-verbatim
[Intent26]: ../sources/johannes-intent-2026-10-26.md#answers-to-the-decisions-d1d16-docsdecisions-pending-2026-10-26md
[ADR-0021]: 0021-the-process-library-is-a-governed-data-model.md
[ADR-0026]: 0026-reviews-and-server-actions-as-process-steps.md
[ADR-0028]: 0028-who-may-merge-their-own-change.md
[PG1]: ../components/process-governance.md#pg-1--an-explicit-meta-model-the-dmw-process-vocabulary
[PG2]: ../components/process-governance.md#pg-2--the-process-graph-is-derived-per-content-version
[PG7]: ../components/process-governance.md#pg-7--process-modelling-conventions-are-an-artifact
