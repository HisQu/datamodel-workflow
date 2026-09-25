# WP26–29 continuation handoff

Initial handoff at `1eabb7b` on `refactor/datamodel-workflow`, updated 2026-09-24 with the independent WP16/WP21 checking slice. This is a continuation record, not acceptance of all four workpackages. Detailed contracts remain in [WP26](Workpackage26.md), [WP27](Workpackage27.md), [WP28](Workpackage28.md), [WP29](Workpackage29.md), and the [whole-import design](workpackage27/WholeImportActivation.md).

## Reuse the delivered boundaries

Before continuing, use the [current ownership contracts](ArchitectureAlignment.md#module-contracts-and-independent-use)
and [categorized tests](../tests/README.md). Shared RDF primitives now live outside
the checker; CQ catalogues have one codec; publication has its own package.
Dataset composition takes explicit validated resource limits. Extraction drafts
can use the existing thread worker internally; server activation and real pilot
review remain open. Reuse these boundaries rather than rebuilding them in imports,
mapping or pipeline composition.

| Package | Existing owner and usable contract | Open boundary |
| --- | --- | --- |
| WP26 | [`CorpusRepository`](../src/datamodel_workflow/corpus/repository.py) owns immutable scoped text revisions, exact hashes, first-read RG capture, current heads, conflicts, idempotent manual saves, history and exact pinned reads. The [corpus routes](../src/datamodel_workflow/routes/corpus.py) and [source panel](../frontend/src/components/source/SourceRevisionPanel.tsx) expose correction, comparison and explicit next-attempt refresh. The shared [visibility fence](../src/datamodel_workflow/corpus/visibility.py) commits bootstrap/save publication with the scoped version. | Named/versioned lemma and segmentation derivatives, complete onboarding and legacy generation cutover. Earlier attempts and accepted evidence stay pinned; a changed source requires explicit refresh and revalidation. |
| WP27 | [`ImportService`](../src/datamodel_workflow/corpus/import_service.py) stages owner-scoped manifests with original bytes and provenance, previews three-way conflicts, and activates a reviewed bounded set through the WP26 revision store and one transaction/receipt. The [parser](../src/datamodel_workflow/corpus/import_inputs.py), [installed Mongo reader](../src/datamodel_workflow/corpus/mongo_source.py), and [Sources workspace](../frontend/src/components/source/CorpusWorkspace.tsx) cover CSV/JSON/text and a configured read-only Mongo sample. Reviews and listing cursors bind the shared visibility version. | 4 MiB/500-record operations only. Whole-generation membership/pointer switching, durable worker paging, complete refresh/removal handling, connector administration and a dedicated read-only production credential remain open. Follow the [whole-import contract](workpackage27/WholeImportActivation.md); repeatedly activating bounded pages would publish an incomplete corpus. |
| WP28 | [WP28's mapping design](Workpackage28.md) assigns source-to-datamodel interpretation, deterministic cleaning/mapping, reviewed assertions and the CQ/SHACL integration gate to one mapping boundary. The shared [WP21 prospective dataset checker](workpackage21/Implementation.md) now previews additions/replacements/removals through the existing checker, binding exact supplied members and provenance. | Mapping recipes/execution and authoritative destination checks remain open. The draft endpoint has no persistence, acceptance or export authority. Raw import activation is source evidence, not semantic integration or SHACL approval. |
| WP29 | [`PromptSet`](../src/datamodel_workflow/generation/prompts.py) is the stage-order and prompt-content authority; the [installed resolver](../src/datamodel_workflow/generation/pipelines.py) validates supported annotation/plan/model recipes. The [prompt routes](../src/datamodel_workflow/routes/prompts.py) use the existing Git personal namespace and blob compare-and-swap; [RecipeControl](../frontend/src/components/threads/RecipeControl.tsx) edits/validates supported stage sections and dependencies and selects an exact commit for new attempts. The existing executor, worker and frozen attempt inputs remain authoritative. | General composition, deterministic stage catalogue, source-rendered preview, shared catalogue and per-stage corpus/tool/skill grants remain open. Personal saving needs an explicitly configured `workflow.prompt_write_branch` and live Git write verification; local setup currently validates without writing. |

Do not create another source-text store, prompt store, stage-order definition, scheduler, import-as-thread job, permission authority or CQ/SHACL checker. WP26 owns source revisions; WP27 owns retrieval/manifests; WP28 owns interpretation and semantic integration; WP29 selects authorized capabilities through the existing generation boundary. Preserve exact source/prompt/ontology pins and protected audit history across new attempts, imports and recipe edits. MongoDB 5+ replica-set transactions are required for current corpus publication and version-bound reads; the shared fence does not yet implement whole-generation switching.

## Evidence and next priority

Independent progress while the saved Core proposal is corrected and reviewed:
[WP16](workpackage16/Implementation.md) proves non-RG modelling/review and explicit
same-thread source refresh using the existing worker; [WP21/WP28](workpackage21/Implementation.md)
adds draft prospective-dataset checking without a second execution or storage path.
These use synthetic fixtures and do not satisfy the real-source publication gate.
The [WP21 implementation record](workpackage21/Implementation.md#verification-and-local-use)
records the newer full local verification and the draft-only API/browser checks.

At this handoff, local verification covered **778 offline backend tests, 112 disposable-Mongo tests and 139 frontend tests** (Mongo: full 111-test suite plus the final added case), plus pinned Python lint/strict typing, TypeScript 5.9.3 and the production frontend build. CI for `1eabb7b` is green. The [cleanup audit](CleanupAudit-2026-09-24.md#shared-corpus-visibility-and-stale-page-recovery) and [WP27](workpackage27/LocalAcceptance.md) / [WP29](workpackage29/LocalAcceptance.md) local guides retain the detailed browser/API evidence and limits. These checks do not establish historian acceptance, model-output quality, production connector access or remote prompt writes. Subsequent bounded real-provider work belongs to the [WP11 execution note](workpackage11/RealCoreReview.md), not another import or prompt implementation.

The main path is the [methodological delivery order](ParallelImplementation.md#next-methodological-slices): finish **WP11/12 real source-to-model design acceptance**, including corrected source spans, declared proposal terms, historian-reviewed interpretation and publication of the model/shape/CQ bundle. The six-module Core baseline and local `coreApplied` correction are already selected; a newer local [resolver replay](workpackage4/README.md#linked-data-correction-and-core-review-candidate) clears the inherited DOAP vocabulary failure. Then reuse the **WP20 immutable draft candidate and internal worker** for the **WP21 bounded, server-authorized pilot**, review it and decide on release. Extend WP27 whole-source imports or WP29 general composition only when that path needs them; neither is the default next slice. WP28 semantic mapping follows the pinned source and reviewed datamodel release contract. Do not mark WP26–29 complete from their bounded slices.


The [WP20/21 implementation record](workpackage20/Implementation.md) covers the
supplied-reply fixture and the internal durable draft worker. Neither grants
server-side pilot selection, historical acceptance or extraction release. WP26–29
reuse that worker and checker rather than implement another extraction loop.
