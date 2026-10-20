# ADR-0018: Curated artifacts are reviewed items in Git; derived data is content-addressed, local-first and rebuildable

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-20
- Deciders: Johannes
- Requirements: FR-VERSION-1, FR-VERSION-2, FR-CORPUS-4, NFR-2, NFR-4, NFR-10, NFR-16;
  Q-43 (decided 2026-10-20). Detail:
  [processes.md P-7](../components/processes.md#p-7--what-a-tool-step-produces-values-proposals-and-derived-data),
  [vector-search.md V-5](../components/vector-search.md#v-5--indexes-are-derived-data-on-the-hosts-pc).

## Context

Tool steps produce two very different things. Some outputs are reference material a team
curates and builds on: the annotation guideline, an abbreviation table. Johannes wants them
versioned and bound to the ontology version they came from (Q-43). Others are large
machine data that can always be made again: embedding indexes (RG has about 160,000
regests), expanded text views. Git and the server's small disk suit the first and not the
second. Johannes: do locally what can be done locally, and memoise.

## Options

1. **Everything as Git items.** One mechanism; huge, unreviewable binary diffs.
2. **Everything in a server-side artifact store.** Shared; server disk and memory, and every
   byte travels to the server.
3. **Split:** curated outputs are reviewed items (`artifact` kind) in project content; derived
   data is content-addressed by a manifest digest and kept on the PC that made it, with only
   the manifest recorded in the Thread log.

## Decision

Option 3. An artifact item records the exact versions it was derived from. A derived-data
manifest names the tool version, runtime, inputs and model identity; its digest is the
identity. Derived bytes are a cache: any PC rebuilds them from the manifest's inputs.

## Consequences

- Curated outputs get review, conflict checks and FAIR identifiers like the ontology.
- The server stores no indexes and no vectors; results that matter (the hits a step used)
  are in the log, so reproducibility does not depend on keeping an index.
- A second host rebuilds derived data on a cache miss, which may cost embedding calls; a
  shared server store, uploaded by digest, is a later option (Q-83).
- API embedding models can change behind the same ID; the manifest records what the
  provider reported, and recorded results stay authoritative.
