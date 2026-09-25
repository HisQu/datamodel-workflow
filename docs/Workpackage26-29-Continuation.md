# WP26–29 continuation handoff

Initial handoff at `1eabb7b` on `refactor/datamodel-workflow`, updated 2026-09-25 with the saved-draft extraction handoff, registered pilots and journalled import generations. This is a continuation record, not acceptance of all four workpackages. Detailed contracts remain in [WP26](Workpackage26.md), [WP27](Workpackage27.md), [WP28](Workpackage28.md), [WP29](Workpackage29.md), and the [whole-import design](workpackage27/WholeImportActivation.md).

[WP30](Workpackage30.md) is planned as the CQ workspace and flow-view continuation
over these owners. It is not a claim that visual composition or versioned CQ
editing is already delivered.

## Reuse the delivered boundaries

Before continuing, use the [current ownership contracts](ArchitectureAlignment.md#module-contracts-and-independent-use)
and [categorized tests](../tests/README.md). Shared RDF primitives now live outside
the checker; CQ catalogues have one codec; publication has its own package.
Dataset composition takes explicit validated resource limits. Extraction drafts
now use server-authorized selection, the existing thread worker and inbox review;
real pilot review and release remain open. Reuse these boundaries rather than rebuilding them in imports,
mapping or pipeline composition.

| Package | Existing owner and usable contract | Open boundary |
| --- | --- | --- |
| WP26 | [`CorpusRepository`](../src/datamodel_workflow/corpus/repository.py) owns immutable scoped text revisions, exact hashes, first-read RG capture, current heads, conflicts, idempotent manual saves, history and exact pinned reads. The [corpus routes](../src/datamodel_workflow/routes/corpus.py) and [source panel](../frontend/src/components/source/SourceRevisionPanel.tsx) expose correction, comparison and explicit next-attempt refresh. The shared [visibility fence](../src/datamodel_workflow/corpus/visibility.py) commits bootstrap/save publication with the scoped version. | Named/versioned lemma and segmentation derivatives, complete onboarding and legacy generation cutover. Earlier attempts and accepted evidence stay pinned; a changed source requires explicit refresh and revalidation. |
| WP27 | [`ImportService`](../src/datamodel_workflow/corpus/imports/service.py) stages bounded owner-scoped pages, seals ordered terminal generations and activates them by one source-pointer/receipt/version transaction. [`GenerationMembers`](../src/datamodel_workflow/corpus/generation_members.py) stores revision references only; the repository resolves current, pinned and historical evidence with legacy heads. The [parser](../src/datamodel_workflow/corpus/imports/inputs.py), [installed Mongo reader](../src/datamodel_workflow/corpus/imports/mongo_source.py) and [Sources workspace](../frontend/src/components/source/CorpusWorkspace.tsx) cover CSV/JSON/text and configured read-only Mongo pages. Raw page activation is rejected. Owner-scoped cursor pages expose generation review rows beyond the first 100, with stale-review fencing and historical receipt statuses. | The installed upload/page limits remain 4 MiB/500 records. Durable worker paging, explicit decisions for unresolved absent rows, connector administration and a dedicated read-only production credential remain open. See the [whole-import contract](workpackage27/WholeImportActivation.md). |
| WP28 | [WP28's mapping design](Workpackage28.md) assigns source-to-datamodel interpretation, deterministic cleaning/mapping, reviewed assertions and the CQ/SHACL integration gate to one mapping boundary. The shared [WP21 prospective dataset checker](workpackage21/Implementation.md) now previews additions/replacements/removals through the existing checker, binding exact supplied members and provenance. | Mapping recipes/execution and authoritative destination checks remain open. The draft endpoint has no persistence, acceptance or export authority. Raw import activation is source evidence, not semantic integration or SHACL approval. |
| WP29 | [`PromptSet`](../src/datamodel_workflow/generation/prompts.py) is the stage-order and prompt-content authority; the [installed resolver](../src/datamodel_workflow/generation/pipelines.py) validates supported annotation/plan/model recipes. The [prompt routes](../src/datamodel_workflow/routes/prompts.py) use the existing Git personal namespace and blob compare-and-swap; [RecipeControl](../frontend/src/components/threads/RecipeControl.tsx) edits/validates supported stage sections and dependencies and selects an exact commit for new attempts. The existing executor, worker and frozen attempt inputs remain authoritative. | General composition, deterministic stage catalogue, source-rendered preview, shared catalogue and per-stage corpus/tool/skill grants remain open. Personal saving needs an explicitly configured `workflow.prompt_write_branch` and live Git write verification; local setup currently validates without writing. |
| WP30 (planned) | [CQ codec](../src/datamodel_workflow/validation/catalogue.py), saved [modelling proposals](../src/datamodel_workflow/generation/stages/modelling.py), [PromptSet](../src/datamodel_workflow/generation/prompts.py), prepared attempts and batches already own the underlying identities and execution. | Automatically show questions and remove the dead legacy Load action; edit draft and released CQs through their versioned owners; render/save the same validated recipe as a typed flow view. Keep layout separate from executable revision and use the same one-record/accepted-batch paths. See [WP30](Workpackage30.md). |

Do not create another source-text store, prompt store, stage-order definition, scheduler, import-as-thread job, permission authority or CQ/SHACL checker. WP26 owns source revisions; WP27 owns retrieval/manifests and generation activation; WP28 owns interpretation and semantic integration; WP29 selects authorized capabilities through the existing generation boundary. Preserve exact source/prompt/ontology pins and protected audit history across new attempts, imports and recipe edits. MongoDB 5+ replica-set transactions are required for current corpus publication and version-bound reads, including whole-generation switching.
WP30 adds no execution owner: its graph serializes WP29's recipe, and its CQ
editor uses thread revisions or reviewed module Git changes. Separate software
readiness for a draft trial from historian CQ expectations and release approval.

## Evidence and next priority

Independent progress while the saved Core proposal is corrected and reviewed:
[WP16](workpackage16/Implementation.md) proves non-RG modelling/review and explicit
same-thread source refresh using the existing worker; [WP21/WP28](workpackage21/Implementation.md)
adds draft prospective-dataset checking without a second execution or storage path.
These use synthetic fixtures and do not satisfy the real-source publication gate.
The [WP21 implementation record](workpackage21/Implementation.md#verification-and-local-use)
records the newer full local verification and the draft-only API/browser checks.

At the earlier `1eabb7b` handoff, local verification covered **778 offline backend tests, 112 disposable-Mongo tests and 139 frontend tests**, plus pinned Python lint/strict typing, TypeScript 5.9.3 and the production frontend build; CI for that commit is green. Current combined verification on 2026-09-25 passed **911 offline backend tests, 143 disposable-Mongo integration tests and 177 frontend tests** after atomic batch creation, registered pilots and the generation page journal. The [WP27 local guide](workpackage27/LocalAcceptance.md) separates those automated results from the earlier browser evidence. Neither check establishes historian acceptance, model-output quality, production connector access, a full source-worker run or remote prompt writes. Subsequent bounded real-provider work belongs to the [WP11 execution note](workpackage11/RealCoreReview.md), not another import or prompt implementation.

The immediate path is a **software end-to-end trial using a saved Mode A draft** through candidate preview, one extraction attempt and a registered draft pilot, before extending the real ontology. Then finish **WP11/12 real source-to-model design acceptance**, including corrected source spans, declared proposal terms, historian-reviewed interpretation and publication of the model/shape/CQ bundle. The six-module Core baseline and local `coreApplied` correction are selected; the newer [resolver replay](workpackage4/README.md#linked-data-correction-and-core-review-candidate) clears inherited DOAP vocabulary failures. The trial does not bypass the later release gate. WP28 semantic mapping follows the pinned source and reviewed datamodel release contract. Do not mark WP26–29 complete from bounded slices.


The [WP20/21 implementation record](workpackage20/Implementation.md) covers the
supplied-reply fixture, server-prepared candidate and source selection, durable
draft worker and inbox correction/review. A saved Mode A draft is now selected
through that same path: the extraction thread persists the exact `model_draft`
reference (`model_thread_id`, `draft_item_id`, `draft_revision`); candidate GET
uses the query trio and extract/pilot POST carries the object. The server reloads
owner- and branch-scoped proposal bytes, with candidate-hash and thread-binding
checks. The inbox starts from the draft's saved source IDs and editable intent.
Configured-catalog extraction remains available. This trial grants draft authority
only; historical acceptance and extraction release remain separate gates.
WP26–29 reuse that worker and checker rather than implement another extraction loop.

Current implementation lanes (2026-09-25): WP27 has migrated repository reads and
activation to atomic whole-import generations, with current/pinned/history/manual-edit
regressions. Bounded generation review pagination and a replayable page journal
are implemented. The journal binds one ordered scan to its generation without a
growing manifest array or duplicated source text; durable worker paging and
removal decisions remain.
WP20/21 now registers immutable draft-pilot membership and projects the latest
matching attempt and exact review evidence through the existing extraction inbox.
Reuse that cohort and input-hash contract; it does not approve an extraction release.
WP17 now supports owner-scoped personal API connections through the existing
worker and profile, with discovery for the selected connection only. Usage and
routing policy remain open.
WP29's existing editor now composes the installed optional annotation stage before
modelling, with server validation and exact personal prompt revisions. Broader
skills, deterministic mapping and source-rendered preview remain open. These lanes
continue independently while the real Core proposal awaits content correction and
review; their in-progress code is not acceptance evidence.

WP18/19 now have owner-scoped pairing, profile status/revoke, server-fenced
dispatch, an outbound thin client and an official SDK adapter for stock local
Claude Code under integration test. The local client was paired online/ready;
the shared catalogue showed five exact SDK model IDs. A separate neutral Haiku
SDK call succeeded with zero tools/MCP and reported usage. A second neutral request
passed through the running website, paired client and remote adapter. No full DMW
modelling thread has yet called Claude. Product deployment terms, adversarial and OS
evidence, signed installers, guided sign-in and observed setup remain open. See
[WP18](Workpackage18.md) and [WP19](Workpackage19.md); neither is complete.
