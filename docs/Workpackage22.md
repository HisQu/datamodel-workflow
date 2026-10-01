# Workpackage22: Idempotent RDF export and store-side CQ verification

## Purpose

Export accepted released RDF idempotently, with exact manifests and store-side CQ verification. Remote availability and retries do not change accepted local work.

## Dependencies

[WP20](Workpackage20.md), [WP21](Workpackage21.md)

[4.3 Export to triple stores and ResearchSpace](refactor_plan.md#43-export-to-triple-stores-and-researchspace); [4.1 Releasing a datamodel for extraction](refactor_plan.md#41-releasing-a-datamodel-for-extraction); [14.2 Open](refactor_plan.md#142-open).

Code owners and verification: [export](../src/datamodel_workflow/export), [tests/export](../tests/export).

## Acceptance criteria

- **W22-AC1:** Exporting the same accepted revision twice yields the same graph content and provenance with no additional triples; deterministic dumps have identical hashes.
- **W22-AC2:** A timeout after a successful remote write followed by retry is harmless. Failure halfway through a batch does not mark unexported items complete.
- **W22-AC3:** Old release graphs remain available; no draft/rejected data is exported.
- **W22-AC4:** Released corpus CQs run over the intended union/named graph dataset and produce the agreed expectations after export.
- **W22-AC5:** Each claimed store has recorded integration evidence. Fuseki passes graph-replacement and query checks; QLever builds/queries the generated dump and, for a version supporting updates, passes the same replacement, authenticated-write, restart-persistence and query checks. Do not assume that updates are persistent or that multi-graph promotion is transactional without proof.
- **W22-AC6:** A target change between SHACL checking and promotion causes a
  conflict/recheck, never a stale validated write. A lost successful promotion
  response is reconciled by exact operation/artifact identity. File exports record
  the checked dataset manifest and make no assertion about an unrelated live store.
- **W22-AC7:** Fuseki exposes SHACL validation for the exact versioned shapes
  developed with the TBox. Valid and invalid examples exercise SHACL Core and
  SPARQL constraints on the declared data graph. A report is not write enforcement:
  DMW must block invalid promotion and bind the report to the checked shape/data
  revisions. Never validate a union containing unrelated releases, drafts or shapes.

Separate local acceptance from remote publication: export journal/retry cannot mark an uncertain remote write complete. Preserve canonical RDF and actual output hashes. Declare the intended store dataset and inference semantics. Require real versioned Fuseki and QLever auth/update/dump/restart evidence; do not infer a generic transaction capability. Conditional promotion binds the checked destination manifest; a changed target must revalidate, and unsupported promotion is explicit. Never rebuild release artifacts during export.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
