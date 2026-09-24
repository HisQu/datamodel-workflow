# Architecture alignment: configurable research over versioned corpora

Decision date: 2026-09-24. This is the implementation traceability for the user's confirmed architecture, not a claim that every capability is delivered.

DMW is a research workbench: import/prepare material, compose a pipeline and prompt sections, grant scoped skills, generate CQs/proposals from intent, review meaning, and extract/integrate under a checked datamodel. RG is a configured adapter/recipe. Original sources, corrected representations, interpretation and accepted outputs have separate authority and immutable references.

## Backward audit and assigned refactoring

| Existing boundary | Keep and reuse | Refactoring required and owning package | Proof before removing old code |
|---|---|---|---|
| [Project config](../src/datamodel_workflow/projects/config.py), [source identities](../src/datamodel_workflow/text_references.py) (WP2) | Project/corpus/document/revision/hash, exact Unicode spans | WP16/26 now install RG and a versioned non-RG store with project/corpus read/edit policy. WP27 manifests must cite those same revisions rather than creating source-record storage. This is not full corpus onboarding; a project ID alone is not authorization. | Two corpora with identical local IDs and distinct permissions; edit/import/refresh use one corpus read API and cannot alter old evidence. |
| [Snapshot cache](../src/datamodel_workflow/datamodel_snapshots), [knowledge](../src/datamodel_workflow/knowledge) (WP4/7) | Content-addressed ontology/import identity and index | WP26/29: source representation, pipeline, prompt and tool-grant identities must participate in derived-cache identity; keep corpus caching distinct from ontology ownership. | Edited source/prompt or revoked grant cannot reuse an incompatible result. |
| [Corpus source boundary](../src/datamodel_workflow/projects/corpus_sources.py), [versioned store](../src/datamodel_workflow/corpus/repository.py) (WP16/26) | One batched service for selected sources, linked records and accepted-example eligibility; exact text hashes and pinned revisions | WP26 now persists scoped manual corrections, original/current pointers, history and read/edit policy; first RG reads capture the baseline. A configured non-RG versioned adapter can add records. WP27 still owns uploads/connectors and original input provenance; WP29 owns tool grants. Legacy generation remains on original `RG_raw` until its consumer migrates. | One read preserves selection order, old references remain exact, stale examples are excluded, conflicting edits are retained for review and a failed save cannot advance the head alone. Local browser/API checks passed; historian review and full cutover remain open. |
| [Prompt service](../src/datamodel_workflow/generation/prompts.py), [prompt routes](../src/datamodel_workflow/routes/prompts.py) (WP8) | Revision/hash, validated rendering, explicit personal overrides | WP29 now edits stage message sections and validates supported compositions in the existing generation panels. Annotation and modelling share exact personal-revision selection with task-specific configured repositories. PromptSet remains the only stage-order authority. Full source-rendered preview, broader composition and scoped skills remain pending. | Validate/save one section, bind the chosen commit to a new attempt and retain the old frozen attempt. Missing write configuration remains explicit. |
| [Annotation engine](../src/datamodel_workflow/generation/engine.py), [modelling](../src/datamodel_workflow/generation/modelling.py), [executor](../src/datamodel_workflow/generation/execution.py) (WP8/11) | Explicit stage functions and single GTA completion/retry/tool loop | WP29: lift supported fixed recipe sequencing into a typed pipeline resolver; make current annotation/plan/model recipes installed configurations. WP28 adds deterministic mapping as a stage, not another engine. | Two materially different user-composed recipes use the same worker/executor; invalid graphs fail before calls. |
| [Request tools](../src/datamodel_workflow/generation/request_tools.py), [modelling preparation](../src/datamodel_workflow/modelling_runtime.py) (WP11) | Closed tools and frozen selected-source context | WP27/29: corpus-scoped search/retrieval skill grants intersect actual access at every call; external I/O only through connector service. Revocation stops new reads and blocks unpublished output reuse/publication pending explicit review, while protected audit remains. Current selected sources do not imply access to a whole corpus. | Forged corpus IDs, prompt injection and revoked access cannot broaden search or cache reuse; each result cites its exact revision. |
| [Threads](../src/datamodel_workflow/threads), [batches](../src/datamodel_workflow/threads/batches.py) (WP5/9/13/14) | One audit, queue, owner scope, bounded worker and idempotent commands | WP16/29: typed supported task dispatch, frozen pipeline/source selection; no separate job system per corpus. Current batch annotation restriction is explicit and must not become a permanent design limit. | Browser close/restart/retry does not duplicate jobs; carry-forward retains selected decisions and exact sources, not implicit extra access. |
| [Checker](../src/datamodel_workflow/validation), [publisher](../src/datamodel_workflow/publishing.py) (WP10/12) | One CQ/SHACL authority and exact reviewed candidate; SHACL checks instance data, with named-class hierarchy only from the pinned schema | WP20/21/28 bind mapping/provenance and prospective integration dataset to the report; WP22 enforces its destination revision at promotion. Raw corpus activation is not semantic integration. | Ontology individuals cannot supply missing evidence or become unintended data targets; subclass requirements still apply; unsupported required shape execution fails. Record-only conformance cannot approve cross-record integration. |
| [Legacy routes](../src/datamodel_workflow/routes/ontology.py), [RG routes](../src/datamodel_workflow/routes/regests.py) (WP15) | Source viewer/auth and useful mature UI components | Remove old engine/transport only after named caller migration. Keep RG-specific behavior in its adapter; do not spread it into new core modules to preserve old wire shapes. | Final UI/CLI replacement and unfinished-work/rollback tests; no source data purge. |
| WP17-19/22/24 | Provider adapters, secrets, export, onboarding have separate owners | Corpus credentials and AI connections may share secret primitives but not authority or fallback. Onboarding consumes WP26-29; outbound export does not become an import path. | Changing a source or provider connection cannot silently change billed party, corpus access or publication destination. |

