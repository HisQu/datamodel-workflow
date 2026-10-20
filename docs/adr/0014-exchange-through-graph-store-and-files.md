# ADR-0014: Exchange with QLever and NRESE through one exporter port, by named graphs, with a staged backward direction

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-DATA-4, FR-DATA-5, FR-DATA-6, NFR-12.
  Detail: [knowledge-data.md K-7, K-8](../components/knowledge-data.md#k-7--forward-export-one-exporter-port-two-adapters).

## Context

The targets are ResearchSpace with QLever, and NRESE. Data must move back and forth; the MVP
builds the forward direction and must not make the backward one hard (FR-DATA-5). QLever
builds its index from files and also accepts SPARQL Update and the Graph Store Protocol with
an access token (`docs.qlever.dev/update`); NRESE serves the Graph Store Protocol at
`/dataset/data` (`OWL-RS/docs/ops/http-api.md`).

## Options

1. **One adapter per product** (a QLever client, an NRESE client). Precise, but every new
   target is new code.
2. **One exporter port with two standard adapters:** the SPARQL 1.1 Graph Store HTTP
   Protocol (`PUT` per named graph) and a directory hand-off of N-Quads files. Targets are
   configuration.
3. **SPARQL Update only** (`INSERT DATA` per graph). Works where updates work; large
   payloads and replace semantics are clumsier than `PUT`.

## Decision

Option 2. The unit of exchange is the named graph of K-3, so a repeated export replaces the
same graphs. Each export record keeps a per-graph digest. The backward direction reads the
same graphs back through a later importer port, diffs them against the exported version and
stages each changed graph as a new extraction result in state `proposed`, linked to what it
revises. It is never merged without a curator.

## Consequences

- QLever, NRESE, Oxigraph server and Fuseki work through configuration alone; ResearchSpace
  reads from them.
- QLever needs `PERSIST_UPDATES` for pushes to survive a restart, or the file hand-off for
  an index rebuild.
- The importer, the diff and the `imported` generation kind are the follow-up work; no
  stored format changes for them.
