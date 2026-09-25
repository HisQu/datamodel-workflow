# Local recipe review and replacement acceptance

Current combined verification, ownership and next priority: [WP26–29 continuation handoff](../Workpackage26-29-Continuation.md).

This WP29 slice uses the existing generation panels, Git prompt revisions and
worker. It adds no provider or prompt store. Core is ready locally for model
design; annotation remains unavailable until its separate guidelines and prompt
are configured. The steps below verify the installed slice only. They do not
sign off replacement of the NER and OPA repository workflows.

1. Open the [local Core review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_core_activation_review).
2. Open **Generate datamodel proposal**, then **Recipe and prompts**.
3. Open a stage to inspect its prompt sections. Choose **Customize copy** and
   change a section. The generation button must stay disabled while edits are
   unsaved.
4. Choose **Validate recipe**. A valid result checks structure, required source
   markers and dependencies. It makes no model call and does not establish
   historical correctness. Removing `{intent}` from a required stage must fail.
5. Optionally add a model stage, edit its prompt and dependencies, then validate.
   Only the installed annotation/plan/model contracts are supported. Removing a
   referenced stage must fail validation until its references are corrected.
6. Choose **Use installed recipe** to discard the draft and restore the original
   generation selection. Closing the editor alone must not discard edits or
   silently run the old recipe.

Personal saving is deliberately unset in the local configuration. Editing and
validation work; **Save and use revision** remains disabled with a short reason.
To enable saving later, an installation administrator sets the existing
`workflow.prompt_write_branch` to a real branch in each task's configured prompt
repository and ensures the existing GitHub App can write there. This is an actual
Git write destination, not local-only storage. No additional credential or prompt
database is introduced. Restart the local backend/worker after configuration changes.

With writing configured, save a named copy and verify that its selected revision
is visible. Reload it by its saved recipe ID before editing again. Concurrent
edits must produce a reload conflict rather than overwrite another save. Each new
attempt uses the selected exact commit; older attempts retain their frozen bytes.
Saving or validating a recipe does not start generation.

The automated tests cover task-specific repository selection, authentication,
owner-scoped saving, invalid compositions, stale Git blobs, exact run selection,
and browser component request races. A browser run against the local service
checks inspection/edit/validation/reset without paid generation or remote Git
writes. Live personal saving and a historian's assessment remain separate checks.

## Pending thread-path acceptance

The following checks are required before calling the old NER and OPA workflows
replaced. Keep them pending until there is implementation and local evidence;
the current recipe validation endpoint checks YAML and stage bindings only.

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
   preview makes no provider call. Changing source, intent, recipe, context or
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

Implement these with the existing `PromptSet` registry, preparation functions,
accepted-example selector, bounded knowledge index and worker. Do not create a
second workflow engine or make the future WP30 canvas a prerequisite.
