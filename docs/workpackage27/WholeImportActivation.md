# WP27 whole-import activation contract

Current status and sequencing: [WP26–29 continuation handoff](../Workpackage26-29-Continuation.md). The generation switch and durable installed-Mongo scan paging are implemented.

Status: shared visibility fence, atomic generation activation and shared-worker scan dispatch implemented with disposable-Mongo tests. Reasoned missing-row keep/exclude decisions passed a fictional browser trial on 2026-09-28. Staged pages remain bounded by installed byte/record limits; the final transaction switches one source pointer regardless of generation page count. A full remote-source run and historian review remain open. An installed Mongo scan is not a point-in-time upstream snapshot.

## Delivered prerequisite

[CorpusVisibility](../../src/datamodel_workflow/corpus/visibility.py) owns one version counter per project/corpus and short transaction mechanics. The repository remains the only source revision authority. Manual corrections, initial source capture and generation activation advance the counter atomically with publication; replay and pending-journal repair do not publish again. Import review binds the observed version, so a later corpus change requires another review. Record-list cursors bind the same scope/version; an old next page returns a conflict and the Sources UI offers a fresh list without closing the selected record. This does not freeze the external source.

Publication and version-bound reads require MongoDB 5+ with a replica set. Local integration Mongo uses that topology. Effective-current, exact-pin and history reads now resolve published generation members alongside legacy heads, and raw page activation is rejected.

## Decision and ownership

A reviewed full import becomes visible through **one source-generation pointer change**. Page staging stores bytes, immutable WP26 revisions and revision references, but cannot change the effective current corpus. [CorpusRepository](../../src/datamodel_workflow/corpus/repository.py) owns effective-current resolution, manual edit conflict checks, and exact revision/history reads. [ImportService](../../src/datamodel_workflow/corpus/imports/service.py) owns retrieval provenance, page journal, generation sealing and activation; [ImportReviewer](../../src/datamodel_workflow/corpus/imports/review.py) owns owner-scoped review. [ScanService](../../src/datamodel_workflow/corpus/imports/scan.py) owns installed-source claims and the durable cursor. Manifests are not a text-record store; thread attempts and drafts are not import jobs.

`activate` rejects raw page IDs. A generation may seal only ordered, distinct pages from one owner/source/recipe and, for installed Mongo, a terminal cursor chain. This avoids both page-by-page partial publication and a giant transaction across 71,503 RG rows.

## Revision and visibility schema

`corpus_revisions` remains the sole text payload store, with project/corpus/document/revision identity, exact text hash, parent and provenance. Candidate revisions are inert before publication. The [generation membership index](../../src/datamodel_workflow/corpus/generation_members.py) stores `(project_id, corpus_id, source_key, generation_id, document_id) -> revision_id, row_locator, prior_upstream_revision, disposition`; it contains references only, never duplicate sections or original bytes. A generation is sealed after page order, ID uniqueness, hashes, count and terminal cursor checks. An unchanged record may refer to an existing revision. A previously published row absent from a refresh is carried forward as unresolved evidence and blocks activation until a reasoned keep/exclude decision pins the reviewed current document or absence. Keep retains source membership; exclude removes current membership while preserving prior revision and decision history. No omission silently deletes evidence.

`corpus_import_sources` retains the source-scoped active generation pointer and its compare-and-swap predecessor. A corpus-scoped visibility version fences competing manual additions and edits, including an unclaimed ID that a new source might import. A bounded final transaction checks the reviewed pointer and visibility version, switches one source pointer, advances that version, and writes an immutable activation receipt. The receipt binds the sealed generation, page digest, review digest, source identity, and reviewed visibility version. It resolves an unknown commit response even after subsequent edits. No page transaction publishes a head or sets a revision globally visible.

Heads retain local/manual overlay and its ordered history; the generation index supplies imported upstream membership. The repository computes effective current from the active source generation plus any local overlay. A local correction remains effective when incoming upstream text is unchanged. If upstream and local text both change from the common base, activation is blocked. An identical, unmodified unclaimed original can adopt upstream lineage without changing its original/current evidence references. Exact-pin and history reads derive publication from generation receipts as well as manual commits; the legacy `activated` Boolean alone does not publish page-staged revisions.

Current reads, listings, source links and manual-save previews go through repository resolution. Bounded effective-current reads use one Mongo snapshot across the source pointer, generation references, heads and revision payloads. List cursors bind the corpus visibility version, so pagination cannot silently mix pages across a flip; a stale cursor restarts. A pinned `DocumentRef` continues to address its exact immutable revision and span independently of the current generation. Unpublished candidate IDs remain inaccessible through ordinary exact-pin reads.

## Review, edits and publication

Page staging uses deterministic operation IDs, persists original bytes and retrieval metadata in bounded manifests, and inserts candidate revisions idempotently in the WP26 store. A retry with the same ID and different bytes is an error. A lost page response first checks the staged record. The scan worker resumes the persisted page cursor; neither page order nor worker retry grants publication authority.

