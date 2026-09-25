# WP26–29 continuation handoff

Initial handoff at `1eabb7b` on `refactor/datamodel-workflow`, updated 2026-09-25 with registered extraction pilots and journalled import generations. This is a continuation record, not acceptance of all four workpackages. Detailed contracts remain in [WP26](Workpackage26.md), [WP27](Workpackage27.md), [WP28](Workpackage28.md), [WP29](Workpackage29.md), and the [whole-import design](workpackage27/WholeImportActivation.md).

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

Do not create another source-text store, prompt store, stage-order definition, scheduler, import-as-thread job, permission authority or CQ/SHACL checker. WP26 owns source revisions; WP27 owns retrieval/manifests and generation activation; WP28 owns interpretation and semantic integration; WP29 selects authorized capabilities through the existing generation boundary. Preserve exact source/prompt/ontology pins and protected audit history across new attempts, imports and recipe edits. MongoDB 5+ replica-set transactions are required for current corpus publication and version-bound reads, including whole-generation switching.

## Evidence and next priority

Independent progress while the saved Core proposal is corrected and reviewed:
[WP16](workpackage16/Implementation.md) proves non-RG modelling/review and explicit
same-thread source refresh using the existing worker; [WP21/WP28](workpackage21/Implementation.md)
adds draft prospective-dataset checking without a second execution or storage path.
These use synthetic fixtures and do not satisfy the real-source publication gate.
The [WP21 implementation record](workpackage21/Implementation.md#verification-and-local-use)
records the newer full local verification and the draft-only API/browser checks.

At the earlier `1eabb7b` handoff, local verification covered **778 offline backend tests, 112 disposable-Mongo tests and 139 frontend tests**, plus pinned Python lint/strict typing, TypeScript 5.9.3 and the production frontend build; CI for that commit is green. Current combined verification on 2026-09-25 passed **911 offline backend tests, 143 disposable-Mongo integration tests and 177 frontend tests** after atomic batch creation, registered pilots and the generation page journal. The [WP27 local guide](workpackage27/LocalAcceptance.md) separates those automated results from the earlier browser evidence. Neither check establishes historian acceptance, model-output quality, production connector access, a full source-worker run or remote prompt writes. Subsequent bounded real-provider work belongs to the [WP11 execution note](workpackage11/RealCoreReview.md), not another import or prompt implementation.

The main path follows the [methodological delivery order](ParallelImplementation.md#next-methodological-slices): finish **WP11/12 real source-to-model design acceptance**, including corrected source spans, declared proposal terms, historian-reviewed interpretation and publication of the model/shape/CQ bundle. The six-module Core baseline and local `coreApplied` correction are already selected; the newer [resolver replay](workpackage4/README.md#linked-data-correction-and-core-review-candidate) clears inherited DOAP vocabulary failures. The **WP20/21 server-authorized draft pilot and review UI** now reuse the same worker; real pilot review and release follow the corrected model. Johannes requested remaining engineering to proceed in parallel with continuing audits. The independent lanes below do not bypass that release gate. WP28 semantic mapping follows the pinned source and reviewed datamodel release contract. Do not mark WP26–29 complete from their bounded slices.


The [WP20/21 implementation record](workpackage20/Implementation.md) covers the
supplied-reply fixture, server-prepared candidate and source selection, durable
draft worker and inbox correction/review. Historical acceptance and extraction
release remain separate gates. WP26–29 reuse that worker and checker rather than
implement another extraction loop.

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
