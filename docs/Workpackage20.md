# Workpackage20: Provenance and an explicit extraction release

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): immutable draft candidate, server-authorized preparation, durable execution
and inbox correction/review implemented 2026-09-25. Draft pilots now pin selected
source membership and show persisted results/reviews. Private saved-model-draft
PROV-O has bounded proof; extraction/accepted-export provenance mapping, reviewed
real pilot and release approval remain open. See the [implementation and local preview](workpackage20/Implementation.md).
Owner: DMW contracts/export owner and ontology team.
Original plan mapping: **release/provenance portion of WP14**. Workpackage numbers intentionally differ from the draft's WP numbers.

A datamodel release is a fixed extraction contract with approved prompts, provenance mapping, regression results and acceptance policy.

## Dependencies and plan references

Prerequisites: [Workpackage10](Workpackage10.md), [Workpackage12](Workpackage12.md),
and the versioned project/task settings required for this extraction contract.
This package extends WP2/8/11 configuration with the extraction
prompt/task/review-policy contract consumed by WP21, using RG as its first configuration.
The contract itself has no RG-specific source fields or IRIs. [Workpackage16](Workpackage16.md) is required
for second-domain configuration, not as an unrelated gate on RG release work.
Delivery order: **WP20 candidate → WP21 bounded pilot → WP20 release approval →
WP21 released batches**. The pilot does not require an already approved release.
Relevant findings: **R1, R11, R12** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [4.1 Releasing a datamodel for extraction](refactor_plan.md#41-releasing-a-datamodel-for-extraction)
- [4.2 Provenance as part of the datamodel](refactor_plan.md#42-provenance-as-part-of-the-datamodel)
- [14.2 Open](refactor_plan.md#142-open)

## Code and test entry points

- [Extraction candidate](../src/datamodel_workflow/extraction/candidate.py) freezes exact
  prompt, snapshot, SHACL, CQ catalogue and checking policy without granting release authority.
- [Extraction executor](../src/datamodel_workflow/extraction/engine.py) uses the existing
  provider stage loop, exact source-evidence rules and offline checker.
- [Local preview](../scripts/preview_extraction.py) replays a supplied reply through that
  executor with a mock provider; it performs no writes or paid calls.
- [Candidate tests](../tests/extraction/test_extraction_candidate.py),
  [executor tests](../tests/extraction/test_extraction_engine.py) and
  [CLI tests](../tests/extraction/test_extraction_cli.py) cover fixed inputs, source proof and draft authority.

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [ontology_refs.py](../src/datamodel_workflow/ontology_refs.py) — Existing version identity.
- [Frozen thread inputs](../src/datamodel_workflow/threads/prepared.py) and
  [deterministic draft provenance](../src/datamodel_workflow/threads/provenance.py)
  — Current exact input/audit owners; the former metadata-only generation shim is retired.
- [annotation_spans.py](../src/datamodel_workflow/annotation_spans.py) — Evidence offsets.
- [ontology.py](../src/datamodel_workflow/routes/ontology.py) — Current publish endpoint.
- [Pinned fco_extraction.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/fco_extraction.ttl) — Selected candidate extraction vocabulary; mapping and closure still need review.
- [CoreOntologyBaseline](workpackage1/CoreOntologyBaseline.md) — Six-file candidate and import gaps; sibling working-tree files are not the selected release.
- [annotation-spans.md](../docs/annotation-spans.md) — Current span contract.
- [VersionBump.tsx](../frontend/src/components/VersionBump.tsx) — Existing version interaction.

## Corpus and pipeline scope amendment (2026-09-24)

Reuse [WP26](Workpackage26.md) exact source revisions, [WP27](Workpackage27.md) external
inputs and [WP28](Workpackage28.md) reviewed mappings. [WP29](Workpackage29.md) lets users
compose supported stages/prompts and grant scoped corpus tools in DMW. Keep this package's
existing release/execution/export responsibility; do not introduce another import pipeline,
source authority or RG-specific engine. Freeze source, mapping, pipeline and permission
revisions in the run/release provenance as applicable. Existing evidence is never rebound
to a corrected or refreshed source silently.

## Implementation steps

The release also pins its SHACL integration policy: reviewed shape bytes, supported
inference, severity handling and record/corpus validation scope. Define which reference
data is required to check a prospective integration dataset. A passing sample or
published ontology is not approval of every later mapped dataset; WP21/28 check each
candidate, and WP22 writes only the exact checked version. Source ingestion is separate.

Preserve Lotta's interpretation policy through the configured DMW extraction
contract, not the retired OPA executor. Historical
[OPA #71](https://github.com/HisQu/OPA/issues/71) records the source-passage provenance
requirement; [OPA #68](https://github.com/HisQu/OPA/issues/68) separates extraction
from interpretation. The [baseline review](workpackage2/BaselineReview-2026-09-23.md#source-provenance-clarification)
records which earlier checks existed and which validation remained unimplemented.
Use WP2's exact-text references; dependency-version metadata is not a substitute
for evidence that a factoid's quoted passage and offsets match its source revision.

1. Agree a versioned provenance mapping with the ontology team against the actual released module. Do not invent fco_extraction IRIs that are absent from the pinned closure.
2. Emit provenance from persisted run/acceptance facts, not model-authored claims: document revision/segment/span, snapshot, task/stage, prompt, model/provider, times, thread and review outcome.
3. Keep the minimal provenance identifiers already recorded in Workpackage5; this package turns them into the approved RDF representation. Distinguish sampled, edited and automatically accepted outcomes.
   WP11 establishes source-evidence validation for modelling examples. Reuse those
   references and checks; do not postpone source-grounded interpretation until
   extraction or add a second evidence store. Apply the
   [shared domain rubric](refactor_plan.md#methodological-purpose-and-acceptance).
4. Extend the existing configuration schema only for the required extraction task,
   prompt and review policy, with validated references to WP21's registered stages.
   Deliver that small registry/executor slice alongside candidate preparation,
   before validating a runnable manifest; it does not require full batch delivery.
   Define a release manifest pinning full-stack snapshot, extraction prompt/config,
   inference/validator policy, accepted fixture suite and CQ applicability/expected
   outcomes. Full second-domain setup and a visual workflow editor remain later work.
5. Create an immutable candidate manifest before approval. WP21's bounded pilot
   uses the same extraction executor as later batches against this candidate;
   it remains draft work, without automatic acceptance or export. The explicit
   release command requires D18 policy approval and reviewed pilot evidence bound
   to these exact inputs, using the same contract gates as publishing. A changed
   candidate invalidates the evidence; a tag alone never activates extraction.
6. Assign stable document/version graph identities and artifact revisions. A new release preserves older graphs; source-text changes remain traceable instead of silently rewriting evidence.

Reuse package 12's source/output manifest and check/build receipt, including its selected
tool profile, rather than rerunning a separate release checker. An optional ROBOT/ODK
pass establishes ontology engineering evidence only: extraction release still needs the
approved prompts, provenance mapping, real fixtures and Johannes's review in both roles.
See [ODKIntegration](ODKIntegration.md#one-checking-contract).

## Acceptance and verification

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

Provenance RDF serialization and extraction release approval still need their own
behavioral tests and a reviewer-approved release example; the preview tests above
do not establish those contracts.

## Scope, cleanup and rollout

Use stored execution facts already collected; do not create a parallel provenance database. Reuse contract validation and snapshot resolution.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

D18 strictness and actual provenance module availability block production release. Breaking-version policy must be agreed; the draft's proposed minor bump is not automatically adopted.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
