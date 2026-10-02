# Workpackage9a: Inbox interface and linked-record discussions

## Purpose

Provide a readable private inbox over existing thread and corpus owners. A discussion may link several documents or none; the selected execution target is explicit and is not inferred from those links.

## Dependencies

[WP5](Workpackage5.md), [WP8](Workpackage8.md), [WP9](Workpackage9.md), [WP11](Workpackage11.md)

[Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance); [9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations); [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8); [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract).

Code owners and verification: [routes/threads.py](../src/datamodel_workflow/routes/threads.py), [frontend/src/components/threads](../frontend/src/components/threads), [tests/pipeline/transport/test_routes.py](../tests/pipeline/transport/test_routes.py).

## Acceptance criteria

- From a record, open the filtered inbox, save two threads sharing a record and one thread linking multiple records, reload and find each through authorized source lookup. Linked records open the retained viewer.
- Add notes and document links; repeated operation IDs are idempotent and changed payloads conflict. Two-tab stale edits preserve newer work, and late navigation responses cannot alter the selected thread.
- A discussion with no linked record supports notes and later link changes without provider work. Modelling runs require an explicitly selected source/intent and valid preparation; saving a discussion does not dispatch one.
- Explain missing Core/runtime configuration while discussion storage remains usable. With a verified setup, run the selected target and inspect queue, draft, review and acceptance; other linked records are not implicitly analysed.
- Preserve readable original conversation, correction reasons, immutable old attempts and exact source backlinks through branch switches, reload and deep links. Do not silently replace an already accepted result.
- Check desktop/narrow layouts, keyboard focus, dark/light appearance and bounded session draft handling. Regest, Ontology, Split, source viewer and annotation editor retain their existing interactions.
- A two-branch historian walkthrough and full Core generation remain human acceptance gates; scripted persistence/revision checks do not establish their quality.

Reuse the existing source viewer and annotation editor. Show the original ordered user/assistant discussion and attributable correction reasons, with links to exact source revisions and attempts. Preserve unsubmitted text on thread navigation within the authenticated session and clear it on logout. Search authorized history beyond one loaded page; ignore stale asynchronous navigation responses. Notes and links can be saved without a provider call; annotation-only discussion does not require modelling intent.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
