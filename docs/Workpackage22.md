# Workpackage22: Idempotent RDF export and store-side CQ verification

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): local Fuseki protocol/SHACL configuration verified; accepted-release exporter not implemented. Updated 2026-09-25.
Owner: DMW export owner and selected triple-store operator.
Original plan mapping: **WP15; store verification from WP14**. Workpackage numbers intentionally differ from the draft's WP numbers.

Target decision, 2026-09-25: Johannes selected a disposable local Fuseki instance
for the first export integration test and confirmed QLever as a required additional
target. The production ResearchSpace choice remains open. A separate agent is
evaluating the local OWL-RS repository under `MEPHISTO`; consume that evaluation
before implementing store-specific support rather than duplicate or alter its work.

Accepted immutable artifacts and provenance reach the selected store reliably, and post-export CQs check the exact exported release/batch.

## Dependencies and plan references

Prerequisites: [Workpackage20](Workpackage20.md), [Workpackage21](Workpackage21.md).
Relevant findings: **R4, R11, R12** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [4.3 Export to triple stores and ResearchSpace](refactor_plan.md#43-export-to-triple-stores-and-researchspace)
- [4.1 Releasing a datamodel for extraction](refactor_plan.md#41-releasing-a-datamodel-for-extraction)
- [14.2 Open](refactor_plan.md#142-open)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [regests.py](../src/datamodel_workflow/routes/regests.py) — Existing document/export boundary.
- [RegestExportDialog.tsx](../frontend/src/components/RegestExportDialog.tsx) — Existing export UX.
- [download.ts](../frontend/src/utils/download.ts) — Existing download helper.
- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — Accepted source data access.
- [ontology_payloads.py](../src/datamodel_workflow/ontology_payloads.py) — RDF artifact boundary.
- [pyproject.toml](../pyproject.toml) — HTTP/RDF dependencies.
- [fuseki.ttl](../config/fuseki.ttl) — Local persistent dataset and explicit SHACL endpoint.
- [test_fuseki_shacl.py](../tests/export/test_fuseki_shacl.py) — Real store graph replacement, shape revisions and SHACL reports.

## Implementation steps

1. Create proposed export/models.py, service.py and sparql.py with one accepted-artifact iterator and two sinks: standards-based graph replacement and deterministic file dumps.
2. Identify named graphs by project/document/release, carrying artifact revision/hash. Use graph replacement or a documented staging/promote procedure, not append-only INSERT retries that can duplicate blank-node structures.
   Honour WP20's declared SHACL validation dataset. Where constraints depend on
   existing target/reference data, check the prospective replacement against its
   exact target revision through WP10 before promotion. Enforce that revision at
   the write boundary (conditional update or verified staging/serialization); if
   the store cannot provide the required guarantee, leave that integration mode
   unavailable rather than claiming cross-record safety from a document-only check.
3. Persist export attempts/checkpoints separately from acceptance. A store outage leaves the internally accepted result intact and retryable; never make the external store the source of truth.
4. Export required datamodel/provenance graphs and accepted artifacts, then execute corpus CQs against a defined dataset/default-graph view. Record inference expectations and differences from local validation.
5. Generate deterministic N-Quads/Turtle dumps with a specified blank-node canonicalization/skolemization policy where byte identity is required. Store hashes and a manifest for reproducible ingestion, including QLever index builds.
6. Test local Fuseki first, then a pinned QLever version. Current QLever supports SPARQL Update and Graph Store HTTP Protocol after an initial index build; reuse the same graph-replacement adapter where verified. Test authentication, update persistence across restart, named-graph query scope and replay semantics explicitly. Keep the dump/index path for reproducible bulk loading. OWL-RS follows the separate evaluation; the eventual ResearchSpace store still needs its own evidence. A generic protocol implementation is not proof of compatibility.
7. For batch failures, expose per-target progress and allow retry of unfinished graph replacements without republishing the datamodel.

## Acceptance and verification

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

Add proposed tests/export/test_export.py with HTTP fault injection and container/staging integration matrices per store. Keep network-free serialization tests in normal CI.

## Scope, cleanup and rollout

Implement store-specific branches only for demonstrated deviations. Reuse contract query execution policy; do not duplicate CQ semantics in each exporter.

Consume the selected immutable release artifact and build receipt from package 20.
Do not run ODK/ROBOT or rebuild ontology files in export/store adapters. Store-side CQ
results use the same expected-answer and applicability policy, with explicit differences
between store inference and local checking. See [ODKIntegration](ODKIntegration.md).

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

The local integration target is decided: Fuseki first, QLever also required. D17's
production ResearchSpace selection and operator access remain a later deployment
gate, not a blocker for local implementation. OWL-RS compatibility follows the
separate evaluation. Unsupported or untested versions stay explicitly pending.

Protocol references: [Apache Jena releases](https://jena.apache.org/download/) and
[QLever update configuration](https://docs.qlever.dev/update/). QLever requires an
update access token by default and explicit update persistence; use authorization
headers rather than putting tokens in URLs. Integration records pin the actual
binary version or container digest and configuration used.

Local Fuseki 6.2.0 is available at `http://127.0.0.1:3032/dmw`; query, Graph Store
and SHACL endpoints are `/query`, `/data`, `/shacl`. SHACL is explicitly enabled
by the committed configuration; it is not part of the default command-line dataset.
The [local store guide](workpackage22/LocalStores.md) records setup and verification.

## Architecture alignment (2026-09-24)

Export consumes exact source/mapping/release provenance. External imports belong to WP27; do not duplicate ingestion or normalization inside the export client.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
