# Workpackage26: Versioned corpus editing and preparation

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): source corrections and reviewed, named exact-line segmentation are implemented and browser verified. Linguistic lemmatization, historian review and broader preparation remain open; WP26 is not complete.
Continuation: [current ownership, evidence and next main-path priority](Workpackage26-29-Continuation.md).
Owner: DMW corpus boundary; Patrick owns the integrated source editor; Johannes represents operator and historian review.
Plan mapping: [source preparation and integration](refactor_plan.md#36-source-preparation-and-integration), [methodological purpose](refactor_plan.md#methodological-purpose-and-acceptance).
Dependencies: WP2 identities and WP5/9 persistence/review boundaries. The generic project slice of [WP16](Workpackage16.md) can proceed alongside this; full WP15 deletion is not a prerequisite.

Users can add records, fix OCR/transcription mistakes, and refine an existing or uploaded corpus without changing the evidence behind earlier research.

## Current implementation boundary

The [corpus repository](../src/datamodel_workflow/corpus/repository.py) stores immutable, ordered text-section revisions under project/corpus/document identity and exact UTF-8 hashes. The first managed read of an RG record durably captures its reconstructed `RG_raw` text and existing content-hash revision; later upstream changes cannot replace that baseline. A versioned adapter also permits a configured non-RG project to add records. Installation-owned read/edit allowlists and the existing permission level guard the [source API](../src/datamodel_workflow/routes/corpus.py). Manual editors can preview, save with an expected revision and operation ID, compare the original, and page committed history. The pending-save journal recovers interrupted saves and retains a losing candidate for authorized editor review without making it current. Publication of the head and corpus visibility version now requires a MongoDB 5+ replica-set transaction.

The neutral [source panel](../frontend/src/components/source/SourceRevisionPanel.tsx) appears in the Sources workspace and existing Regest view. A thread's source links refresh only through an explicit action for the next attempt; older attempts, accepted evidence and exact references remain pinned. The shared source service excludes old accepted examples from current-text eligibility. The [named derivative store](../src/datamodel_workflow/corpus/derivative_store.py) and Sources panel now preview, review and retain deterministic line segments with recipe/version and exact parent revision, while leaving original and corrected text distinct. Older derivatives remain readable and visibly stale after correction or source removal. RG's “lemma” IDs and abbreviation fields do not prove linguistic lemmatization; that scope remains open. WP27's bounded import path preserves uploaded original bytes and metadata and activates reviewed manifests through this revision store; whole-source import remains open. Corpus-wide tool grants remain WP29. Legacy generation still reads original `RG_raw`; correction is not yet an end-to-end legacy generation cutover. SHACL checks gate later data integration, not saving a text correction.

Repository and HTTP integration tests cover exact text, scope isolation, conflicts, interrupted-write replay, permissions and limits. Local browser checks passed correction, original comparison, reload and explicit thread refresh at 1440, 986 and 375 px without overflow or JavaScript errors. The dedicated [local API check](../scripts/verify_corpus_local.py) passed twice against a separate synthetic record with exact CRLF text, save replay, pinned thread evidence, refresh and history; it made no model call. The [continuation handoff](Workpackage26-29-Continuation.md#evidence-and-next-priority) records the latest combined suite totals. Historian review and full cutover remain open, so these checks do not close WP26.

The later [reviewed source-segment browser trial](archive/RefactorLocalAcceptance-2026-09-30.md#offline-verification-cited-assessment-and-reviewed-source-segments) saved and reloaded a named Lines derivative, corrected its parent source, then read the stale derivative with its original parent and spans. A save against the old parent returned 409; the original source stayed unchanged. The final 24 source-focused frontend tests, TypeScript and production build passed. This proves the bounded segmentation method, not a linguistic lemma or semantic mapping.

The installation read policy also guards the complete thread/batch HTTP boundary, including saved audit reads, retry, continuation and publication. A denied reader cannot reopen frozen source text through those routes. This coarse policy also blocks source-free inbox access for that user; fine-grained grants and revocation of already queued/running work remain WP29. Legacy RG routes retain their existing read policy. Removing access never deletes stored evidence.

## Implementation steps

1. Introduce one corpus service behind the existing project adapter. Store immutable source revisions and an atomically updated current-revision pointer. Use existing `DocumentRef` identity and exact UTF-8 hashes; preserve original input bytes/metadata and the correction author, reason and parent revision.
   WP27 import manifests record retrieval and parsing provenance for these same revisions; they are not a parallel source-record store.
2. Model corrected text and lemmatisation/segmentation as named, versioned representations. Never overwrite the original with a normalized or lemmatised form. Record the transformation recipe/version; invalidate derived representations when their input revision changes.
3. Add scoped add/edit/preview/save APIs. Manual edits may be saved explicitly by an authorized editor; automated cleaning produces a reviewable diff. A save requires the expected current revision and an idempotency key. Two concurrent edits conflict rather than overwrite each other.
4. Reuse the source viewer and diff components for a small correction flow. Show which version is in use and allow comparison with the original. Do not require a modelling thread for every spelling correction; a thread may discuss several source revisions.
5. New runs resolve the selected revision once. Existing attempts, quotes, spans, accepted examples and exported provenance keep their exact prior references. Choosing a newer source in unfinished work is explicit and forces re-preparation/revalidation; stale spans are never automatically applied to the changed text.
6. Build dependency invalidation from existing content hashes. Re-index only changed source representations, not the whole corpus. An older accepted example may remain auditable but is ineligible as a current-text example until reviewed against the revised source.

## Acceptance and test cases

- Correct `Petcr` to `Peter`; the new version is visible while the old draft still displays its original exact quote.
- Two editors start at the same revision: one succeeds, the other sees a conflict with both edits preserved for review.
- A repeated save after a lost response creates one revision. A failed save never updates the current pointer alone.
- Appending records does not change existing IDs; identical local IDs in two corpora/projects cannot collide or leak.
- Unicode/CRLF changes, changed segment boundaries and stale quote offsets are covered. Lemma/index derivatives are tied to the selected source hash.
- A browser correction, next-attempt refresh and reload prove the user flow. No source purge or remote write-back is involved.
- Manual edit, file import and connector refresh resolve through the same corpus read API. Their old revision references and quote spans remain pinned while the current pointer advances.

## Code to reuse and ownership

- [text_references.py](../src/datamodel_workflow/text_references.py): exact document/segment identity and offset validation.
- [projects](../src/datamodel_workflow/projects): existing project settings/context; add one corpus service and adapter contract here or in one cohesive corpus package.
- [workflow_inputs.py](../src/datamodel_workflow/runtime/inputs.py): shared authorized source/reference and accepted-example loading for annotation, modelling and thread links. The generation and modelling runtimes consume it directly and preserve frozen engine inputs.
- [thread repository](../src/datamodel_workflow/threads/repository.py), [carry-forward](../src/datamodel_workflow/threads/carry_forward.py): preserve audit and exact source references; do not duplicate them as a corpus workflow engine.
- [regests routes](../src/datamodel_workflow/routes/regests.py): retained RG transport/viewer behaviour, not the new neutral storage authority.
- [WP20 provenance](Workpackage20.md): share source/derivation identifiers, not a second provenance schema.

## Review and limits

Johannes reviews whether the original/correction/lemmatisation distinction matches scholarly practice. Existing project access distinguishes source read and edit; separate connector administration permission remains WP27 work. No new multi-customer tenancy is planned. OCR engine replacement, PDF layout reconstruction and upstream write-back require a concrete connector need; correcting existing OCR text is in scope now.

## Design requirements

- **DRY and reuse:** one source of truth per concern; reuse project identities, thread review, the worker, GTA, the checker and export services. Remove superseded paths only after their callers migrate.
- **Industry-standard, maintainable design:** typed contracts, immutable revisions, bounded I/O, explicit failure and recovery semantics. Use proven libraries; add abstractions only for demonstrated consumers.
- **Hierarchical modularity:** pure transformations inside a small corpus boundary; connectors handle I/O, reviewers decide meaning, and generation consumes frozen inputs. Keep routes thin and functions explicitly named; avoid deeply nested orchestration.
- **Functional and configurable:** validate declarative recipes, deterministic outputs where possible, no executable user-supplied code. Aim below roughly 500 lines per cohesive file without needless fragmentation.
- **Separation of concerns:** source correction, ontology design, extraction and provider connections retain different authority. Reuse the current source viewer, diff/review components and inbox; keep UI copy brief.
- **Verification:** test isolation, stale revisions, replay, interruption, resource limits and the human workflow. Technical success never substitutes for historical judgement.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) / [Overall plan](refactor_plan.md)
