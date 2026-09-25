# Local recipe review and replacement acceptance

Current combined verification, ownership and next priority: [WP26–29 continuation handoff](../Workpackage26-29-Continuation.md).

This WP29 slice uses the existing thread panels, Git prompt revisions and
worker. It adds no provider or prompt store. Core is ready locally for model
design. The annotation starter prompt and the five-label [Core proof of concept](CoreAnnotationLabelsCandidate.md) are pinned in the local snapshot at DMW commit `dd2de105dfba6c5eeeb2e31e53a01848a961655a`; the selected list and generated guidelines are usable for local technical trials but await historian approval. The steps below verify the installed slice only. They do not
sign off replacement of the NER and OPA repository workflows.

1. Open the [local composed-recipe review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_pipeline_composition_review_20260925).
2. Open **Workflow and prompts** in the thread before **Generate datamodel proposal**. Inspect the installed recipe, or select `research_workflow_review` under **Browse saved recipes** and choose **Load saved**.
3. Open a stage to inspect its prompt sections. Choose **Customize copy** and
   change a section. The generation button must stay disabled while edits are
   unsaved.
4. Choose **Validate recipe**. A valid result checks structure, required source
   markers and dependencies. It makes no model call and does not establish
   historical correctness. Removing `{intent}` from a required stage must fail.
5. Use the shared palette and connected overview to add/reorder supported stages,
   inspect node/edge bindings, choose tools and validate a plan → model → replan →
   model recipe. Only annotation/plan/model stage kinds are installed. Removing a
   referenced stage must fail validation until its bindings are corrected.
6. Choose **Use installed recipe** to discard the draft and restore the original
   generation selection. Closing the editor alone must not discard edits or
   silently run the old recipe.

The local installation now sets `workflow.prompt_write_branch` to the existing
`refactor/prompt-library` branch in the configured prompt repository and uses the
existing GitHub App. This is a Git write destination, not local-only storage;
no new credential or prompt database is introduced. A live personal save/reload,
catalogue lookup and stale-blob conflict succeeded for `research_workflow_review`
at commit `1338b7517bc52c5325189ef12353cc7b98685741`; see the ignored
[local evidence](../../.local/workflow-live-evidence.json). This verifies Git
recipe storage, not annotation guideline compatibility or research quality.

The complete local checks passed 1,011 offline backend tests and 195
disposable-Mongo tests (two unconfigured Fuseki skips); 30 focused
dependency/script/strict-policy tests passed afterward. The frontend passed 241
tests, TypeScript and a production build. Browser trials opened **NER & OPA** and
**CQ & SHACL**, showed their actual nodes and typed edges, renamed a stage without
losing focus, validated and saved each recipe to personal Git, and obtained real
prepared previews without paid provider calls. The NER preview included the
selected Core IRIs and German label headings. These trials establish technical
preparation, not domain approval or generated-result quality.

Save a named copy and verify that its selected revision appears in the catalogue.
Reload it by selection before editing again. Concurrent
edits must produce a reload conflict rather than overwrite another save. Each new
attempt uses the selected exact commit; older attempts retain their frozen bytes.
Saving or validating a recipe does not start generation.
The verified account contains `core_ner_opa_review_20260925` and
`core_cq_design_review_20260925`. The [benefice-petition example](BeneficePetitionPipelineExample.md)
also has a tailored saved plan → model recipe, `benefice_petition_design_20260925`
at Git commit `c04eca775bcb5ae8a640f9a1ebbc8f3d760bd3a5`, using the installed
`term_search` and `term_details` tools. Manual CQ consolidation still precedes
that run; the recipe has no human-pause stage or team approval.

The automated tests cover task-specific repository selection, authentication,
owner-scoped saving, invalid compositions, stale Git blobs, exact run selection,
and browser component request races. The local trial also prepared the four-stage
RG recipe and rejected a mismatched preview hash with HTTP 409 before enqueue or
provider calls. A completed paid run and historian assessment remain separate checks.

## Pending thread-path acceptance

The following checks are required before calling the old NER and OPA workflows
replaced. Keep them pending until implementation and local evidence are complete;
recipe validation and the resolved preview are distinct operations.

1. Open an annotation or modelling thread before selecting Generate. Browse
   authorized saved recipes by task, owner and exact revision, inspect/edit each
   stage's messages and input bindings, and select a revision without typing a
   remembered recipe ID. An unavailable provider, prompt or Core configuration
   shows a clear reason while the workflow editor remains inspectable.
2. Choose linked source material, focused or full bounded pinned ontology
   context, and accepted-example use/count in the thread. Preview stage messages
   with available inputs resolved and future stage outputs explicitly bound,
   plus exact document and ontology revisions, selected
   example IDs and compatibility/selection reasons, and estimated tokens. The
   preview makes no provider call and displays a hash of the resolved prepared
   input. Changing source, intent, recipe, context or
   access invalidates it. A run uses the same frozen prepared identity or asks
   for a new preview; its first-stage messages reproduce the displayed bytes.
   Later stage messages are recorded after their upstream outputs resolve.
3. Run annotation with a configured guideline label set and compatible accepted
   examples. Verify exact label/span validation, bounded corrective feedback,
   and a preserved invalid draft for human review. Exercise both an RG regest
   and a non-RG document through DMW thread routes, without a call to NER.
4. Run both direct plan-to-model and annotation-to-plan-to-model recipes through
   DMW threads. Review source-grounded CQs, TBox/ABox, SHACL data requirements,
   query proposals, exact evidence spans and unresolved interpretation; request
   a correction and continue a reviewed proposal into checked extraction.
   Exercise RG and a non-RG corpus without a call to OPA. Proposed questions
   and constraints gain no authority until human review.
5. Reject a foreign-project document, mismatched snapshot/example revision,
   inaccessible source, unsupported tool/context selection and token overrun
   before paid execution. Revoke access after preview and verify that Run cannot
   consume a stale preview. Replay an older attempt from its frozen inputs after
   the prompt, examples and source records change.

Implement these with typed `PromptSet` stage ports and the existing `run_stage`,
preparation, accepted-example selector, bounded knowledge index and worker. NER
and OPA are reusable starter compositions, not fixed repository wrappers. Retire
legacy consumers only after replacement acceptance. The shared palette and
connected overview are delivered; the current per-stage forms remain interim
until reusable text-first prompt components and `@document` autocomplete arrive.
Full graph authoring remains the final
interface slice; see [WP29](../Workpackage29.md) and [WP30](../Workpackage30.md).
