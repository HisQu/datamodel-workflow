# Workpackage10: CQ and SHACL catalogues with precise validation semantics

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): shared checker, CLI, authenticated draft route and WP11/12 consumers implemented
on the refactor branch; real release/domain acceptance and Mode B integration remain open.
Owner: DMW contracts owner and ontology reviewers.
Original plan mapping: **validation/schema parts of WP6 and WP7**. Workpackage numbers intentionally differ from the draft's WP numbers.

The offline checker is callable by drafts, merge candidates and release adapters;
the standalone validation HTTP route is draft-only; WP12 owns authenticated publication.
Define the evaluator's semantics first;
actual CQs are generated from the user's initial request
and iterated with the design. Reviewed expected answers are needed for correctness claims,
not to begin modelling. See [IntentCQWorkflow](IntentCQWorkflow.md).
For reasoned merge/split/retain decisions at any workflow point, with a new CQ
revision and explicit expectation review, see [WP31](Workpackage31.md). The
checker and module catalogue in this package remain the validation owners.

The [plain-English workflow and optional tool boundary](ODKIntegration.md) explain how
questions, shapes, review and publishing fit together. ODK is optional ontology tooling;
pySHACL and the single CQ comparator remain the ordinary checking core.

## Dependencies and plan references

Prerequisites: [Workpackage4](Workpackage4.md), [Workpackage5](Workpackage5.md).
Relevant findings: **R10, R11, R12** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [3.4 Datamodel contracts: competency questions and shapes](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes)
- [6.4 Output: self-contained datamodel snippets](refactor_plan.md#64-output-self-contained-datamodel-snippets)
- [14.2 Open](refactor_plan.md#142-open)

## Code and test entry points

The implementation and its trust limits are recorded in
[Implementation](workpackage10/Implementation.md). The shared callable is
[`run_check`](../src/datamodel_workflow/validation/checker.py), with models in
[`validation/models.py`](../src/datamodel_workflow/validation/models.py), the
single [CLI](../scripts/check_datamodel.py), the authenticated draft-only
[route](../src/datamodel_workflow/routes/validation.py), and focused
[checker tests](../tests/validation/test_validation_checker.py). The route labels all
submitted sources unverified and cannot authorize release. Sibling-repository
links below refer to the local workspace layout and need a dependency pin.

- [ontology_merge_review.py](../src/datamodel_workflow/ontology_merge_review.py) — Existing parse/merge validation.
- [ontology_payloads.py](../src/datamodel_workflow/ontology_payloads.py) — Existing artifact payload conversion.
- [api_models.py](../src/datamodel_workflow/api_models.py) — Review/publish request boundary.
- [ontologyMergeReview.ts](../frontend/src/types/ontologyMergeReview.ts) — Existing review payloads.
- [test_merge_review_contract.py](../tests/github/test_merge_review_contract.py) — Regression fixtures.
- [kompetenzfragen_RG_gesamtkatalog_1.md](references/kompetenzfragen_RG_gesamtkatalog_1.md) — Historical CQ input; imported meaning and approval require confirmation.
- [Pinned English core catalogue](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/cq/factoid_core.md) — Available candidate questions, not approved executable fixtures.
- [CoreOntologyBaseline](workpackage1/CoreOntologyBaseline.md), [pinned rgo_core.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/rgo_core.ttl) — Selected core candidate and known import gaps; resolve through Workpackage4 before treating it as a complete validation input.
- [pyproject.toml](../pyproject.toml) — Add and pin validation dependencies.

## Implementation steps

1. Define proposed contracts/models.py, validation.py and cq.py. A CQ has stable ID, question, read-only query, module, scope, fixtures/expected outcomes, status and origin. Shapes include review provenance and explicit coverage exemptions with reasons.
   A proposed natural-language CQ can exist before its query/expectation. Link its origin
   to the intent/thread item and artifact revision; do not create a second workflow state
   machine. Keep observed query results distinct from reviewed expected answers.
2. Return one ValidationReport keyed by artifact hashes, snapshot, validator version and policy. Separate syntax, term/namespace checks, shape validity, SHACL data conformance, CQ outcomes and catalogue consistency.
3. Specify a supported inference profile and use it consistently for draft and regression evaluation. A plain ABox/TBox union does not itself establish subclass/subproperty inference. Record the chosen engine/configuration.
4. Derive candidate shapes for review from explicitly supported ontology constructs. Domain/range declarations do not imply required property presence. Unsupported OWL constructs are reported; do not silently translate arbitrary OWL cardinalities into mandatory closed-world rules.
5. Evaluate CQs according to expected results: ASK true or false, SELECT bindings/count/order policy, document versus corpus scope, and explicit not-applicable cases. A nonempty result alone is not a correctness oracle.
   If no reviewed expectation exists, record the execution and its observed answer as
   unassessed; do not claim a passed comparison or invent an empty expectation. Exploratory
   drafts can proceed to review. Required regression expectations still gate publication
   and extraction release; generated proposals cannot silently replace them.
6. Extract vocabulary references from parsed query/shape structure. Distinguish schema terms from instance IRIs, literals, built-in RDF/XSD vocabulary and complex SHACL paths. Block generated query network access and updates; apply time/result limits in an interruptible execution boundary.
7. Implement all six consistency rules from section 3.4, including reviewed-only catalogue promotion and regressions against the applicable accepted examples.
8. **Optional input migration, not a foundation gate:** after Johannes reviews the selected
   historical material, build a dry-run-first, idempotent importer for that material only.
   Confirmed research questions become domain CQs, system questions belong to the provenance
   catalogue, and modelling questions become design notes. Preserve UUIDs, origins, example
   answers and question/test-case pairings. The pinned English core catalogue is available
   as candidate input; executable queries and approvals still require review. Recheck the
   original plan's 13 outstanding PDF questions before claiming they are integrated. Missing
   material remains a named migration backlog and cannot block the shared checker, WP10's
   core completion or WP11's empty-catalogue modelling flow. Re-running a selected import
   must not duplicate UUIDs or overwrite subsequent reviewed edits.
9. Expose this same checking core through a lightweight application-independent CLI for
   local files, DMW workers and ontology CI; package it without app startup, Mongo or model
   dependencies. The optional [Workpackage25](Workpackage25.md) may bring forward this
   offline slice after snapshot inputs are agreed, before storage/catalogue integration.
   Count it here once; do not create a temporary pilot copy to port later.
10. At one optional ROBOT adapter, add OWL profile/logic/project-QC report sections. Use
    compatible pinned reasoner settings and the supplied closure, never unchecked defaults.
    Return per-section `passed/failed/skipped/unavailable`; required missing checks block
    the selected release policy. Bind the report to all inputs/profile/tool hashes as
    specified in [ODKIntegration](ODKIntegration.md#one-checking-contract).

## Linked Data and corpus evidence amendment (2026-09-24)

Use WP4's resolved, frozen dependencies for exact vocabulary checks. Check references
in selected root modules, explicitly owned candidate modules and the supplied
data/shapes/CQs against all frozen definitions. Unused read-only dependency metadata
is not a project modification or a demand to repair third-party ontologies. An unresolved
fetch or unsupported representation is a dependency diagnostic, not proof that a
standard's term does not exist. Finding a term definition does not authorize SWRL
execution or expand the supported inference profile.

Data CQs use the candidate/fixture ABox plus explicit named `rdfs:subClassOf` links,
matching the shared SHACL graph policy. Ontology-side instance assertions, examples
and controlled values cannot supply missing corpus evidence. Hierarchy triples
are schema facts, so a wildcard query is not a test of historical evidence. Actual
reference data must enter explicitly as versioned data inputs. Keep the user's
intent, proposed questions and reviewed expected outcomes distinct.

## Acceptance and verification

Implemented mechanics cover W10-AC1–5 and AC7, the CLI/shared-callable and optional
ROBOT behavior in AC6, and the empty-catalogue case in AC8. The optional reviewed
historical-catalogue importer in AC8 is not selected or implemented. WP11's modelling
worker and WP12 publication use this checker; the WP9 annotation worker produces
labelled spans and uses its appropriate span/label validator. Future integration
stages must call this same checker, not fork it.
The six consistency rules are evaluated for supplied pinned inputs, with strict
byte comparison for CQ catalogues, but release cannot infer completeness of the
caller-supplied accepted-example/owned-term inventories or apply the still-open
D18 breaking-version decision. The draft route cannot certify a release.

- **W10-AC1:** A property with a domain but no asserted value does not gain an invented minCount requirement. Unknown/unsupported derivations are visible proposals.
- **W10-AC2:** ASK false and an expected empty SELECT can pass; an unrelated nonempty answer fails the expected-result fixture. Corpus-only CQs do not fail every individual document.
- **W10-AC3:** Renaming a term identifies affected paths/CQs; valid instance IRIs and built-in datatypes are not rejected as missing schema terms.
- **W10-AC4:** Malformed shapes, timeouts, forbidden SERVICE/update/network behavior and invalid queries produce explicit blocking reports.
- **W10-AC5:** Changing an accepted example or strictness policy invalidates cached validation even when closure content is unchanged.
- **W10-AC6:** CLI and worker evaluation over identical inputs/policy agree. Without ODK,
  ordinary SHACL/CQ checks still run and optional results are visibly skipped. A policy
  requiring ROBOT cannot treat a missing tool, unsupported profile or timeout as success.
- **W10-AC7:** A new intent-derived CQ without an oracle is recorded as unassessed and can
  accompany a reviewable draft. Its generated expected answer is not a reviewed test; a
  required unassessed check blocks release. Explicit reviewed empty/false results can pass.
- **W10-AC8:** An empty catalogue is a valid starting state. Missing historical input does
  not block core checking or generation; when an import is selected, its dry-run and repeat
  execution preserve identities, provenance and subsequent reviewed edits.

The synthetic checker and route tests exercise these semantics. Actual RG/English
expected answers remain unreviewed. The checker verifies submitted manifest
consistency and compares inline CQs to the exact pinned catalogue bytes, but does
not authenticate the submitted manifest or catalogue source. Release/promotion must load trusted
catalogue and accepted-example baselines and apply the D18 policy; a passing
draft report alone is not a release decision.

## Scope, cleanup and rollout

Reuse one RDF parsing/reporting service across draft, merge and release. Do not add a second contract-check implementation to publishing or Mode B.

Define asserted-data versus inference-expanded checks explicitly. A materialized type
may satisfy a semantic constraint, but it must not conceal missing explicitly recorded
evidence. Generated CQs/shapes/expected answers are proposals until reviewed by Johannes
in both roles; a model cannot silently change the tests against which it is evaluated.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

D18 remains open: approved strictness, reviewers and breaking-version policy are required before automatic acceptance or release. Warning-only shapes do not by themselves authorize auto-acceptance.

## Architecture alignment (2026-09-24)

Use the same CQ/SHACL checks for external-data mappings and non-RG projects. Source cleanup, mapping acceptance and ontology contract approval are separate decisions; technical conformance is not historical truth.
SHACL data conformance checks mapped/extracted instance data against pinned reviewed
shapes before integration. Shape meta-validation and ontology checks are separate.
The asserted-data profile must not import ontology individuals or missing property
values to make evidence conform; unsupported entailment must fail explicitly.
WP21/28 supply the exact prospective dataset, including declared reference context
where required. Their integration adapters bind target revision and dataset identity;
this checker does not read or mutate a destination store. Tests must demonstrate that
a required value present only in ontology/example context cannot rescue missing data.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
