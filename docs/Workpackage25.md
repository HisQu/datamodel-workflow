# Workpackage25: Optional ODK/ROBOT checking and build pilot

## Purpose

Pilot optional pinned ODK/ROBOT checking and building at the existing ontology boundary. Reuse snapshot resolution, CQ/SHACL semantics and publication; tooling evidence never supplies historical approval.

## Dependencies

[WP1](Workpackage1.md), [WP4](Workpackage4.md), [WP10](Workpackage10.md). [WP12](Workpackage12.md) consumes successful build evidence; production publishing is not a pilot prerequisite.

[3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports); [3.4 Datamodel contracts: competency questions and shapes](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes); [4.1 Releasing a datamodel for extraction](refactor_plan.md#41-releasing-a-datamodel-for-extraction); [8. Caching](refactor_plan.md#8-caching); [13. Work packages](refactor_plan.md#13-work-packages).

Code owners and verification: [datamodel/validation/checker.py](../src/datamodel_workflow/datamodel/validation/checker.py), [runtime/validation_inputs.py](../src/datamodel_workflow/runtime/validation_inputs.py), [datamodel/publish](../src/datamodel_workflow/datamodel/publish), [tests/validation](../tests/validation).

## Acceptance criteria

- **W25-AC1:** One selected module and its true pinned closure run without implicit downloads.
  Missing, modified or mis-mapped imports fail by name; external refreshed bytes cannot reuse
  an old receipt. Completing this does not claim the six-module stack is validated.
- **W25-AC2:** All five reviewed CQs have concrete expectations. Correct empty/false cases
  pass; wrong nonempty answers fail. A SHACL-invalid fixture fails independently of CQ results.
  The generator cannot replace the reviewed expectations without a visible re-review.
- **W25-AC3:** A supported-profile inconsistent ontology and an unsatisfiable-class fixture
  fail logical checks. Unsupported constructs/tool failure are explicit blocking results
  under the selected release policy. Project-allowed multilingual labels do not fail merely
  because an OBO default assumes a different annotation convention.
- **W25-AC4:** Local and CI calls over identical manifests/profiles produce the same normalized
  findings (excluding timings) and isomorphic RDF output graphs under the declared inference
  and output profile. Repeated runs record exact output hashes;
  byte-identical output requires a tested deterministic serialization policy, not an assumption.
  Changing fixtures, shapes, policy, reasoner, image or recipe invalidates derived evidence.
- **W25-AC5:** ODK-disabled ordinary DMW tests and core validation still work. Required
  ROBOT checks cannot be silently skipped for an opted-in release; optional checks are visibly
  skipped. No generator, route, exporter or frontend calls ROBOT directly.
- **W25-AC6:** Editing sources after a check invalidates its receipt. Editing generated
  output also invalidates evidence. Build outputs never overwrite source modules. The
  runner cannot publish; package 12 tests stale-head/receipt rejection before rollout.

Pilot one core module and its truly pinned closure with five reviewed CQ/shape/expected-answer fixtures. Use the toolbox without re-seeding an ODK repository or making ordinary DMW/tests/annotation/retrieval/runners depend on it. One ROBOT process adapter contributes to WP10’s checker; pySHACL and the expected-answer comparator retain their authority. Required missing/timeout/unsupported tooling blocks release; optional tooling is explicitly skipped, not passed.

Pin the actual OWL profile, compatible reasoner, humanities-specific multilingual quality/severity policy and tool/container/build recipe. Test a known inconsistency and unsatisfiable class; ELK success alone cannot certify unsupported constructs. Resolve imports from the WP4 manifest into a local catalog with no network refresh; distinguish owned-term findings from imported issues. ROBOT verify’s violation queries do not replace positive CQ answer comparison. Optional tooling cannot decide user intent, historical answers, CQ review or human approval.

Compare normalized findings without timing and RDF graph isomorphism under the declared inference/output policy; always record output-byte hashes, requiring byte identity only with a tested serializer policy. Source closure identity stays separate from derived candidate/fixture/expectation/policy/tool identity. Keep editable modules and specified combined/reasoned artifacts distinct; add reasoned output only for an agreed consumer. Receipts bind exact candidate source and output hashes without circular final-commit hashes. DMW’s isolated build and direct-contributor CI use the same command. One publisher checks expected head and evidence; ODK automatic tagging/releasing and rebuild-on-export are excluded.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
