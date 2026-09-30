# Workpackage25: Optional ODK/ROBOT checking and build pilot

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): implementation specification; not started. Reviewed 2026-09-22.
Owner: ontology tooling owner with DMW contracts owner. Johannes reviews both user
perspectives; Patrick independently owns any interface integration.
Original plan mapping: **optional slice of WP2/WP6/WP7/WP13**, not a renumbering.

Prove whether a small ODK toolbox integration catches useful ontology problems and builds
traceable release candidates. One core module, five reviewed CQs and a few example
datasets are sufficient. Keep the successful adapter; do not adopt the whole ODK
repository lifecycle as a prerequisite for the refactor.

## Dependencies and plan references

Read [ODKIntegration](ODKIntegration.md), including the plain-English workflow, ownership,
checking contract and verified tool limitations. This package is an optional parallel
lane, not a prerequisite for annotation, ranking, inbox or provider work.

- [Workpackage1](Workpackage1.md): candidate ontology and review/evaluation evidence.
- [Workpackage4](Workpackage4.md): agree its module/IRI/import manifest slice first.
  The complete cache/UI migration is not a pilot prerequisite.
- [Workpackage10](Workpackage10.md): implement/reuse its small offline SHACL/CQ/report
  core first; count that implementation once in package 10. No temporary second checker.
  Its storage integration and full catalogue importer can follow later.
- [Workpackage12](Workpackage12.md): consumes successful pilot build evidence when
  publishing is implemented; the pilot neither requires nor implements production publishing.
