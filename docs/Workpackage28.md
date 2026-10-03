# Workpackage28: Reviewed cleaning and mapping into the datamodel

## Purpose

Clean and map structured source fields using reviewed declarative recipes and the shared step/check/review path. Deterministic formatting is distinct from interpreting ambiguous historical meaning.

## Dependencies

[WP10](Workpackage10.md), [WP20](Workpackage20.md), [WP26](Workpackage26.md), [WP27](Workpackage27.md)

[3.6 Source preparation and integration](refactor_plan.md#36-source-preparation-and-integration); [4. Two operating modes](refactor_plan.md#4-two-operating-modes).

Code owners and verification: [corpus/mapping.py](../src/datamodel_workflow/corpus/mapping.py), [datamodel/validation/datasets.py](../src/datamodel_workflow/datamodel/validation/datasets.py), [tests/corpus](../tests/corpus).

## Acceptance criteria

- **W28-AC1:** A non-RG tabular sample maps deterministic columns with zero provider calls and produces valid statements tied to exact source fields.
- **W28-AC2:** An ambiguous row starts a modelling discussion, leads to a reviewed CQ/mapping revision, then joins the same extraction path.
- **W28-AC3:** Incorrect units/types, missing values, identity collisions and a plausible-but-wrong mapping are caught by reviewed fixtures, including negative answers.
- **W28-AC4:** Changed source or recipe invalidates the prior check acknowledgement; interrupted batch retries do not duplicate accepted assertions or exports.
- **W28-AC5:** Missing required properties, incompatible datatypes and cross-record violations
  fail the SHACL integration gate even when RDF syntax and individual sample checks
  pass. Raw imported source stays available for correction; neither a model nor an
  importer may weaken reviewed shapes to clear the failure. Required reference data
  is explicit and pinned, and destination changes force revalidation.
- **W28-AC6:** Permissions, budgets, rate limits and per-record failures use shared policies. User reviews a small original/cleaned/mapped comparison in the actual UI.

Declare field mapping, type/unit/null/identity transformations and source-field/span provenance; deterministic cleaning uses no provider call. Interpretation ambiguity returns to the ordinary modelling/review path rather than an automatic entity resolver or ontology merger. Mapping outputs follow one recipe, checker, acceptance and export contract; source/recipe changes create new candidates and leave old accepted assertions unchanged. No executable user code or separate retry/result store.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
