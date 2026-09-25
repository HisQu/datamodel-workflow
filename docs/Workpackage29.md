# Workpackage29: In-app research pipelines, prompt sections and scoped skills

Status: installed-recipe validation, in-app recipe editing/selection and one bounded annotation-plus-modelling composition slice implemented; WP29 remains open.
Continuation: [current ownership, evidence and next main-path priority](Workpackage26-29-Continuation.md); [local recipe review](workpackage29/LocalAcceptance.md) for the supported slice.
The planned [WP30 CQ workspace and flow view](Workpackage30.md) presents and
edits this same recipe and versioned CQ contract after its executable bindings
are validated; it adds no second runtime or prompt store.
Its dedicated Pipelines tab will replace the separate batch interface and provide
input/output and result-audit navigation. The flow viewer/editor comes last;
continue the immediate execution and integration work first.
Owner: DMW workflow configuration and tool authorization; GTA owns provider execution; Patrick owns the integrated UI.
Plan mapping: [configurable research pipelines](refactor_plan.md#37-configurable-research-pipelines-and-scoped-skills), sections 3.2, 6.1-6.3 and 7.5.
Dependencies: WP8/9/11 engine and prompt contracts, WP16 generic project/corpus boundary. WP26/27 supply source preparation and connector capabilities when a pipeline selects them. Do not wait for all connector types or provider installers to prove composition.

Researchers assemble and revise workflows inside DMW instead of asking developers to encode a new pipeline for each corpus or research question. RG is one configured use case. This is not yet delivered by the current fixed annotate/plan/model composition.

Current boundary: the existing [PromptSet](../src/datamodel_workflow/generation/prompts.py) remains the only ordered stage definition. A [shared installed-recipe resolver](../src/datamodel_workflow/generation/pipelines.py) validates annotation and datamodel bindings before preparation; modelling revalidates its frozen prompt before execution. The shared [recipe control](../frontend/src/components/threads/RecipeControl.tsx) inspects and edits stage message sections inside the existing generation panels. It supports plan/model with up to three model stages and an optional installed source-annotation stage before plan. Adding that stage reads the configured annotation recipe from the prompt service, binds its output explicitly in the plan message and dependency, and preserves the other message text. Removing it refuses edited or dangling references rather than guessing how to rewrite a custom prompt. The same preview and personal Git revision selection cover both compositions. Validation checks templates and stage bindings, not source-rendered messages or historical meaning.

Task-aware [prompt routes](../src/datamodel_workflow/routes/prompts.py) reuse the configured Git repository and personal namespace. Saving validates the executable recipe and uses the existing blob compare-and-swap; both runtimes select an exact personal commit through one resolver. Prepared attempts retain their original prompt bytes, source and hashes. Unsaved or loading selections block generation; choosing the installed recipe discards the draft. The local setup supports inspection, editing and validation; personal Git writes require the existing explicit `workflow.prompt_write_branch` setting. No remote write branch was enabled by this slice. See [local review steps](workpackage29/LocalAcceptance.md).

New deterministic stage types, general graph composition, scoped skill/corpus grants, source-specific rendered preview, and a browsable shared recipe catalogue remain pending. The two supported compositions share the same bounded executor and worker; this is not completion of the full configurable pipeline workpackage. The next composition step should add typed input/output bindings and a second materially different installed stage combination only after its real consumer is identified; arbitrary drag-and-drop or a parallel pipeline store would outrun the executable registry.

## Implementation steps

1. Evolve the existing `PromptSet` into the versioned pipeline contract: named stages from the installed registry, typed input/output artifact bindings, dependencies, prompt-section references, validator policy, allowed tools and resource budgets. Keep one authority for stage order rather than adding a parallel `PipelineDefinition`. Extend its ordered dependencies to support reuse and branching where an actual workflow needs it. Reject cycles, missing inputs and incompatible types before save/run; do not invent a programming language or another scheduler.
2. Implement one resolver that turns project defaults, chosen pipeline revision and explicit user overrides into a frozen run contract. Record the effective pipeline/prompt/tool-permission hashes in the existing prepared run and attempt. Edits affect new attempts only. Existing annotation/modelling recipes become built-in configurations over these primitives as their replacements pass tests; never execute both recipes for one user action.
3. Offer in-app stage selection, ordering, input binding and configuration using existing forms and review components. A compact list/step editor is sufficient initially; a node canvas is not required. Users can inspect the resolved pipeline and run one stage or a small sample before a larger batch.
   WP30 will render the validated stages in the dedicated Pipelines tab after the
   immediate workpackages, with layout preferences kept
   outside the executable revision; a graph edit must serialize back to this
   same recipe and pass the same checks.
4. Reuse the prompt service to edit/rewrite named prompt sections with preview, immutable revisions and rollback. Make composition/override order explicit; show the exact effective prompt with source references before a run. User text cannot override code-enforced permissions or budgets. Do not duplicate prompt storage for each stage/provider.
5. Define a small skill manifest: human-readable purpose, installed tool IDs, input/output schemas, prompt guidance and requested capabilities. A skill is reusable guidance plus authorized functions, not uploaded executable code or implicit shell/MCP/network access. Bind its version to the prepared run; unsupported skills fail validation.
6. Users grant each stage access to named corpora, collections/subsets, source representations and permitted operations. The backend intersects these grants with current user/project access at dispatch and every tool call. Revocation during a run stops subsequent dynamic reads and blocks publication or reuse of unpublished outputs that relied on inaccessible material until explicit review/resume under valid grants. Protected audit and frozen references remain available only under normal data-access policy. Search/retrieve tools accept scoped references, return exact revision/field/span citations, and cannot broaden their own scope through model arguments or a retrieved document.
7. Resolve dynamic material references through the same corpus service: explicit records or a declared query/filter. Freeze the resulting dataset manifest before interpretation; newly retrieved external material becomes a versioned input under WP27. Revoke access stops future reads/dispatch; already-created audit references remain protected under normal data access. Bound search results, bytes, calls, time and tokens; record why material was selected.
8. Reuse the existing GTA completion loop, worker lanes, retry/cancellation, validation, audit and acceptance. A pipeline may combine deterministic cleaning/mapping and model stages; deterministic steps do not require model calls. Distinguish proposed ontology/schema changes from accepted source edits and extraction outputs.

## Acceptance and tests

- In the UI, compose an RG modelling recipe and a different non-RG recipe with another stage/prompt combination; both use the same executor and storage contracts.
- Change one prompt section and one stage binding, inspect the resolved difference, run a small sample and replay the older attempt against its original frozen contract.
- Give a stage read/search access to corpus A only. Searches naming corpus B, malicious instructions in corpus A, stale permissions and redirected external URLs cannot obtain B or remote access.
- Revoke a grant during a running stage: its next dynamic source call fails, derived cache entries cannot bypass the revocation, and unpublished output cannot be published or resumed without explicit review under current grants. Existing protected audit is preserved.
- A source query produces an exact cited dataset manifest; later source corrections or connector refreshes do not alter the running attempt. Unicode offsets and structured-field references resolve to the selected revision.
- Cycles, missing stage outputs, unauthorized tools, unknown skill versions, incompatible schemas and budget overrun fail clearly without partially running paid stages.
- Cancellation, crash recovery, per-stage failure and ambiguous provider responses obey existing worker rules; no automatic duplicate billable runs.
- A historian can express intent, choose material/skills, adapt the recipe, inspect CQs and proposal evidence, correct it, and continue to the same checked extraction contract. Pipeline validity alone does not establish historical quality.

## Code and ownership boundaries

The prompt service owns stage order and immutable prompt content; the installed-recipe resolver owns executable stage-shape checks for both [annotation](../src/datamodel_workflow/generation/engine.py) and [modelling](../src/datamodel_workflow/generation/modelling.py). The [stage executor](../src/datamodel_workflow/generation/execution.py) continues to own provider calls and budgets. No separate pipeline store, scheduler or prompt order was added.

- [project configuration](../src/datamodel_workflow/projects/config.py), [workflow configuration](../src/datamodel_workflow/threads/config.py) and [WP16](Workpackage16.md): extend existing schemas rather than introduce competing configuration authorities.
- [prompts](../src/datamodel_workflow/generation/prompts.py) and [prompt routes](../src/datamodel_workflow/routes/prompts.py): versioned prompt selection and edits.
- [stage execution](../src/datamodel_workflow/generation/execution.py), [modelling](../src/datamodel_workflow/generation/modelling.py), [annotation engine](../src/datamodel_workflow/generation/engine.py): refactor supported compositions into the shared resolver/executor, keeping stage functions explicit.
- [request tools](../src/datamodel_workflow/generation/request_tools.py), [knowledge](../src/datamodel_workflow/knowledge), [WP7](Workpackage7.md): reuse search/ranking and exact-source access; enforce scope in the service, not just tool descriptions.
- [prepared attempts](../src/datamodel_workflow/threads/prepared.py), [worker](../src/datamodel_workflow/threads/worker.py), [carry-forward](../src/datamodel_workflow/threads/carry_forward.py): persist identities and active decisions once.
- [WP26](Workpackage26.md), [WP27](Workpackage27.md), [WP28](Workpackage28.md): corpus revisions, external I/O and reviewed mapping are distinct capabilities selected by the same pipeline.

## Review and sequencing

Johannes confirmed data/research-question agnosticism and in-app pipeline/prompt composition as core requirements on 2026-09-24. First agree the shared pipeline/source/tool-grant contracts; prove two different recipes before expanding the stage catalogue. File uploads and the first API/database connector are equally urgent parallel input lanes. No provider-specific pipeline, RG-only fork or unrestricted user-code runner is an acceptable shortcut.

## Design requirements


- **DRY and reuse:** one source of truth per concern; reuse project identities, thread review, the worker, GTA, the checker and export services. Remove superseded paths only after their callers migrate.
- **Industry-standard, maintainable design:** typed contracts, immutable revisions, bounded I/O, explicit failure and recovery semantics. Use proven libraries; add abstractions only for demonstrated consumers.
- **Hierarchical modularity:** pure transformations inside a small corpus boundary; connectors handle I/O, reviewers decide meaning, and generation consumes frozen inputs. Keep routes thin and functions explicitly named; avoid deeply nested orchestration.
- **Functional and configurable:** validate declarative recipes, deterministic outputs where possible, no executable user-supplied code. Aim below roughly 500 lines per cohesive file without needless fragmentation.
- **Separation of concerns:** source correction, ontology design, extraction and provider connections retain different authority. Reuse the current source viewer, diff/review components and inbox; keep UI copy brief.
- **Verification:** test isolation, stale revisions, replay, interruption, resource limits and the human workflow. Technical success never substitutes for historical judgement.

[Implementation map](ImplementationReview.md#implementation-order) / [Overall plan](refactor_plan.md)
