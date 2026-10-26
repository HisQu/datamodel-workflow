# ADR-0013: Each extraction result is an assertion graph and a provenance graph, built deterministically from recorded facts

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-DATA-3, FR-DATA-6, NFR-3, NFR-4; assumption A-5.
  Detail: [knowledge-data.md K-1 to K-3, K-5](../components/knowledge-data.md#k-3--graphs-web-annotation-the-core-ontology-and-prov-o).

## Context

Provenance in the data model must never fail (Johannes, "what must never happen"). It must
come from recorded facts only (v1 retrospective, point 4), use the project's core ontology
(A-5: the `core` branch of `HisQu/Ontology-Development`, exact version unconfirmed), and a
dataset version must export byte-identically every time (NFR-4).

## Options

1. **One graph per dataset**, statements reified or annotated with provenance. Simple to
   load; provenance of one statement is hard to separate, and every new member rewrites it.
2. **A named-graph pair per extraction result** (assertion graph, provenance graph, as in
   nanopublications), Web Annotation for the source spans, the core ontology's
   `Assertion`/`hasSource`/`Fragment` for the claim, PROV-O for the account, with
   deterministic IRIs and no blank nodes. Curation decisions go into the dataset version's
   own graph.
3. **RDF-star** annotations on each triple. Compact, but not yet supported by every target
   in the same way.

## Decision

Option 2. Each graph is a pure function of the recorded facts, a versioned mapping file
and the IRI base. The core-ontology terms are configuration; the shipped mapping
`dmw-provenance@1` pins `core` at `d9cb1be622f8c9b17f4ab3dc5c88439f1d6e642d`. The package is
serialised from the facts, never read back from the store, because Oxigraph canonicalises
typed literals.

## Consequences

- Every statement sits in a graph whose provenance names its source version and span, step,
  Workflow version, model, host and reviewer; FR-DATA-3's criterion becomes a query.
- Graphs never change after recording, so datasets can share them and exports are stable.
- A new core-ontology release is a new mapping version; existing dataset versions keep the
  mapping they were created with.
- Nothing is specific to FactGrid or RG: a reduced export later is a different mapping.
