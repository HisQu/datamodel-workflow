# Workpackage10: CQ and SHACL catalogues with precise validation semantics

## Purpose

Represent versioned competency questions (CQs), reviewed expectations and SHACL modules, and check explicit immutable manifests through one application-independent checker. Structural validity, observed answers, reviewed regressions and historical judgment have different authority.

## Dependencies

[WP4](Workpackage4.md), [WP5](Workpackage5.md)

[3.4 Datamodel contracts: competency questions and shapes](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes); [6.4 Output: self-contained datamodel snippets](refactor_plan.md#64-output-self-contained-datamodel-snippets); [14.2 Open](refactor_plan.md#142-open).

Code owners and verification: [datamodel/validation/checker.py](../src/datamodel_workflow/datamodel/validation/checker.py), [datamodel/validation/catalogue.py](../src/datamodel_workflow/datamodel/validation/catalogue.py), [runtime/validation_inputs.py](../src/datamodel_workflow/runtime/validation_inputs.py), [tests/validation](../tests/validation).

## Acceptance criteria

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

A plain research request can start with an empty CQ catalogue: proposed questions guide concepts, shapes and example data before executable queries exist. Preserve the initial message and clarification through existing thread references. Compile candidate queries against the pinned base plus proposed owned terms; absence from the old release alone is not an error. Imported schema remains immutable. Distinguish plain-language proposals, executable queries with observed answers and explicitly reviewed fixture expectations. Missing expectation is unassessed, never a passed check or an expected empty answer; a reviewed empty result describes its scoped dataset, not historical nonexistence.

Declare ASK truth, SELECT set/multiset/order, literal and blank-node comparison, dataset/named-graph scope and inference policy. Keep ontology examples, selected source evidence and integration data distinct. Run applicable reviewed regressions without deleting questions, weakening shapes or changing their oracles to make a draft pass. Shapes derived from OWL are reviewable suggestions: inferred type/cardinality must not silently satisfy a requirement for recorded evidence. SHACL integration checks mapped/extracted statements and the required pinned cross-record reference dataset before acceptance; a destination change requires revalidation. A failure returns to correction without discarding source or changing reviewed rules.

Local contributors, repository CI and DMW use the same versioned application-independent manifest/checker and thin CLI, without application startup, storage, credentials or provider runtime. Findings separate syntax, references, shapes, data, CQ execution/comparison, OWL profile, logic and quality, each explicitly passed, failed, skipped or unavailable. Exploratory unassessed output can be reviewed; every required publication/release check needs reviewed applicable inputs and successful results. Exemptions require visible review. Johannes owns domain expectations and D18 strictness. Acceptance, catalogue publication, extraction release and export retain different gates.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
