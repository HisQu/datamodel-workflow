# ADR-0021: The process library is a governed data model: one vocabulary, a derived process graph, reviewed shapes, library pins with role bindings, and a lifecycle

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-20
- Deciders: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-MODEL-2, FR-MODEL-4, FR-VERSION-1, FR-VERSION-5,
  FR-ACCESS-3, NFR-4, NFR-13, NFR-16. Builds on
  [ADR-0008](0008-steps-and-workflows-as-pinned-definitions.md),
  [ADR-0013](0013-provenance-graphs-from-recorded-facts.md) and
  [ADR-0016](0016-skills-as-versioned-agent-skills.md).
  Detail: [process-governance.md](../components/process-governance.md).
  Source: [Johannes, 2026-10-20](../sources/johannes-intent-2026-10-20.md#the-process-library-as-its-own-data-model-same-day-verbatim).

## Context

Johannes: "the same kind of primitives and thoughts apply also to the datamodel workflow
and all the data in it itself, its kinda like its own data model … Can you make sure we
govern and have the process in a way structured that we can reliably scale it".

DMW's process items (Workflows, steps, prompts, tools, skills, artifacts, label lists,
cookbooks) are versioned and reviewed, but nothing describes them as a model. Today:

- rules about them live only in code (definition checks) and in a curator's head (the
  campaign's audit checklist);
- "which Workflows does this tool change affect" has no general answer beyond
  `item_usages`;
- item IDs are unique per server, so a second project copies the generic items with new
  IDs (`seed/rg/derivation.toml`);
- an item cannot be retired; it can only be left unpinned.

The RG campaign is about to author many items in the app. Shapes of item files, stored
pins and exported IRIs are hard to change later.

## Options

1. **Keep governance in code and review habits.** Add definition checks as needed.
   Cheap now; rules are invisible to teams, cannot be extended per project, and each
   question needs new code.
2. **A JSON Schema or Pydantic-only meta-model with custom lint rules.** Familiar; but a
   second rule language next to the SHACL and SPARQL that DMW already runs for ontologies,
   and nothing a FAIR consumer can read.
3. **The process library as an RDF data model** (chosen): a small vocabulary aligned with
   PROV-O, P-Plan, wfdesc/wfprov and schema.org/Bioschemas; a process graph derived per
   content version; reviewed SHACL shapes and SPARQL competency questions run by the
   existing check engine; library modules pinned by version, with data bound by role; and
   an explicit lifecycle.

## Decision

Option 3.

- **Vocabulary.** `dmw-process@1` (prefix `dmwp:`) reuses PROV-O, P-Plan, wfdesc,
  schema.org and Dublin Core, and adds only the DMW kinds, `pins` (with typed
  subproperties), `binds`, `exports`, `proposes`, roles and lifecycle. Its single source
  of truth is one Turtle file in the repository, released with the code that parses the
  item formats. It is not a versioned item.
- **Process graph.** A pure, blank-node-free function of a content version's items, its
  pinned library versions, the vocabulary version and the IRI base. It is derived and
  cached, never stored as truth.
- **Checks.** Shapes and competency-question items gain `graph: model | process`. A change
  set touching process items gets a second check request on the process graph, reported
  in the same check run; the library's own load leaves it out at earlier recorded versions
  ([ADR-0037, amendment 4](0037-the-dmw-library-is-part-of-dmw.md)). Violations are open findings that need an acknowledgement (as
  Q-40). Revised 2026-10-29 by Johannes's Q-40 revision: a violation the change brings
  blocks the merge ([reviews.md R-3](../components/reviews.md#r-3--inconsistency-and-new-shapes-violations-block-a-merge-other-open-findings-need-an-acknowledgement-q-40)). Runnability stays in code-level definition checks, which refuse a commit. The
  base shapes and questions are reviewed items in the DMW library; projects add their
  own.
- **Modules.** Libraries are projects whose items others pin by exact version; projects
  depend on libraries, never the reverse. Library items read data by **role**. A
  project's `bindings` item maps roles to its own items and pins each library version.
  A library bump is a reviewed change set in the project. Copies stay only for forks.
- **Lifecycle.** `draft → active → deprecated → retired`, stored in the item like
  `owl:deprecated`, changed through review. Deprecated items run with a warning and get no
  new pins. Retired items never run. Nothing is deleted. Migration change sets are
  proposed on request.

## Consequences

- Process rules become data a team can read, review and extend, and the same engine
  checks the ontology and the process.
- Impact questions ("which Workflows does tool X affect?") are SPARQL, not new code.
- A second project runs the library's Workflows without copies. That changes the M-3
  reference guard, P-5's reviewed-only rule, four eyes on library bumps, and SK-1's copy
  rule (proposed edits listed in the component spec).
- Process items and RO-Crate exports become FAIR-readable through standard vocabularies.
- New work: the vocabulary file, the exporter, the second check request, the bindings
  kind, the lifecycle field, library access in module A (Q-98). The namespace waits for
  Q-77, and per-module curation rules wait for Q-29.
- Risk: the vocabulary must evolve with the item formats. A coverage test ties the two
  together, and a format change without a vocabulary change fails it.
