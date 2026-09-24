# Local recipe review

Current combined verification, ownership and next priority: [WP26–29 continuation handoff](../Workpackage26-29-Continuation.md).

This WP29 slice uses the existing generation panels, Git prompt revisions and
worker. It adds no provider or prompt store. Core is ready locally for model
design; annotation remains unavailable until its separate guidelines and prompt
are configured.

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
