# Workpackage27: External sources and bring-your-own corpus

Status: bounded upload and installed-Mongo import slice implemented and locally tested, 2026-09-24; WP27 remains open.
Continuation: [current ownership, evidence and next main-path priority](Workpackage26-29-Continuation.md); [whole-import activation design](workpackage27/WholeImportActivation.md) for the pending full-source slice.
Owner: DMW corpus/connectors; source owners define access and refresh permissions.
Plan mapping: [source preparation and integration](refactor_plan.md#36-source-preparation-and-integration), section 3.2 project configuration.
Dependencies: [WP16](Workpackage16.md) minimal generic corpus selection and [WP26](Workpackage26.md) revision/import contract. File-import work need not wait for provider installers or ResearchSpace export.

Users import their own corpus and connect outside sources through the same normalized record boundary. A connection retrieves evidence; it does not decide how that evidence should be interpreted in the ontology.

Import validation checks encoding, IDs, schema and resource limits before source
activation. SHACL validates the mapped RDF at WP28's integration boundary, against
the reviewed datamodel shapes; raw-source activation must not claim that acceptance.

## Current implementation boundary

The [Sources workspace](../frontend/src/components/source/CorpusWorkspace.tsx) accepts bounded CSV, JSON and text uploads. The [pure parser](../src/datamodel_workflow/corpus/import_inputs.py) checks encoding, field selection, IDs, sections and limits before staging. An [installed Mongo reader](../src/datamodel_workflow/corpus/mongo_source.py) can inspect a configured collection through fixed projection and bounded ID-ordered pages; its connection configuration contains an environment-variable reference, not a URI or credential in project metadata. The first selected source is the original application's `UserData.RG_raw` (71,503 source records confirmed). No `Core` branch or collection was found in that source registry. This source selection is separate from ontology selection.

Both inputs use the [same import service](../src/datamodel_workflow/corpus/import_service.py) and [WP26 revision repository](../src/datamodel_workflow/corpus/repository.py). A staged, owner-scoped manifest retains exact original bytes, retrieval/source and recipe provenance, row locators, metadata, expected bases and resulting revision references. It does not own a second text-record store. Preview exposes additions, changes, unchanged records and conflicts. Per-record review shows proposed, current and common-base sections. A bounded MongoDB transaction activates all reviewed revisions together; an activation receipt reconciles a lost response even after a later local edit. Reads of multiple heads use one snapshot cursor. Existing local corrections remain current when upstream text is unchanged; an upstream change against a local correction blocks activation for review. Import activation only changes raw source evidence; it is not SHACL validation or semantic integration.

The slice is capped at 4 MiB and 500 records per staged operation. Upload and installed-Mongo pages can be staged and reviewed through the UI, but the full durable worker page loop, refresh/removal reconciliation and connector administration permission are not yet delivered. Johannes authorized the existing Mongo account for read-only testing; its real five-record preview passed in the browser without source writes. A dedicated read-only account remains a release gate. Historical review is still pending. See [local acceptance steps](workpackage27/LocalAcceptance.md).

**Unresolved implementation design for full-source imports:** the current activation transaction publishes one bounded manifest by changing document heads and the source's active-manifest pointer together. Several pages staged against the same source pointer cannot be activated by repeatedly calling that operation: the first page advances the pointer, later pages fail its compare-and-swap check, and publishing pages one at a time would expose an incomplete corpus. Durable paging therefore needs a reviewed whole-import visibility/activation contract before a worker page loop is added. This is an engineering dependency, not a request for new source access or a change to the existing atomic review contract.

The [whole-import activation contract](workpackage27/WholeImportActivation.md) records the proposed repository generation switch and upstream capture limits. Its first prerequisite now uses one [corpus visibility version](../src/datamodel_workflow/corpus/visibility.py) across existing manual edits, initial source capture and bounded import activation. Reviews and listing cursors bind that version; stale pages require refresh and stale reviews cannot activate. Short transactions preserve the existing pending-save journal and immutable revision store. Publication/version-bound reads require a MongoDB 5+ replica set. Whole-generation switching and background paging remain pending; the bounded activation path remains in force.

## Implementation steps

1. Deliver two equally urgent vertical slices in parallel after agreeing the shared revision/import contract: file upload (CSV/JSON/text) with field/ID/encoding preview, and one representative read-only API or database connector selected with Johannes. Neither is a prerequisite for starting the other. Avoid an open-ended connector marketplace or one bespoke pipeline per source.
2. Define a small installed connector contract: inspect capabilities, preview schema/sample, read bounded pages and resume. Validate declarative configuration; never import arbitrary code, execute user SQL, or expose arbitrary URLs as model tools. Database access uses a read-only account and configured tables/queries.
3. Store an immutable import manifest: connection/source locator, retrieval time, upstream revision/ETag where available, original content hashes, parser/recipe versions, selected fields, rights/attribution metadata and resulting WP26 corpus revision IDs. The manifest is provenance, not a second source-record store. External data is input, not executable instructions.
4. Stage new or refreshed records and show additions, changes, duplicates, missing fields and conflicts before activation. Use stable external IDs scoped by connection/corpus; fuzzy entity matching is a later reviewed proposal, never an implicit identity merge.
5. Add a typed import handler to the existing worker scheduling infrastructure, with a frozen import manifest, bounded page work, a durable cursor and an idempotent page/activation operation. Atomically advance the WP26 current-revision pointer only after a reviewed stage is complete; recovery reconciles a lost commit response against the same manifest and revision IDs. Do not model imports as LLM annotation runs or add a second scheduler. Retry only safe reads under configured time/size/concurrency/rate limits; honour Retry-After. A full refresh compares revision/content hashes rather than reprocessing everything.
6. Preserve local corrections when upstream data changes: present the upstream revision, the local revision and their common base. Never silently overwrite local work or propagate changes back to the source. Disconnect stops future refreshes while preserving imported evidence and existing runs.
7. Reuse shared credential encryption/access primitives when WP17 supplies them, but keep external-data connection identity separate from AI-provider connection identity. Until then use installation-admin references to secrets, never keys in project YAML, URLs, logs or thread messages. Remote HTTP connectors need explicit host/network/redirect policy and upload resource limits before exposure to users.

## Acceptance and test cases

- Import a small non-RG CSV with different IDs, metadata and segments; open records, start a thread and run the same modelling engine.
- Interrupted page import resumes once; repeated imports of identical content produce no extra revisions or billable generation.
- A lost page-commit or activation response reconciles on retry without duplicate revisions or a partially visible corpus; another manifest cannot steal the staged cursor/current pointer.
- Upstream changed row plus local OCR correction produces a visible conflict. Removed upstream rows do not erase local evidence.
- Invalid encoding/schema, duplicate IDs, oversized content, unavailable source, expired credentials and rate limiting have actionable outcomes without partial activation.
- Two users/projects cannot read each other's private connectors or unpublished data; secrets never appear in returned metadata.
- Verify file import and one real configured read-only connector through the frontend. Simulated HTTP tests alone do not establish the real connector gate.

## Code to reuse and ownership

- [project configuration](../src/datamodel_workflow/projects/config.py) and [application settings](../src/datamodel_workflow/application_settings.py): declarative installed capabilities and frozen configuration.
- [source identities](../src/datamodel_workflow/text_references.py), [WP26](Workpackage26.md): one canonical corpus revision store.
- [durable batches](../src/datamodel_workflow/threads/batches.py) and [worker](../src/datamodel_workflow/threads/worker.py): reuse scheduling, recovery and resource limits through a typed import handler; do not enqueue imports as fake LLM annotation jobs or introduce another job authority.
- [WP17](Workpackage17.md): secret/access primitives; distinct connection purposes and permissions.
- [WP24](Workpackage24.md): consumes this onboarding capability, does not implement it again. [WP22](Workpackage22.md) remains outbound export.

## Review and limits

Johannes confirmed uploads and external connections are equally urgent (2026-09-24). The original application's Mongo `UserData.RG_raw` is the first concrete source; its access and refresh rights still require review. Daniel's remote six-module Core commit `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` is the chosen ontology starting point, independent of this corpus connection. `core2duo` is a different, unapproved selection. Exact external pins and an exploratory local Core closure are recorded under WP4; official ontology identities and semantic release review remain open. Source synchronization is opt-in; automatic public/third-party export is a separate decision. A general PDF/OCR engine and arbitrary remote code execution are outside this package.

## Design requirements

- **DRY and reuse:** one source of truth per concern; reuse project identities, thread review, the worker, GTA, the checker and export services. Remove superseded paths only after their callers migrate.
- **Industry-standard, maintainable design:** typed contracts, immutable revisions, bounded I/O, explicit failure and recovery semantics. Use proven libraries; add abstractions only for demonstrated consumers.
- **Hierarchical modularity:** pure transformations inside a small corpus boundary; connectors handle I/O, reviewers decide meaning, and generation consumes frozen inputs. Keep routes thin and functions explicitly named; avoid deeply nested orchestration.
- **Functional and configurable:** validate declarative recipes, deterministic outputs where possible, no executable user-supplied code. Aim below roughly 500 lines per cohesive file without needless fragmentation.
- **Separation of concerns:** source correction, ontology design, extraction and provider connections retain different authority. Reuse the current source viewer, diff/review components and inbox; keep UI copy brief.
- **Verification:** test isolation, stale revisions, replay, interruption, resource limits and the human workflow. Technical success never substitutes for historical judgement.
- **Hierarchical review:** fix a defect at the boundary that owns it, reuse the existing authority, and remove obsolete downstream workarounds after callers migrate. Add a generic abstraction only when a concrete consumer needs it.

[Implementation map](ImplementationReview.md#implementation-order) / [Overall plan](refactor_plan.md)
