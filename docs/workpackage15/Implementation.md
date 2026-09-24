# WP15 cleanup evidence and remaining cutover work

2026-09-24. Safe cleanup has started; full legacy deletion and production cutover
are not complete or authorized by this record.

## Changes made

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
  preserved exactly; revision storage and external adapters remain pending.

## Caller inventory and removal conditions

| Symbol/path | Current callers | Required replacement before deletion |
|---|---|---|
| `background_workers` generation and shutdown | `app.py`, routes `ner`, `ontology`, `e2e` | All retained generation/batch callers select thread jobs; old UI/CLI consumers are migrated or explicitly retired. |
| `upstream_compat.install_all_upstream_compat_patches` / `thread_logging_resilience` | App and old background worker / OPA logging | Remove together when OPA callers leave; deleting only the repair would degrade the active old route. |
| `progress_sessions` and `workflow_events` | App indexes, old generation routes and frontend workflow runner | Retire the old polling/SSE consumer once the thread event path serves its retained actions. |
| `services/ontology_preview`, `ontology_support` | `api.py`, old ontology routes/CLI | Provide configured pipeline preview/diagnostics through the shared preparation service; do not freeze haiu workspace semantics. |
| `run_e2e_batch.py`, `e2e_batch_runner` | Two sample shell scripts and old E2E command | A thread API batch CLI must cover the agreed diagnostic/extraction capability first; annotation-only batches are not full Mode B. |
| OPA/NER/haiu and transitive model stacks | The active legacy paths above | Remove runtime imports and dependency tree together after actual caller cutover. Current new engine itself does not call these pipelines. |
| Duplicate RG source loaders | New runtime preparation and examples | Replaced by the shared corpus read boundary; `generation/source_texts.py` is removed. RG field handling belongs to its adapter. Persistent source revisions and grants remain WP26. |

This is a caller-based audit, not permission to delete source documents, CQ text,
accounts, branch metadata, old stored results or unfinished new threads.

## Proof and outstanding gates

Focused tests cover fresh GitHub metadata/auth policy, snapshot invalidation,
legacy publication bypass rejection and batch reconciliation before worker claims.
WP12-14 add their own exact-candidate, interrupted batch and continuation tests.
The final combined test totals are recorded in the parent execution summary.

A clean install without OPA/NER/haiu is **not yet possible**, because listed callers
still require them. The genuine Core import closure is not activated, full retained
UI/CLI migration and real GitHub staging publication remain open, and Johannes'
historical acceptance has not been performed. Do not label WP15 complete from mock
flows or delete working adapters to meet a line-count target.

Rollback must preserve new-format immutable thread items, corpus/source data and
publication operation journals. Before production switch, drain/stop claims, back up
metadata, prove supported schema reads and rehearse interrupted jobs. Roll back
application routing only when the old version cannot write incompatible new storage;
never erase new work to restore old code. That rehearsal is still pending.

[Architecture refactoring map](../ArchitectureAlignment.md) / [WP15](../Workpackage15.md)
