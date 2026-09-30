# WP4 execution record: immutable sources and shared snapshots

Implemented on the refactor branch, 2026-09-23. Daniel's six-module Core starting
baseline is confirmed by Johannes. Production Core closure activation
and an actual staging GitHub webhook delivery remain open; this is not full WP4
sign-off. WP4, WP5 and the model-label correction belong to the existing refactor
PR, with one [local acceptance guide](../archive/RefactorLocalAcceptance-2026-09-30.md).

## One path from source to snapshot

1. [Source reader](../../src/datamodel_workflow/datamodel_snapshots/source.py)
   resolves a branch or tag to a full commit before loading any file. Conditional
   requests revalidate mutable refs; pinned contents verify their Git blob hash.
2. [Shared Mongo cache](../../src/datamodel_workflow/datamodel_snapshots/content_cache.py)
   separates ref metadata from immutable content and manifests. Generation checks
   prevent an in-flight fetch from undoing invalidation. API and worker processes
   use the same store through the lazy [runtime adapter](../../src/datamodel_workflow/runtime/snapshots.py).
3. [Resolver](../../src/datamodel_workflow/datamodel_snapshots/resolver.py)
   passes verified bytes to the [pure builder](../../src/datamodel_workflow/datamodel_snapshots/builder.py).
   Each Turtle module has separate blank-node scope. Only configured imports are
   followed; cycles terminate and missing imports fail by name. No RDF parser
   fetches an arbitrary import URL.
4. The canonical manifest hashes source, shape, CQ, fixture, guideline and label
   bytes. `closure_sha256` identifies sources. Derived-result keys additionally
   require builder, configuration and relevant input hashes. ODK can consume this
   boundary later without becoming a second configuration authority.

[Authenticated endpoints](../../src/datamodel_workflow/routes/datamodel_snapshots.py)
serve the server-configured current closure or a recorded closure by hash.
Historical reads rebuild from cached bytes without consulting a moved branch.
An explicit stale-read option is marked in the response; it cannot authorize
publishing. The default catalog stays unset until the
[Core release inputs](CoreReleaseInputs.md) are agreed.

Historical access is bounded by the current configured root/module inventory,
IRIs, source paths and import mapping. This is a content allowlist, not a separate
project-to-snapshot ownership ledger. Projects with the same authorized source
inventory may address the same content hash. A future requirement for revoking
individual historical closures needs an explicit access receipt.

## Reuse and deletion

- Existing GitHub file helpers delegate to the verified source reader. The old
  file-last-modified lookup and its file/ref race are removed. Successful writes
  and signed allowlisted push events invalidate ref metadata.
- Raw and processed legacy viewer files share one resolved commit. Merge review
  no longer caches mutable graphs under a version-only key. It uses caller-owned
  graphs over shared immutable bytes; branch A and B cannot share the wrong graph.
- Merge decision parsing, models and serialization moved into focused
  [ontology_merge modules](../../src/datamodel_workflow/ontology_merge/).
  The compatibility facade keeps existing callers without duplicate algorithms.
- Labels and guidelines accept an explicit release/ref. Draft version and
  guideline version are separate. Older drafts lacking their own guideline pin
  show a notice when using the document's legacy metadata; an unknown guideline
  does not silently read `main`.
- Publishing rechecks the resolved current head immediately before the first
  write. Multi-file atomic publication remains WP12; this guard does not claim
  to make a sequence of GitHub file writes atomic.
- WP15 removed the remaining `requests-cache` transport on 2026-09-24. Mutable metadata is read fresh; verified source content continues to use SnapshotSource caching.
  It is not an authority for the new immutable source reader.

## Evidence and remaining gates

Tests cover conditional 304 reads, moved tags, invalidation races, exact byte/blob
hashes, import cycles, namespace preservation, cold/warm equivalence, offline
historical loads, derived-key changes and publish refusal. A disposable real Mongo
test checks cross-instance cache behavior and conflicts. Signed webhook tests
cover signature failure, repository scope and duplicate delivery.

