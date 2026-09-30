# WP15 cleanup evidence and remaining cutover work

Updated 2026-09-25. Browser batch migration and boundary cleanup are implemented;
full legacy deletion and production cutover are not complete.

2026-09-29 ontology caller work: the record's Generate action enters a
source-prefilled datamodel thread; the direct form/poller, exclusive generation
routes and old workflow SSE/ACK transport are removed in the working tree.
[Bounded browser and bookmark proof](../archive/RefactorLocalAcceptance-2026-09-30.md#individual-record-ontology-generate-in-threads)
covers saved-recipe reload, pinned plan/model, reviewed draft, record
rediscovery and Back/Forward with two scripted replies. Historical ontology
review/edit/merge and synchronous E2E diagnostics remain.

2026-09-29 individual-annotation caller update: the record's Generate action
opens the existing annotation thread composer. The direct
[NerDialog](../../frontend/src/components/ner/NerDialog.tsx) generation form,
session progress/poller and generation retry state are removed. The `/api/ner/generate`
and `/api/ner/progress/{session_id}` routes, their request/timeout configuration,
the unused form and generation locale strings are removed with that caller.
Historical copy/review remains: Retry from a direct historical Review enters
the thread path, while Retry after copying returns to copy choices. Stale Copy
responses cannot reopen a closed dialog. New drafts and
accepted annotations are reached through the [record thread panel](../../frontend/src/components/threads/RecordThreadsPanel.tsx),
not presented as legacy annotation versions. The [bounded browser trial](../archive/RefactorLocalAcceptance-2026-09-30.md#individual-record-annotation-generate-in-threads)
accepted and rediscovered a new draft after reload with one scripted reply;
focused backend/Mongo/frontend checks passed. Synchronous E2E/OPA diagnostics
and their backend worker paths remain separate, so this is not full cutover.

## Changes made

- The browser Batch action now opens the shared
  [annotation batch panel](../../frontend/src/components/threads/ThreadBatchPanel.tsx)
  through explicit navigation state; normal thread conversations stay collapsed.
  Deleted the old E2E dialog/form/results, client worker pool, state hook and their
  retired tests. Removed `/api/workflow/e2e/config`, `/run/start` and
  `/progress/{session_id}` plus parent-session plumbing. The synchronous `/run`
  and CLI remain for ontology/annotation diagnostics; annotation batching does not
  claim that capability. Old browser runs must finish before rollout, because
  their retired progress route has no durable batch manifest to recover.
- Shared rules remain at their owners: corpus source IDs, provider budgets,
  CQ/SHACL checks and version ordering. Publication now uses its supplied database
  for both journal and branch registry, deriving recovery targets from the saved
  operation. Redundant validation/serialization inside the same operation is
  removed; storage concurrency and input-boundary verification remain.
- Eight offline operations now use one [isolated function runner](../../src/datamodel_workflow/bounded_execution.py).
  Each supplies its existing policy; the shared owner handles process lifetime,
  network restriction and failure transport. Removed caller-specific pipe wrappers
  and hidden timeout overrides. The shared implementation also closes resources
  when a subprocess cannot start.
- Removed the second `requests-cache` HTTP response cache and its direct dependency.
  Immutable ontology files remain in the verified content-addressed SnapshotSource
  cache. Mutable metadata reads are fresh; writes invalidate named snapshot refs.
  Deleted URL/cache-key scanning and the local launcher cache setting. The lock and
  test dependency files are regenerated together; private credential files are untouched.
- Configuring a snapshot catalogue or reviewed publication repository disables old
  upload, merge-publish and branch-release creation routes. They return a clear 409
  directing callers to exact thread publication before performing any mutation.
  Legacy read/view operations remain available. This prevents the old release UI
  bypassing WP12 after activating the new project contract.
- New batches, continuation and publishing are composed through the existing app,
  worker, service and checker. They do not introduce a second generation queue.
- Unified selected-source and accepted-example reads behind one corpus adapter
  boundary. Multi-source modelling now performs one bounded read instead of one
  query per source; the duplicate RG reader is deleted. Malformed RG records,
  including null header/subentries, now fail consistently rather than taking
  different paths through the old readers. Valid source text and offsets are
  preserved exactly. Versioned source storage is now available to the new corpus
  path; remaining legacy consumers still need to migrate to that boundary.

## Caller inventory and removal conditions

| Symbol/path | Current callers | Required replacement before deletion |
|---|---|---|
| `background_workers` generation and shutdown | `app.py`, routes `ontology`, `e2e`; the direct `ner` route caller is retired | Retained synchronous E2E/OPA consumers need replacement or explicit retirement before removing worker imports. |
| Individual record annotation Generate in `NerDialog` | Retired direct form/progress caller; `RecordWorkspace` → `ThreadComposer` is the verified entry | The browser generated, reviewed and accepted in a thread, then rediscovered it after reload. Preserve historical copy/review: direct Review Retry enters a thread; copy-origin Retry returns to copy choices. Synchronous E2E remains separate. |
| Individual record ontology Generate in the former dialog | `RecordWorkspace` → source-prefilled `ThreadComposer` is the verified bounded entry; the direct generation form/progress caller is retired | The browser reviewed a pinned plan/model draft, rediscovered it after reload and verified both legacy bookmarks/Back/Forward. Keep historical ontology review/edit/merge and CLI diagnostics separate. New draft review is not model publication. |
| `upstream_compat.install_all_upstream_compat_patches` / `thread_logging_resilience` | App and old background worker / OPA logging | Remove together when OPA callers leave; deleting only the repair would degrade the active old route. |
| `progress_sessions` and former `workflow_events` | Historical progress and synchronous E2E diagnostics remain; the browser workflow SSE/ACK route and runner are removed in the ontology caller cutover | Verify durable thread status/replay and the retained CLI contract before declaring the browser transport disposition complete. |
| `services/ontology_preview` and former `ontology_support` | The preview service remains for CLI diagnostics; the route helper is retired with direct browser generation | Keep configured pipeline preview/diagnostics through shared preparation and retained CLI paths; do not freeze haiu workspace semantics. |
| `run_e2e_batch.py`, `e2e_batch_runner` | Two sample shell scripts and old E2E command | A thread API batch CLI must cover the agreed diagnostic/extraction capability first; annotation-only batches are not full Mode B. |
| OPA/NER/haiu and transitive model stacks | The active legacy paths above | Remove runtime imports and dependency tree together after actual caller cutover. Current new engine itself does not call these pipelines. |
| Duplicate RG source loaders | New runtime preparation and examples | Replaced by the shared corpus read boundary; `generation/source_texts.py` is removed. RG field handling belongs to its adapter. New consumers reuse versioned source storage; full onboarding and scoped search grants remain WP26-29 work. |

This is a caller-based audit, not permission to delete source documents, CQ text,
accounts, branch metadata, old stored results or unfinished new threads.

## Proof and outstanding gates

Focused tests cover fresh GitHub metadata/auth policy, snapshot invalidation,
legacy publication bypass rejection and batch reconciliation before worker claims.
WP12-14 add their own exact-candidate, interrupted batch and continuation tests.
The final combined test totals are recorded in the parent execution summary.

A clean install without OPA/NER/haiu is **not yet possible**, because the synchronous
E2E/OPA paths and other retained legacy consumers still require them. The
individual annotation and ontology browser callers are retired with bounded
software proof. Core is available for exploratory modelling; historical acceptance
and staging publication remain open. Do not label WP15 complete from mock flows or delete distinct working
capabilities to meet a line-count target.

Rollback must preserve new-format immutable thread items, corpus/source data and
publication operation journals. Before production switch, drain/stop claims, back up
metadata, prove supported schema reads and rehearse interrupted jobs. Roll back
application routing only when the old version cannot write incompatible new storage;
never erase new work to restore old code. That rehearsal is still pending.

[Architecture refactoring map](../ArchitectureAlignment.md) / [WP15](../Workpackage15.md)
