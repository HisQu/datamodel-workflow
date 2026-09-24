# Workpackage27: External sources and bring-your-own corpus

Status: implementation-ready scope amendment, 2026-09-24; not implemented.
Owner: DMW corpus/connectors; source owners define access and refresh permissions.
Plan mapping: [source preparation and integration](refactor_plan.md#36-source-preparation-and-integration), section 3.2 project configuration.
Dependencies: [WP16](Workpackage16.md) minimal generic corpus selection and [WP26](Workpackage26.md) revision/import contract. File-import work need not wait for provider installers or ResearchSpace export.

Users import their own corpus and connect outside sources through the same normalized record boundary. A connection retrieves evidence; it does not decide how that evidence should be interpreted in the ontology.

Import validation checks encoding, IDs, schema and resource limits before source
activation. SHACL validates the mapped RDF at WP28's integration boundary, against
the reviewed datamodel shapes; raw-source activation must not claim that acceptance.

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

Johannes confirmed uploads and external connections are equally urgent (2026-09-24). The first concrete external corpus/source and its rights/refresh requirements still need selection. Uploaded local fixtures can prove contracts meanwhile. Source synchronization is opt-in; automatic public/third-party export is a separate decision. A general PDF/OCR engine and arbitrary remote code execution are outside this package.

## Design requirements

- **DRY and reuse:** one source of truth per concern; reuse project identities, thread review, the worker, GTA, the checker and export services. Remove superseded paths only after their callers migrate.
- **Industry-standard, maintainable design:** typed contracts, immutable revisions, bounded I/O, explicit failure and recovery semantics. Use proven libraries; add abstractions only for demonstrated consumers.
- **Hierarchical modularity:** pure transformations inside a small corpus boundary; connectors handle I/O, reviewers decide meaning, and generation consumes frozen inputs. Keep routes thin and functions explicitly named; avoid deeply nested orchestration.
- **Functional and configurable:** validate declarative recipes, deterministic outputs where possible, no executable user-supplied code. Aim below roughly 500 lines per cohesive file without needless fragmentation.
- **Separation of concerns:** source correction, ontology design, extraction and provider connections retain different authority. Reuse the current source viewer, diff/review components and inbox; keep UI copy brief.
- **Verification:** test isolation, stale revisions, replay, interruption, resource limits and the human workflow. Technical success never substitutes for historical judgement.

[Implementation map](ImplementationReview.md#implementation-order) / [Overall plan](refactor_plan.md)
