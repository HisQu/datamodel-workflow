# Workpackage29: In-app research pipelines, prompt sections and scoped skills

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): `PromptSet` v2 typed annotation/CQ/plan/model, independent TBox/ABox/SHACL, deterministic verification, cited AI assessment and durable human stage review run through the existing worker. The thread recipe editor, shared palette, connected overview, personal Git catalogue and resolved preview consume the same contracts. CQ-only, independent artifact, composed-model, reviewed-report, paused-stage, prompt/material/example, same-recipe CQ cohort, bounded scoped-search, both starter and accepted-model-example browser runs verify bounded saved recipes, scoped review and private history without paid calls. Named prompt blocks, ordered role messages, exact material references, accepted annotation/model research examples and managed-corpus search are implementation evidence for the thread path.
Continuation: [current ownership, evidence and next main-path priority](Workpackage26-29-Continuation.md); [local recipe review](workpackage29/LocalAcceptance.md) for the supported slice.
The [fictional benefice-petition example](workpackage29/BeneficePetitionPipelineExample.md) shows manual CQ consolidation and the runnable decomposed starter without treating new ontology concepts as automatic annotation labels.
[WP31](Workpackage31.md) records revision-bound decisions from saved initial intent
or existing CQ/plan artifacts in a private thread. Explicit selection supplies the
typed `prepared.cqs` input to a new attempt; earlier runs retain their original
questions. Broader source selection and optional CQ-Manager capture remain open.
The planned [WP30 CQ workspace and flow view](Workpackage30.md) presents and
edits this same recipe and versioned CQ contract after its executable bindings
are validated; it adds no second runtime or prompt store. Thread-level prompt
and context choices, rendered preview and saved-recipe browsing are WP29 work
now, not features deferred to the WP30 canvas.
Its dedicated Pipelines tab will replace the separate batch interface and provide
input/output and result-audit navigation. The thread already has a compact
relationship overview and reusable text blocks; full canvas authoring comes later. Continue
the immediate execution and integration work first.
Owner: DMW workflow configuration and tool authorization; GTA owns provider execution; Patrick owns the integrated UI.
Plan mapping: [configurable research pipelines](refactor_plan.md#37-configurable-research-pipelines-and-scoped-skills), sections 3.2, 6.1-6.3 and 7.5.
Dependencies: WP8/9/11 engine and prompt contracts, WP16 generic project/corpus boundary. WP26/27 supply source preparation and connector capabilities when a pipeline selects them. Do not wait for all connector types or provider installers to prove composition.

Researchers assemble and revise workflows inside DMW instead of asking developers to encode a new pipeline for each corpus or research question. NER and OPA become starter recipes assembled from reusable source, annotation, planning, model, context and validation stages with typed input/output bindings. RG is one configured use case. The current v2 subset proves annotation/CQ/plan/model, independent TBox/ABox/SHACL, deterministic ABox verification and cited AI assessment through the existing `run_stage`, preparation and worker path. Every stage must feed the selected terminal output. It does not yet cover the complete research-stage catalogue below.

The target installed catalogue includes CQ generation and revision; annotation; planning/reasoning ahead; TBox and ABox proposals either together or independently; SHACL proposals; human review; AI review; and output-specific deterministic verification. A stage may emit several named, typed artifacts so a CQ plan, model patch, example ABox and check report can be bound separately. Verification consumes the original artifact and produces a separate report; it never overwrites evidence. Human review is a durable worker pause with an explicit authorized decision, while AI review supplies an assessment and cannot grant acceptance or publication authority. The thread action supports a terminal model or independent CQ proposal; extraction and ontology publication require a model. Add each stage only with its real artifact schema, existing validator/review owner and tested consumer; keep named prompt sections, guidelines, examples, ontology and material references versioned and pinned.

## Legacy workflow replacement in threads

The independent `cq` stage now proposes plain-language questions through the same
executor, feedback and request budget. Its typed `cqs` output can feed a plan;
that plan must preserve the supplied questions exactly. The questions, unresolved
points and provider transcript are saved as their own stage artifact. The palette
uses a server-owned starter and connects the first inserted CQ step to the plan,
without replacing an existing CQ binding. Direct plan → model recipes still work.
The **Propose questions** starter also saves a question-only result through that
same worker. Its review receipt records the questions; it cannot authorize model
publication or extraction. A CQ step may revise selected questions while a plan
consumer preserves its supplied questions. Manual consolidation and query approval
retain their separate owners. Independent TBox/ABox and SHACL now use the same
worker and scoped artifact review. Deterministic verification saves a separate
report over exact bound parts; AI assessment cites the artifact and report it
inspected. Neither grants model acceptance or publication authority. Durable
Human review within a running recipe now uses `review_after`: the worker saves
exact completed stage checkpoints, pauses for an owner decision, and resumes the
same attempt from that prefix after restart. A gate decision is distinct from
the final model review and gives a partial stage no extraction or publication
authority. A [scripted browser trial](archive/RefactorLocalAcceptance-2026-09-30.md#paused-workflow-review-and-installed-source-absence-decisions) covered continuation and changes requested
without paid calls.

The [same-recipe cohort trial](archive/RefactorLocalAcceptance-2026-09-30.md#same-recipe-datamodel-cohort)
used the existing batch service to freeze one CQ-only attempt per fictional
Alice/Bob source from one selected recipe. A recipe change rejected the earlier
aggregate hash without creating children; a new preview committed two ordinary
owner-scoped child threads atomically. Each paused at its own `review_after`
gate, survived reload, continued without replaying its sibling and saved a
reviewed CQ draft. The second account could not read either private child;
2/2 scripted replies were consumed without paid calls. This proves the current
cohort software path, not historical CQ approval, extraction release or the
final Pipelines workspace.

Managed-source suggestions, the Sources workspace and the recipe message editor
use the same scoped, paginated record-ID prefix search and keyboard selection.
In a recipe message, `@` selects a current or historical published revision and
inserts its structured `material.<alias>` reference; the backend resolves it
again against the exact frozen source. Thread controls retain exact-ID lookup
for RG records not yet captured locally. Full-text corpus search is still open.

WP29 must make the useful NER and OPA user capabilities available through DMW
threads as an alternative for agreed historian capabilities. Historical display,
copy, review and merge callers have separate compatibility contracts; the retired
executors are not a second implementation path. Reuse behavior where it serves a
historian, not regest-specific prompt wording, MongoDB shapes, assistant-thread
lifecycle or output formats. The shared `PromptSet`,
prepared attempts, worker, GTA executor, accepted-example service, ontology
index and offline checker remain the single implementation path.

| Capability in NER/OPA | Current DMW thread path | Remaining WP29 work |
| --- | --- | --- |
| NER: source text, guidelines, exact allowed labels, accepted similar examples, span/label checks and corrective feedback | Annotation preparation, parser and validator implement these with frozen source, prompt, context and examples. The thread has bounded example/context choice and a resolved preview. | Prove accepted examples, span checks and correction with reviewed compatible Core labels/guidelines; adapt long-guideline reduction to another corpus if real token limits require it. |
| OPA: staged planning, model generation and correction | `PromptSet` v2 supports typed annotation/CQ/plan/model bindings and repeated stages such as plan → model → replan → model. The persistent thread editor can add, reorder and bind stages and select tools. | Verify provider execution, correction and review for composed stages across RG and another corpus. |
| OPA: relevant ontology, examples, full-versus-focused context, existing-term and interpretation choices, prompt/token preview | The thread offers bounded context choices and a source-resolved preview with its preparation hash, alongside the pinned snapshot, request tools and accepted examples. | Verify historian choices and preview-to-run parity across real examples and source changes; legacy OPA API switches do not establish replacement coverage. |
| OPA: TBox/ABox proposal and refinement | DMW model proposals also include CQs, SHACL requirements, SPARQL queries and exact assertion evidence, with explicit human review. | Prove a historian can revise the proposal and continue to checked extraction for RG and another corpus; retain CQ and SHACL meaning rather than copying the old TTL-only contract. |

The implemented slice is a persistent thread workflow panel for annotation and
modelling. It lists the installed and authorized saved recipes with owner,
task and exact revision; opens the selected recipe's editable stage messages;
lets the historian choose source-linked context and accepted-example use; and
previews messages with all available inputs resolved, explicit bindings for
outputs of stages yet to run, source revisions, example IDs and selection
reasons, knowledge index/closure identity, and estimated token use.
It is available before the Generate action and explains missing configuration
without hiding the editor. `RecipeControl` uses `/api/prompt-sets/preview` for
recipe validation; the separate authenticated thread preview resolves source
context and returns a prepared input hash. Validation is not a rendered preview.

The bounded `WorkflowContextChoice` and thread-scoped preview use the existing
annotation/modelling preparation path.
Choices may select a focused subset of the already pinned ontology index or
its full bounded context, accepted-example count/use up to installation limits,
and whether a supported optional annotation stage is used through a selected
recipe. The server intersects choices with project/corpus access, configured
snapshot/module ownership, accepted-example compatibility, installed tool
allowlists and budgets. It resolves current linked document revisions and the
effective intent through the same route helpers as Start/Run, then calls the
same preparation and rendering functions as execution. No arbitrary ontology
URL, free-form example ID, tool grant or client-supplied rendered prompt enters
the provider request. Preview returns the frozen prepared input hash; Run must
match that hash under the expected thread revision or reject a changed intent,
document, access decision, recipe or context and asks for a fresh preview.
Actual downstream messages resolve only after upstream outputs exist; record
their rendered bytes in the attempt. This prevents a displayed input preview
from silently diverging from the paid run.

Current boundary: [PromptSet](../src/datamodel_workflow/generation/prompts.py) remains the only ordered stage definition. Its v2 typed inputs and the [shared resolver/stage catalogue](../src/datamodel_workflow/generation/pipelines.py) validate supported annotation, CQ, plan, model, independent ontology-part and report bindings; [RecipeControl](../frontend/src/components/threads/RecipeControl.tsx) edits the same recipe before a run. The catalogue supplies installed types, ports and tools, while the [shared stage executor](../src/datamodel_workflow/generation/execution.py) and worker still own calls. V1 installed recipes remain readable; validation alone does not establish historical meaning.

Task-aware [prompt routes](../src/datamodel_workflow/routes/prompts.py) reuse the configured Git repository and personal namespace through the [prompt repository](../src/datamodel_workflow/generation/prompt_repository.py). Saving validates the recipe and uses blob compare-and-swap; both runtimes select an exact personal commit. Prepared attempts retain prompt bytes, source and hashes. The local `refactor/prompt-library` branch and both starter prompts are configured. Live Git save, catalogue reload and stale-blob conflict were verified for `research_workflow_review`; browser trials then saved and prepared both installed starters. The local Core snapshot now pins the five selected proof-of-concept labels and generated guidelines; NER preparation showed their exact IRIs and German headings. This proves technical preparation, not historian approval or NER/OPA replacement. See [local review steps](workpackage29/LocalAcceptance.md).

The current [role-message editor](../frontend/src/components/threads/RecipeMessagesEditor.tsx) edits and reorders saved stage messages, inserts one-level named text blocks and offers authorized `@` records through the shared [source suggestions](../frontend/src/components/source/SourceSuggestions.tsx) and exact [revision picker](../frontend/src/components/source/SourceRevisionPicker.tsx). The [prompt renderer](../src/datamodel_workflow/generation/prompts.py) validates escaped markers, typed bindings and bounded expansion; [preparation](../src/datamodel_workflow/runtime/inputs.py) resolves each `DocumentRef` through the installed corpus, and the worker checks current access before later provider and source-tool use. A selected model stage may also use installed bounded managed-corpus search; its query and exact ranked results remain in the stage transcript. Source text remains quoted evidence, without authority over tools, grants or validation.

The canonical `{examples:n}` marker can appear in a stage message or named block. The existing accepted-example selector uses exact corpus/snapshot eligibility, source text and accepted slot provenance; annotation output must pass the current allowed-label and layout validator before selection. Preparation freezes ordered selected examples, accepted revision identities, requested count, warnings and rendered messages. The bounded model-example producer now lets an owner explicitly share an exact reviewed, valid one-primary full-model result into the existing accepted slot. `{examples.annotation:N}` and `{examples.datamodel:N}` request distinct groups in the single NER & OPA starter; the model group renders only public plan explanation, TBox and ABox with exact accepted/source provenance. Current grants and visibility of frozen auxiliary evidence are checked again at Share, recovery, reuse and provider dispatch. The [fictional browser trial](archive/RefactorLocalAcceptance-2026-09-30.md#accepted-model-examples-in-one-ner-and-opa-starter) proved exact group binding and producer privacy; backend checks cover auxiliary evidence. This research-example Share does not approve model publication. CQ examples still need their own typed accepted producer; the editor alone does not create one.

Further stage kinds, arbitrary graph wiring and broader scoped skill/corpus grants remain pending. The typed annotation/CQ/plan/model subset, ontology artifacts, reports, saved-recipe browsing, resolved preview, durable stage review, CQ cohort and bounded managed-corpus search are delivered through existing thread, corpus and batch contracts. The [search browser trial](archive/RefactorLocalAcceptance-2026-09-30.md#scoped-managed-corpus-search) used 3/3 scripted replies, and [both starter runs](archive/RefactorLocalAcceptance-2026-09-30.md#pinned-ner-and-opa-and-decomposed-cq-and-shacl-starters) used 9/9 without paid calls. The pinned NER & OPA starter provides composition coverage for annotation, plan and full model instructions, including bounded accepted annotation/model examples. Acceptance criteria require semantic review across another corpus and historian quality; legacy dialog/executor retirement is tracked under WP15, with current gates in the completion plan. A second pipeline store or executor would outrun the executable registry.

## Implementation steps

1. Evolve the existing `PromptSet` into the versioned pipeline contract: named stages from the installed registry, typed input/output artifact bindings, dependencies, prompt-section references, validator policy, allowed tools and resource budgets. Keep one authority for stage order rather than adding a parallel `PipelineDefinition`. Extend its ordered dependencies to support reuse and branching where an actual workflow needs it. Reject cycles, missing inputs and incompatible types before save/run; do not invent a programming language or another scheduler.
2. Implement one resolver that turns project defaults, chosen pipeline revision and explicit user overrides into a frozen run contract. Record the effective pipeline/prompt/tool-permission hashes in the existing prepared run and attempt. Edits affect new attempts only. Existing annotation/modelling recipes become built-in configurations over these primitives as their replacements pass tests; never execute both recipes for one user action.
3. Offer stage selection, ordering, typed input binding and configuration through one searchable palette over existing stage, tool, material and prompt owners, with a compact relationship overview. Selecting a step opens useful starter text for free editing; users can inspect the resolved pipeline and run one stage or a small sample before a larger batch. Compatible runtime tools inherit authorized project defaults; show their catalogue once and step restrictions on demand. Attaching a tool or material reference grants no additional authority. Full node/edge authoring is deferred.
   WP30 will render the validated stages in the dedicated Pipelines tab after the
   immediate workpackages, with layout preferences kept
   outside the executable revision; a graph edit must serialize back to this
   same recipe and pass the same checks.
4. Reuse the prompt service to edit/rewrite and reorder named prompt sections with preview, immutable revisions and rollback. Make composition/override order explicit; show the exact effective prompt with source references before a run. User text cannot override code-enforced permissions or budgets. Do not duplicate prompt storage for each stage/provider.
   The current role-message editor saves through this service and displays exact Git revision, unsaved state, `@`-selected revision bindings and example marker count/placement. Resolve typed references into structured bindings before save/run; keep labels as display text only. Reuse the existing placeholder validation rather than introducing an executable template language.
5. Define a small skill manifest: human-readable purpose, installed tool IDs, input/output schemas, prompt guidance and requested capabilities. A skill is reusable guidance plus authorized functions, not uploaded executable code or implicit shell/MCP/network access. Bind its version to the prepared run; unsupported skills fail validation.
6. Stages inherit the pipeline's authorized corpora, collections/subsets, source representations and permitted operations, with explicit restrictions where needed. Do not require users to repeat the same grants for every stage. The backend intersects these grants with current user/project access at dispatch and every tool call. Revocation during a run stops subsequent dynamic reads and blocks publication or reuse of unpublished outputs that relied on inaccessible material until explicit review/resume under valid grants. Protected audit and frozen references remain available only under normal data-access policy. Search/retrieve tools accept scoped references, return exact revision/field/span citations, and cannot broaden their own scope through model arguments or a retrieved document.
7. Resolve dynamic material references through the same corpus service: explicit records or a declared query/filter. Freeze the resulting dataset manifest before interpretation; newly retrieved external material becomes a versioned input under WP27. Revoke access stops future reads/dispatch; already-created audit references remain protected under normal data access. Bound search results, bytes, calls, time and tokens; record why material was selected.
8. Reuse the existing GTA completion loop, worker lanes, retry/cancellation, validation, audit and acceptance. A pipeline may combine deterministic cleaning/mapping and model stages; deterministic steps do not require model calls. Distinguish proposed ontology/schema changes from accepted source edits and extraction outputs.

## Acceptance and tests

- In one thread, inspect installed and browsable saved annotation/modelling recipes, edit and select an exact revision, choose authorized context and accepted-example use, and inspect all available resolved stage inputs with explicit future-output bindings and exact source/ontology/example provenance before generation. Missing runtime configuration shows a reason while leaving recipe inspection available.
- In Pipelines, one keyboard-accessible palette adds and connects a starter stage from the server catalogue; selecting it opens an editable, reorderable text prompt. Authorized tools appear once by default, exceptions are inspectable, and no repeated all-tool lists appear on each step. Save/load through the existing recipe revision and replay an old run unchanged after editing the starter or its prompt.
- Preview and Run use one frozen preparation identity: the available rendered inputs, source revisions, examples, context and prompt revision shown before the run equal those persisted in its attempt. The first-stage messages match the preview byte for byte; later stage messages are recorded after their dependencies resolve. Changing a linked source, intent, recipe, scope or configuration invalidates that preview; replay uses the old frozen bytes. No provider call occurs during preview.
- Prove NER replacement with accepted examples, allowed labels, exact spans, feedback correction and a reviewable invalid draft. Prove OPA replacement with an annotation-to-plan-to-model recipe and a direct plan-to-model recipe, relevant/full bounded ontology context choices, iterative historian correction, and CQ/SHACL/evidence review leading into checked extraction. Run these through thread routes for RG and a non-RG corpus; do not call the legacy NER/OPA engines.
- In the UI, compose an RG modelling recipe and a different non-RG recipe with another stage/prompt combination; both use the same executor and storage contracts.
- Change one prompt section and one stage binding, inspect the resolved difference, run a small sample and replay the older attempt against its original frozen contract.
- Type `@` followed by a partial record ID, choose an authorized result by keyboard from the shared source lookup and inspect the exact resolved revision; `1/82` finds the canonical RG record while an external ID stays literal. Reject ambiguous/inaccessible references and stale autocomplete responses. Insert an `{examples:n}` marker directly or through a named block with explicit count and placement; reject incompatible/unknown accepted output, record ordered examples and why each was included, and replay the old rendered prompt after source, example or prompt edits.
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

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) / [Overall plan](refactor_plan.md)
