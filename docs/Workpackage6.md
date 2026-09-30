# Workpackage6: One accepted-example retrieval service

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): shared selector, annotation request integration and bounded
modelling-recipe example sharing/reuse are software verified. Injected whole-document
vector production and exact section provenance are now software verified; real-model
corpus production, measured ranking quality and legacy NER/OPA dialog retirement remain open.
Owner: Embedding maintainers and DMW generation owner.
Original plan mapping: **WP3; EMB-1–4**. Workpackage numbers intentionally differ from the draft's WP numbers.

Annotation and modelling retrieve examples using the same implementation and explicit accepted-result eligibility.

The [implementation note](workpackage6/Implementation.md) documents the shared
accepted-only selector and upstream Embedding 0.3.0 query/build contract. DMW pins
Embedding commit `d283d9b08892eac390d9f87a1ebbeba973c45c68`; the upstream
query module has no Mongo/build dependency, while legacy consumers use its
`build` extra. Annotation request preparation now uses this selector with one
WP5 eligibility read, one exact-current RG source batch and one selected accepted
batch. An absent index or vector records an explicit no-example reason. The
backend contract and tests cover both task values. In the bounded D2 model-example
path, an owner explicitly shares an exact reviewed, valid
one-primary full-model draft into the existing accepted slot, and the same
selector supplies task-qualified annotation and datamodel example groups to a
prepared NER & OPA recipe. The public model example contains the reviewed plan
explanation, TBox and ABox; the producer thread remains private. Share,
recovery and reuse must check current access to frozen auxiliary evidence, and
ranking uses the latest eligible primary revision. The [fictional browser
trial](archive/RefactorLocalAcceptance-2026-09-30.md#accepted-model-examples-in-one-ner-and-opa-starter)
proved separate annotation/model groups, private producer history and primary
source exclusion; backend checks separately cover auxiliary evidence. This
does not establish real-model corpus production, measured ranking quality or
legacy dialog cutover.

## Dependencies and plan references

Prerequisites: [Workpackage3](Workpackage3.md), [Workpackage5](Workpackage5.md).
Relevant findings: **R2, R6, R9** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [5.2 Embedding](refactor_plan.md#52-embedding)
- [6.1 One recipe](refactor_plan.md#61-one-recipe)
- [6.3 Prompts](refactor_plan.md#63-prompts)
- [7.3 Relevance ranking](refactor_plan.md#73-relevance-ranking)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [lemma_similarity_search.py](../../Embedding/src/embedding/lemma_similarity_search.py) — Current per-call FAISS load and Mongo reads.
- [retrieve_top_examples.py](../../Embedding/src/embedding/retrieve_top_examples.py) — ID retrieval implementation.
- [selection_logic.py](../../Embedding/src/embedding/selection_logic.py) — Existing ranking logic.
- [pyproject.toml](../../Embedding/pyproject.toml) — Query-only/build dependency split.
- [example_retrieval.py](../../NER/src/ner/scripts/example_retrieval.py) — Second similarity implementation.
- [create_prompt.py](../../OPA/src/opa/create_prompt.py) — Modelling example consumer.
- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — Scoped domain access.
- [test_branch_storage.py](../tests/application/test_branch_storage.py) — Branch isolation checks.

## Implementation steps

1. Deliver DocumentIndex.load and similar upstream, loading one index per worker process and index revision. Remove Mongo reads from the query path; DMW supplies candidate IDs and required text/segment metadata.
2. Separate lightweight query dependencies from index-building dependencies. Pin the Embedding release explicitly in DMW when OPA's transitive dependency stops supplying it.
3. Implement proposed generation/examples.py: fetch eligible IDs from Workpackage5, rank once, then load at most N selected accepted records. Exclude the input document, superseded results and mismatched snapshot/text revisions.
4. Return a neutral Example object shared by annotate and modelling. Render document text, accepted output and optional reviewed explanation through the prompt registry, not separate search implementations.
5. Treat an empty clean-start corpus as normal: return no examples and use snapshot example individuals where available. Missing vectors get a visible no-example reason; do not search legacy generated data.
6. Version the index manifest by embedding model/version, preprocessing, dimension and text hashes. Content text hash alone is not a sufficient embedding cache identity.

## Acceptance and verification

- **W6-AC1:** Index loading occurs once per process/revision. Searching never calls Mongo inside Embedding.
- **W6-AC2:** Rejected, unreviewed, other-branch, other-project and wrong-snapshot candidates never enter examples, even if they are the nearest vectors.
- **W6-AC3:** Zero accepted examples and missing query vectors still allow generation with a recorded reason.
- **W6-AC4:** Annotation and modelling given the same eligible candidates use the same ranker, with deterministic tie ordering.

Run upstream selection regression tests and proposed DMW tests/generation/test_example_retrieval.py; count index loads and database reads in fixtures.

## Scope, cleanup and rollout

Remove the second search implementation from DMW's active engine path. NER/OPA retain legacy code until cut-over, then leave DMW dependencies.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Neutral vector IDs (EMB-5) remain Workpackage23; the initial RG adapter must isolate current numeric-ID encoding.

## Architecture alignment (2026-09-24)

Keep one accepted-example retrieval service. WP16/26 move RG current-text reads behind the corpus adapter and exclude stale source revisions while preserving accepted history.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