## Forward execution order

1. Finish and review WP12-14 engineering; perform safe WP15 deletions independently. Core is active locally for exploratory Mode A; official release review, real publication rehearsal and historian approval remain explicit gates.
2. In parallel, agree the minimal WP16/26 source/permission contract and WP29 pipeline/tool-grant contract. No generic engine rewrite before the two concrete recipes establish the required differences.
3. Build the versioned correction slice, then staff file upload and a first read-only API/database connector equally as WP27 lanes. Both share one import/revision contract and a typed import handler on the existing worker scheduling infrastructure.
4. Deliver the pipeline/prompt/skill editor with scoped material selection and two recipes. Integrate deterministic mapping plus ambiguous-case review in WP28, reusing WP20/21 release/extraction and WP22 export.
5. Provider setup (WP17-19) remains an independent lane once its dispatch/policy contract is fixed. A local subscription runner is not a prerequisite for source preparation or pipeline editing.

## Completion rule

The [2026-09-24 reuse audit](CleanupAudit-2026-09-24.md) records corrected duplicate
ownership and deliberately retained boundaries. Subsequent changes must name the
existing owner/callers before introducing another service, credential or check.
Annotation, modelling and thread-link preparation now consume the same
[workflow input boundary](../src/datamodel_workflow/workflow_inputs.py); neither
runtime imports the other to obtain source or example loading.

Each touched package needs a named current consumer, an explicitly owned contract and a behavior test. No RG-specific conditionals in generic stages, no competing source/prompt/pipeline stores, no user-defined executable plugins, no permission escalation through prompt text, and no duplicate provider loops. A file-size or line-count reduction alone is not acceptance. This audit records deferred refactoring honestly rather than claiming configuration agnosticism from renamed types.

## Resolver correction (2026-09-24)

The earlier Core audit confused missing dependency coverage with invalid terms.
WP4 now owns [bounded Linked Data resolution](Workpackage4.md#linked-data-resolution-and-ownership-amendment-2026-09-24)
and immutable read-only schema dependencies. WP10 owns offline checking and corpus
instance isolation. Runtime consumers reuse that manifest; they must never grant
external documents target-module ownership. Reaudit unchanged Core after these
software corrections, then propose only demonstrated source defects upstream.
