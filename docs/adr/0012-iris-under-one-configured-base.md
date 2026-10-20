# ADR-0012: Every identifier is an IRI under one configured base, resolved by the server

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: NFR-2, NFR-4, NFR-16, FR-DATA-3, FR-DATA-4; proposal for Q-34.
  Detail: [knowledge-data.md K-4](../components/knowledge-data.md#k-4--identifiers-proposal-for-q-34).

## Context

Exported data names DMW's things (versions, segments, Threads, datasets) by IRI. Once a
dataset is in QLever or NRESE, those IRIs are copied into other systems, so changing their
form later breaks every link (NFR-16). Q-34 left the form open until the FAIR details
(Q-27) are settled; M6 needs a form now.

## Options

1. **URNs** (`urn:dmw:…`, as v1 did). Stable, but not resolvable (FAIR A1).
2. **HTTP IRIs under one configured base**, one path form per kind, built from DMW's IDs and
   version references, and resolved by the DMW server itself.
3. **A persistent-identifier service** (w3id.org, DOIs, Handles) in front of option 2.

## Decision

Option 2, so that option 3 can be put in front later: the base is configuration
(`data.identifiers.iri_base`), every IRI is a pure function of an ID or reference, IDs are
global UUIDv7s (so no IRI repeats the project), and the server answers `GET` on every form
with a description, plus RDF for extraction results and dataset versions.

## Consequences

- IRIs are stable and resolvable by the installation that issued them.
- The base must be chosen once per installation, before the first export. A change is a
  migration. A w3id.org redirect can make it independent of a host name later.
- Resolving needs `read_project`; public resolution is a separate decision (Q-27).

## As built: the w3id.org layout (2026-10-20)

Johannes chose w3id.org for Q-77. The layout is in
[identifiers.md](../components/identifiers.md). DMW's vocabularies are fixed under
`https://w3id.org/hisqu/dmw/<vocabulary>#`. Instance data stays under this ADR's one base,
which is `https://w3id.org/hisqu/data` on the hosted server. The server resolves at `/id`
whatever the base is, and w3id.org redirects there. So "a w3id.org redirect can make it
independent of a host name later" is now how a hosted base is set up, and moving a host
changes only the redirect.
