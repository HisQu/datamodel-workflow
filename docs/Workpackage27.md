# Workpackage27: External sources and bring-your-own corpus

## Purpose

Bring uploaded material and configured read-only external corpora into the same corpus model. Importing source data does not run a model, approve its meaning or activate a partially imported dataset.

## Dependencies

[WP16](Workpackage16.md), [WP26](Workpackage26.md)

[3.6 Source preparation and integration](refactor_plan.md#36-source-preparation-and-integration).

Code owners and verification: [corpus/imports](../src/datamodel_workflow/corpus/imports), [routes/corpus.py](../src/datamodel_workflow/routes/corpus.py), [tests/corpus](../tests/corpus).

## Acceptance criteria

- **W27-AC1:** Import a small non-RG CSV with different IDs, metadata and segments; open records, start a thread and run the same modelling engine.
- **W27-AC2:** Interrupted page import resumes once; repeated imports of identical content produce no extra revisions or billable generation.
- **W27-AC3:** A lost page-commit or activation response reconciles on retry without duplicate revisions or a partially visible corpus; another manifest cannot steal the staged cursor/current pointer.
- **W27-AC4:** Upstream changed row plus local OCR correction produces a visible conflict. Removed upstream rows do not erase local evidence.
- **W27-AC5:** Invalid encoding/schema, duplicate IDs, oversized content, unavailable source, expired credentials and rate limiting have actionable outcomes without partial activation.
- **W27-AC6:** Two users/projects cannot read each other's private connectors or unpublished data; secrets never appear in returned metadata.
- **W27-AC7:** Verify file import and one real configured read-only connector through the frontend. Simulated HTTP tests alone do not establish the real connector gate.

Uploaded and read-only connected corpora are equally supported inputs to the same neutral revision service. Journal ordered bounded pages, validate duplicates/rights/encoding/schema, seal full membership, then activate atomically. Staged pages are not the current corpus. Preserve original bytes, locator, parser version, rights and metadata. Refresh uses three-way reconciliation with local corrections; missing upstream rows need explicit keep/exclude decisions and never erase evidence. Scan/resume/cancel share the existing worker ceiling and storage, without claiming an upstream transactional snapshot. Secrets remain at the installation I/O owner. The full original-corpus scan waits for Johannes’s read-only account.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
