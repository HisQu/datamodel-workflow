# Workpackage28: Reviewed cleaning and mapping into the datamodel

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): shared prospective dataset checking prerequisite implemented, 2026-09-24; mapping recipes and execution remain open. Reuse the [WP21 checking boundary](workpackage21/Implementation.md); it does not confer semantic acceptance.
Continuation: [current ownership and next main-path priority](Workpackage26-29-Continuation.md). Raw-source import activation does not satisfy this package's semantic integration gate.
Owner: DMW preparation/mapping boundary and shared generation/checking engine; users review source meaning.
Plan mapping: [source preparation and integration](refactor_plan.md#36-source-preparation-and-integration), [two operating modes](refactor_plan.md#4-two-operating-modes).
Dependencies: [WP26](Workpackage26.md), an input slice from [WP27](Workpackage27.md), [WP10](Workpackage10.md), and the [WP20](Workpackage20.md) candidate/release contract. Mapping design may begin before the extraction release is approved; normal production integration requires the approved release.

Users clean and map outside datasets into their chosen datamodel. Structured fields may use deterministic mappings; ambiguous meaning follows the same intent, CQ, proposal and review process as source-led modelling.

## Implementation steps

1. Define a versioned, declarative mapping recipe from exact source fields/representations to datamodel terms, datatypes, units and stable identifiers. Include null/missing-value rules and declared transformations. Resolve mappings against a pinned datamodel release; avoid arbitrary scripts or a second workflow engine.
2. Keep reversible text/format cleanup separate from interpretation. Whitespace/date normalization is a typed transformation; deciding that a field represents a historical office, person or relationship requires a reviewed mapping. Preserve the original field value and source address beside each derived assertion.
3. Preview one small sample with source, cleaned value, mapped statements and unmapped/ambiguous rows. Reuse the current source/ontology work area and thread history. AI suggestions use the existing GTA engine/tools and budgets; deterministic rows do not spend model tokens.
4. Reuse Mode A for unresolved meaning or missing ontology terms and Mode B for execution under an accepted mapping/release. Bring genuinely new terms through explicit proposals. Imported records never grant permission to modify an ontology module.
5. Run the same CQ/SHACL checker over sample and accepted fixtures with independently reviewed expected answers. 'No answer' and not-applicable remain explicit outcomes. Source fixes cannot be used to manufacture a passing historical answer.
   Validate the actual mapped instance data against the pinned reviewed shapes, not
   just the shape file or ontology. Before integration, check the declared prospective
   dataset (candidate plus explicit reference/target context under replacement rules).
   Bind its hashes/membership and expected target revision to the report. Missing
   required checks or changed inputs block promotion; WP22 owns the conditional write.
6. Execute approved mappings in bounded, resumable batches using existing scheduling and acceptance policies. Bind outputs to source revision, recipe hash, release hash and run identity. Store exceptions for targeted human review and export through WP22; no duplicate pipeline, retry loop or result store.
7. Mapping or source revisions make affected outputs candidates for reprocessing, not silently replaced accepted data. Show changed assertions and preserve rejected/previous results and provenance.

## Acceptance and test cases

- A non-RG tabular sample maps deterministic columns with zero provider calls and produces valid statements tied to exact source fields.
- An ambiguous row starts a modelling discussion, leads to a reviewed CQ/mapping revision, then joins the same extraction path.
- Incorrect units/types, missing values, identity collisions and a plausible-but-wrong mapping are caught by reviewed fixtures, including negative answers.
- Changed source or recipe invalidates the prior check acknowledgement; interrupted batch retries do not duplicate accepted assertions or exports.
- Missing required properties, incompatible datatypes and cross-record violations
  fail the SHACL integration gate even when RDF syntax and individual sample checks
  pass. Raw imported source stays available for correction; neither a model nor an
  importer may weaken reviewed shapes to clear the failure. Required reference data
  is explicit and pinned, and destination changes force revalidation.
- Permissions, budgets, rate limits and per-record failures use shared policies. User reviews a small original/cleaned/mapped comparison in the actual UI.

## Code to reuse and ownership

- [generation stages](../src/datamodel_workflow/generation/stages), [execution](../src/datamodel_workflow/generation/execution.py): existing configured stages, tools and GTA boundary.
- [checker](../src/datamodel_workflow/validation/checker.py) and [WP10](Workpackage10.md): the single CQ/SHACL authority.
- [thread acceptance](../src/datamodel_workflow/threads/acceptance/service.py), [batch manifests](../src/datamodel_workflow/threads/batches.py), [WP21](Workpackage21.md): reuse execution/review persistence, extending the installed task contract only as required.
- [WP20](Workpackage20.md) provenance/release and [WP22](Workpackage22.md) export: use their exact identities and idempotent sinks.
- [WP26](Workpackage26.md) owns source revisions; [WP27](Workpackage27.md) owns external I/O. Neither performs semantic acceptance on behalf of this package.

## Review and limits

Johannes selects a few representative external records and confirms meanings, transformations and expected CQ answers. Mapping is project-specific configuration over reusable functions. No universal entity resolver, automatic ontology merger or visual pipeline programming language is introduced without demonstrated need.

## Design requirements

- **DRY and reuse:** one source of truth per concern; reuse project identities, thread review, the worker, GTA, the checker and export services. Remove superseded paths only after their callers migrate.
- **Industry-standard, maintainable design:** typed contracts, immutable revisions, bounded I/O, explicit failure and recovery semantics. Use proven libraries; add abstractions only for demonstrated consumers.
- **Hierarchical modularity:** pure transformations inside a small corpus boundary; connectors handle I/O, reviewers decide meaning, and generation consumes frozen inputs. Keep routes thin and functions explicitly named; avoid deeply nested orchestration.
- **Functional and configurable:** validate declarative recipes, deterministic outputs where possible, no executable user-supplied code. Aim below roughly 500 lines per cohesive file without needless fragmentation.
- **Separation of concerns:** source correction, ontology design, extraction and provider connections retain different authority. Reuse the current source viewer, diff/review components and inbox; keep UI copy brief.
- **Verification:** test isolation, stale revisions, replay, interruption, resource limits and the human workflow. Technical success never substitutes for historical judgement.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) / [Overall plan](refactor_plan.md)