The existing local Core/corpus and synthetic generation/edit/accept/batch HTTP
checks pass on the updated application. They establish compatibility; the Core
viewer now reads the resolved closure but does not approve it. Full test
commands and final results are in the [shared guide](../archive/RefactorLocalAcceptance-2026-09-30.md).

Before production activation:

1. Finish explicit module declarations/IRI mappings and fixed external imports for
   Daniel's selected inventory, then configure `snapshot_catalog` and test current
   and earlier refactor-era snapshots. Baseline selection is already settled.
2. Configure a staging webhook secret and verify an actual GitHub push delivery.
   Local HMAC tests do not establish the GitHub App's installed permissions.
3. Coordinate the closure identity consumed by Patrick's frontend and WP8/9's
   attempts. Existing legacy payloads retain their historical shape.

Rollback uses the preceding application revision and leaves additive cache data
intact. No historical ontology or annotation record is migrated or rewritten.

Scope confirmation: pre-refactor ontology compatibility is not required. Earlier
legacy-viewer checks document the current scaffold only; old missing labels and
old review metadata do not gate the new Core workflow. Keep snapshots and audit
for newly created work so future Core changes cannot silently reinterpret it.

## Linked Data correction and Core review candidate (2026-09-24)

The Git-only implementation has been extended through the same resolver/cache,
with external schema documents frozen as read-only dependencies. The unchanged
Core re-audit resolved genuine standard definitions before preparing the one-line
`coreApplied` correction. [CoreReleaseInputs](CoreReleaseInputs.md) records that
candidate and its original DOAP endpoint diagnostic. The resolver now accepts an
administrator-supplied `linked_data.document_sources` map from a document IRI to
an exact HTTP(S) retrieval URL. The URL still passes the existing public-address,
redirect, TLS, byte and parse checks; only RDF declaring the original requested
term resolves it. The recorded policy and manifest bind the source URL and exact
raw/canonical hashes, and historical closures remain replayable offline.

For the local DOAP repair, map `http://usefulinc.com/ns/doap` to the maintainer's
pinned `schema/doap.rdf` at
[`ewilderj/doap@a0683cbd`](https://github.com/ewilderj/doap/blob/a0683cbd8b18cfc23963615d3df7f79d9640d7c3/schema/doap.rdf).
That schema imports `http://xmlns.com/foaf/0.1/index.rdf`, whose RDF declares
`http://xmlns.com/foaf/0.1/`; record this exact alias in the existing `import_map`.
The local cache-only Git replay resolved `doap:repository` in closure
`ef0720b4b9423353daf80e35721469b1abc845198d61baee09e544cd7937d0b8`.
This is a technical draft closure, not an ontology publication or release approval.
The schema-1 evidence above remains historical; do not rewrite its old receipts.
[Core PR #68](https://github.com/HisQu/Ontology-Development/pull/68) contains the one-line fix. The local workflow stays on `coreApplied` until it is merged.

Earlier resolver verification: 821 offline backend tests and 113 disposable-Mongo
integration tests passed. Ruff and strict mypy passed across the changed Python
boundaries; 21 focused consumer/runtime tests also passed after the final typing
cleanup. The live local runtime prepared regest `10100081` without a provider call,
replayed the new closure from cached bytes, and retained access to its schema-1
predecessor. That replay retained DOAP's TLS retrieval failure; the mapped-source
replay above now resolves it without inventing a Core declaration. Neither replay
confers release approval. The local project configuration now contains the pinned
source map and import alias; the next verified runtime restart loads them.

The cleanup shares one verified snapshot reader and frozen-input loader across
modelling, generation and knowledge retrieval, one candidate-tree identity helper
across draft checking and publication, and one named-class hierarchy projection
across SHACL and CQ evaluation. External definitions remain available for lookup
but outside editable module ownership. Ontology instance examples cannot supply
the corpus answers used to assess a draft.
