# Workpackage20: Provenance and an explicit extraction release

## Purpose

Record exact source and generation provenance and distinguish exploratory extraction from an approved immutable extraction release. Review and an explicit release policy authorize later integration; preview alone does not.

## Dependencies

[WP10](Workpackage10.md), [WP12](Workpackage12.md). [WP16](Workpackage16.md) is required for the second-project configuration, not the first candidate pilot.

[4.1 Releasing a datamodel for extraction](refactor_plan.md#41-releasing-a-datamodel-for-extraction); [4.2 Provenance as part of the datamodel](refactor_plan.md#42-provenance-as-part-of-the-datamodel); [14.2 Open](refactor_plan.md#142-open); [Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance).

Code owners and verification: [extraction](../src/datamodel_workflow/extraction), [routes/extraction_releases.py](../src/datamodel_workflow/routes/extraction_releases.py), [runtime/pipeline_release.py](../src/datamodel_workflow/runtime/pipeline_release.py), [provenance.py](../src/datamodel_workflow/provenance.py).

## Acceptance criteria

- **W20-AC1:** Before release, the same provenance serializer produces a local
  preview from reviewed pilot drafts, resolving vocabulary IRIs, exact source
  text/spans and stored run configuration, without accepted-graph writes or export.
  After release, every accepted test artifact's RDF provenance resolves to the
  same persisted evidence and execution facts.
- **W20-AC2:** A missing provenance vocabulary term, failed regression or unapproved acceptance policy blocks extraction release.
- **W20-AC3:** Release replay is immutable after prompt/config edits; a new snapshot requires a new release decision.
- **W20-AC4:** Out-of-range spans and mismatched source revisions fail evidence checks rather than generating plausible but incorrect provenance.
- **W20-AC5:** A candidate can be exercised by the WP21 pilot before release
  approval, without exposing it as an approved extraction release. Approval checks
  matching pilot evidence; changed prompts, policy, sources or contracts require
  renewed checks/review. No second extraction executor is introduced for testing.

Bind extraction to exact source quotations, release/recipe/checker identities and selected label policy. The same recorded facts produce the preview and accepted RDF; a candidate pilot may precede final approval but cannot auto-accept or export. Recheck changed pilot inputs. Prospective integration declares pinned reference data and destination state. Until Lotta’s FCO mapping is reviewed, use symbolic PROV-O with urn:dmw: identities and no public export.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