- Overall plan: [3.3 modules](refactor_plan.md#33-datamodel-versions-and-imports),
  [3.4 contracts](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes),
  [4.1 extraction release](refactor_plan.md#41-releasing-a-datamodel-for-extraction),
  [8 caching](refactor_plan.md#8-caching), [13 packages](refactor_plan.md#13-work-packages).

## Code and test entry points

Existing code below identifies the boundaries to reuse or replace. Proposed command,
adapter, recipe and fixtures do not exist yet.

- [CoreOntologyBaseline](workpackage1/CoreOntologyBaseline.md): six pinned module links,
  source hashes and unresolved import-closure issues.
- [evaluation_baseline.py](../scripts/evaluation_baseline.py) and
  [evaluation manifest](../tests/fixtures/evaluation/manifest.json): source integrity,
  rubric and reviewer evidence; these do not execute CQs or SHACL.
- [ontology_refs.py](../src/datamodel_workflow/ontology_refs.py),
  [ontology_identity.py](../src/datamodel_workflow/services/ontology_identity.py): current
  reference identity boundaries replaced by package 4's manifest, not an ODK resolver.
- [ontology_merge_review.py](../src/datamodel_workflow/ontology_merge_review.py#L256):
  current edited TBox/ABox checks parse Turtle; retain useful parser/merge routines.
- [ontology.py upload helper](../src/datamodel_workflow/routes/ontology.py#L444): current
  sequential generated-file/publish work; package 12 separates build and publication.
- [github_io.py](../src/datamodel_workflow/github_io.py): existing GitHub writes; absent
  from the check/build runner's authority.
- [test_merge_review_contract.py](../tests/github/test_merge_review_contract.py),
  [test_github_io_contract.py](../tests/github/test_github_io_contract.py): retained regressions.
- [python-ci.yml](../.github/workflows/python-ci.yml), [pyproject.toml](../pyproject.toml):
  retain the fast offline profile; add an optional scoped ontology job/tool environment.
- [Pinned core CQ catalogue](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/cq/factoid_core.md):
  candidate question source, not five approved executable tests.

## Implementation steps

1. **Choose a meaningful slice.** Propose `fco.ttl` as the pilot module because it defines
   central factoid/evidence concepts; Johannes confirms or replaces the choice. Include
   its full pinned required closure, not unrelated modules merely to reach a file count.
   Agree identifiers/import resolution with the ontology owner. Missing dependencies
   remain an explicit failure; do not patch their meaning inside a loader.
2. **Agree five CQs and fixtures.** Use real source excerpts where available, with source
   references; label synthetic fault fixtures separately. Supply exact expected answers,
   including correct empty/false and wrong-but-nonempty cases, and SHACL-positive/negative
   examples. Johannes reviews both perspectives and the rubric independently of generated
   expectations. These fixtures do not substitute for WP1's broader held-out gold set.
   The five reviewed CQs are tooling-test inputs, not a prerequisite for starting Mode A.
   They may originate through the same [intent-to-CQ flow](IntentCQWorkflow.md) before
   Johannes reviews them; ordinary modelling starts from the user's natural-language request.
3. **Expose the shared checker.** Bring forward only package 10's offline core as one
   lightweight installable unit/CLI with no DMW app startup or provider/database dependencies.
   Its implementation owns parsing, pySHACL and CQ comparison once. Package 10 later reuses
   it for threads and catalogues; record the files and tests there rather than porting a copy.
4. **Add one optional adapter and recipe.** Pin an ODK toolbox image by immutable digest,
   select a supported ROBOT reasoner/profile and a small project report profile. Generate
   its local import catalog from the same manifest. Use bounded execution with read-only
   inputs, a writable output directory and no network or publish credentials during checks.
   Put commands in one versioned ontology recipe; a Makefile, if used, only invokes it.
   Do not install ODK in normal DMW or seed/update the whole ontology repository.
5. **Run one command on the candidate.** Proposed interface:
   `dmw-contracts check-build --manifest <candidate.json> --profile <profile.json> --output <directory>`.
   This is a new command to implement, not an existing CLI or an ODK built-in. It calls the
   same checker and optional adapter locally, in scoped ontology CI and from the DMW worker.
   Freeze an explicit input profile; do not give each caller its own rule defaults.
6. **Emit evidence and candidate files.** Return the structured report and build receipt
   described in [ODKIntegration](ODKIntegration.md#one-checking-contract), reviewed source
   modules and one combined artifact with documented contents. Keep generated outputs
   apart from editable sources. Reasoned output is optional only if a named consumer needs
   it. Recheck the actual output artifacts' declared contract; no post-check transformation
   may invalidate the receipt. The command does not commit, tag, accept or publish.
7. **Compare and decide.** Demonstrate faults that parsing alone misses, measure cold/warm
   duration and memory, and record the tool/configuration and fixture fingerprints. Reuse
   the same pinned command in ontology-repository CI for direct edits and DMW candidate
   checks. Keep the general test job ODK-free. Johannes reviews usefulness and overhead;
   retain the small adapter, simplify to standalone ROBOT, or decline further adoption.
   A changed tool choice creates new evidence rather than inheriting the previous receipt.

## Acceptance and verification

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

Add focused proposed tests for the optional adapter, shared CLI parity and candidate
receipt verification; reuse package 10's SHACL/CQ tests. Run real ROBOT fault fixtures in
the separately provisioned tool job. No mock-only claim establishes reasoner correctness.
Collect actual evidence before proposing exact production time/memory budgets.

## Scope, cleanup and rollout

No complete ODK repository migration, OBO-format mandate, new UI, second CQ engine,
automatic import refresh, new daemon, generic plugin registry or competing publisher.
The historians' ontology stays outside core imports; term reuse requires the explicit
reviewed proposal in [ODKIntegration](ODKIntegration.md#fit-with-the-core-first-design).

There is no existing ROBOT implementation to delete. Reuse/replace current parse checks
only at package 10/12 boundaries after behavior tests. Retain the ordinary validator if
the pilot is declined. After a release policy requires the optional checks, removing them
is an explicit versioned policy change, not a fallback on tool failure.

## Decisions and external dependencies

Johannes confirms the module, five CQs, fixtures and rubric; ontology owners resolve
the closure. Select tool digest, supported reasoner, profile, inference semantics and
needed output after inspection. Patrick coordinates how existing review screens consume
findings, but neither an ODK-specific screen nor frontend delivery gates this offline pilot.
Check/build success does not approve publication or an extraction release.

## Design requirements for this package

- **DRY:** reuse the snapshot manifest and shared CQ/SHACL checker; one optional ROBOT
  adapter and one build recipe, invoked by all consumers.
- **Industry-standard design:** typed file/report contracts, immutable tool/input pins,
  explicit failures and established ontology tools with a justified project profile.
- **Full modularity:** separate domain validation, tool execution, artifact building and
  publishing authority. Keep control flow shallow and functionality explicitly named.
- **Functional core:** deterministic manifest/report/result transformations with small
  injectable I/O boundaries; build only outputs with a current consumer.
- **Separation of concerns first:** minimize stored state to content references and
  evidence; no second workflow engine or duplicated validation rules. Patrick owns UI.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate)
  plus the bounded pilot acceptance above; domain approval is distinct from technical success.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
