# WP15 cleanup evidence and remaining cutover work

Updated 2026-09-25. Browser batch migration and boundary cleanup are implemented;
full legacy deletion and production cutover are not complete.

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
| `background_workers` generation and shutdown | `app.py`, routes `ner`, `ontology`, `e2e` | All retained generation/batch callers select thread jobs; old UI/CLI consumers are migrated or explicitly retired. |
| `upstream_compat.install_all_upstream_compat_patches` / `thread_logging_resilience` | App and old background worker / OPA logging | Remove together when OPA callers leave; deleting only the repair would degrade the active old route. |
| `progress_sessions` and `workflow_events` | App indexes, old generation routes and frontend workflow runner | Retire the old polling/SSE consumer once the thread event path serves its retained actions. |
| `services/ontology_preview`, `ontology_support` | `api.py`, old ontology routes/CLI | Provide configured pipeline preview/diagnostics through the shared preparation service; do not freeze haiu workspace semantics. |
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

A clean install without OPA/NER/haiu is **not yet possible**, because the remaining
individual generation screens and synchronous E2E CLI still require them. Core is
available for exploratory modelling; historical acceptance and staging publication
remain open. Do not label WP15 complete from mock flows or delete distinct working
capabilities to meet a line-count target.

Rollback must preserve new-format immutable thread items, corpus/source data and
publication operation journals. Before production switch, drain/stop claims, back up
metadata, prove supported schema reads and rehearse interrupted jobs. Roll back
application routing only when the old version cannot write incompatible new storage;
never erase new work to restore old code. That rehearsal is still pending.

[Architecture refactoring map](../ArchitectureAlignment.md) / [WP15](../Workpackage15.md)
