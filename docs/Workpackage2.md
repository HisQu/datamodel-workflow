# Workpackage2: Minimal project context, identities and settings

## Purpose

Give every document, revision, project and corpus an explicit identity and settings owner. Keep legacy RG conversion at its adapter; new domains use the same neutral contracts.

## Dependencies

[WP1](Workpackage1.md)

[2. Target architecture](refactor_plan.md#2-target-architecture); [3.1 Concepts](refactor_plan.md#31-concepts); [3.2 Project configuration](refactor_plan.md#32-project-configuration); [3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports); [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8).

Code owners and verification: [projects/context.py](../src/datamodel_workflow/projects/context.py), [application_settings.py](../src/datamodel_workflow/application_settings.py), [corpus/models.py](../src/datamodel_workflow/corpus/models.py).

## Acceptance criteria

- **W2-AC1:** Two fixture projects with equal document IDs, branch names and versions have
  distinct reference/derived-key identities. Calling the legacy RG adapter with the other
  project fails before I/O. This is not a claim of live multi-project storage support.
- **W2-AC2:** Existing ontology_identity and loose fields still coalesce on retained paths;
  conflicts fail before I/O. An unresolved branch/tag is never accepted as a resolved closure.
- **W2-AC3:** Invalid YAML, unknown fields/adapters and missing enabled-capability settings
  identify the offending field. Documented precedence is deterministic, and independent
  configurations in the same process do not leak values into one another.
- **W2-AC4:** Project/document/segment references round-trip. Emoji, combining marks, CRLF,
  repeated text, empty documents and boundary spans follow the specified policy. Stale hashes,
  out-of-range spans and split surrogate pairs fail explicitly; no text is silently changed.
- **W2-AC5:** The touched service rejects an unauthorized project/operation without relying
  solely on the route. Valid RG behavior and selected legacy request aliases still work.
- **W2-AC6:** New context/settings modules import without database/provider calls or private
  configuration loading. Existing offline tests remain green; new modules pass focused Ruff
  and strict type checks. Record precisely which old paths still use compatibility settings.

Load settings explicitly after environment bootstrap with documented precedence, no I/O at schema import and no secret serialization. Validate references at the boundary, freeze text/revision hashes and Unicode code-point spans, and convert UTF-16 only at the browser boundary. Wrong-project legacy requests fail before storage/provider work.

API startup rejects missing, default or short JWT signing secrets before storage initialization; schema imports never read that secret. API and worker require a supported MongoDB replica set before initializing storage. The present installation is a testing setup: production MongoDB TLS/firewall, login throttling and read-only corpus credentials require Johannes’s deployment review in Phase 5, not an inferred production approval.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