After the terminal page, the backend seals a whole-import digest over ordered page hashes, source identity, parser recipe and the expected source pointer. Review counts additions, changed/unchanged records, conflicts and unresolved absences against the active generation and corpus visibility version. It scans bounded staged pages for counts and returns the first 100 row summaries with a `rows_next_after` cursor; the owner-scoped rows endpoint serves subsequent bounded pages without rescanning the full generation. Any corpus change invalidates a staged review cursor. Activated receipts retain their historical row statuses. The final short transaction does not rescan the source: its pointer/version compare-and-swap proves the reviewed local state has not changed, and the sealed digest binds the staged page set.

Manual saves and first-read RG bootstrap participate in the visibility fence transactionally with their head update. A save compares the **effective** revision the editor saw, not a stale physical head field; a concurrent generation flip or another editor causes an explicit conflict. The pending-save journal and idempotency behavior remain in use. Import activation and manual save both advance the corpus visibility version, so a save after review and before the flip makes the review stale. Activation never writes upstream changes over a local overlay. Source identity collisions across connectors remain review conflicts, not implicit merges.

The [page journal](../../src/datamodel_workflow/corpus/imports/page_journal.py)
stores one scoped reference per ordinal, with a fixed sequence digest/count in the
generation root. Assembly reserves that identity before member writes. Sealing and
review stream the journal; interrupted reference or member writes replay without
mixing another sequence. Builds stay unavailable for review until sealed. Existing
array-based local receipts retain read/replay compatibility, but new roots never
store page arrays. Tests cover crash recovery, competing sequences, gaps and the
terminal-cursor boundary.

The [shared worker scheduler](../../src/datamodel_workflow/runtime/work_scheduler.py) now alternates thread and import claims under one concurrency ceiling. The [scan worker](../../src/datamodel_workflow/corpus/imports/worker.py) dispatches one bounded installed-source page per claim; the scan manifest is its progress authority. Rate and size limits apply to source reads, and activation remains a separate reviewed command. A stop prevents new claims and cursor advancement but can leave an in-flight staged observation for replay on resume.

`capture_installed_mongo_page` replays a persisted deterministic page before another
source read. The scan journals each page reference before advancing its scoped
cursor and stores an empty terminal observation for exact page boundaries and empty
sources. Sealing streams that journal instead of accumulating page IDs in the browser
or generation root. Disposable-Mongo tests cover interruption after capture and
reference writes, expired claims, empty terminal reads and source/configuration drift.

Review legacy adoption at the shared capture boundary before full traversal:
`CorpusService.read_current_many` can capture an already visible adapter-backed
record into the revision store. Distinguish that baseline capture from publication
of newly imported records. HTTP and worker capture must use the same effective-
current/adoption contract; do not introduce a worker-only fallback bypass to hide
the distinction. Source reads, staged revisions and activation retain separate
owners, and staging new corpus material must remain inert until review.

## Upstream capture guarantee

Atomic **local** visibility does not imply an external database snapshot. The installed Mongo reader currently obtains separate ID-ordered live pages. A concurrent upstream insertion behind the cursor, deletion, or update can produce a scan that never existed at one instant. Page bytes and retrieval times make that observed scan reproducible after staging, but do not prove upstream point-in-time consistency. If a connector supplies an immutable export, stable snapshot token, or version/ETag that can be verified through the terminal page, bind it to the generation and reject drift. Otherwise label the manifest an observed scan with its retrieval window and per-page provenance; require explicit review of additions, changes and removals. Do not claim snapshot consistency or infer deletion from a missing row without a complete, stable scan. A later refresh can compare content hashes and create a new reviewed generation.

## Delivery slices and proof

1. **Shared visibility fence (implemented):** manual edits/bootstrap and generation activation commit against one corpus version. Listing cursors and reviews bind that version; replay, rollback and concurrent-edit regressions run against disposable Mongo.
2. **Repository generation migration (implemented):** two staged pages remain inert until one pointer flip. Tests exercise current/many/list, exact pins, history, legacy heads, original evidence and manual corrections. A failed switch leaves the old generation visible.
3. **Review and concurrency (implemented):** sealing checks ordered terminal pages; review preserves unchanged local corrections and identical-original adoption, rejects changed upstream/local conflicts and source collisions, and binds stale previews. Owner-scoped cursor pages expose all generation members, including conflicts beyond the first 100 and unresolved absences. Previously published rows missing from a refresh are retained until a reasoned keep/exclude decision is saved. Its chained audit and exact reviewed current reference are checked before activation; a later local edit or stale preview blocks publication until re-review.
4. **Worker and connector capture (implemented; live acceptance pending):** the shared lifecycle dispatches bounded installed-Mongo pages, persists and resumes the cursor, and seals a multi-page or empty-terminal observed scan. Disposable-Mongo tests cover interruption, replay, expired claims, configuration/source drift and unresolved absences. A fresh local UI trial, full remote-source run and human review remain open; upstream mutation between pages cannot be ruled out as a snapshot. The 500-record limit applies to staged pages, not the sealed generation transaction.

WP28 mapping consumes pinned source revisions and a reviewed datamodel release after raw-source activation. It owns semantic assertions and CQ/SHACL integration checks; this pointer switch cannot certify them.
