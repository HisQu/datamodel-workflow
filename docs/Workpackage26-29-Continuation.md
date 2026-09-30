# WP26–29 implementation evidence and continuation contracts

**Current execution:** the [completion plan](RefactorCompletionPlan.md) is the
single delivery-order and remaining-work ledger. The dated entries below preserve
implementation evidence and reusable contracts; they are not a current status
table and do not create separate active lanes.

### Exact recipe history discovery

Thread history recipe filters require repository, full commit SHA and path
together. They match original attempt pins: annotation/modelling prompts,
extraction prompts, and mapping recipes whose release preparation froze an
exact Git source. Current configuration and mutable work are not consulted.
Source-less older mapping attempts retain their recorded recipe hashes and
remain readable; a Git-pin filter cannot identify them and does not invent a
source retrospectively.

### Batch history metadata upgrade

Before enabling WP30 child-status/corpus history filters or parent batch usage
accounting on an existing database, run the explicit bounded parent-link upgrade.
New batches write each child's `batch_id` atomically with their manifest; old
attempts, prompts, outputs, decisions and timestamps are unchanged. Ordinary
history remains readable before the upgrade, but the new relationship filters
must not be treated as complete until every page has been applied.

Use the deployment's existing DMW runtime configuration and name its expected
database explicitly. First validate without writing:

```powershell
.venv_test/Scripts/python.exe scripts/migrate_batch_links.py --database dmw_refactor_wp2
```

Add `--apply` to write that page. If the receipt contains `next_after`, pass it as
`--after` on the next invocation, repeating until it is null. The page limit is
bounded by the existing history limit. Reruns are idempotent. Missing children,
owner/project/branch/lane mismatches and conflicting parent links stop the page
before writes; resolve those records explicitly rather than skipping them. The
database-name guard stops a mismatched configured target before connecting.

Initial handoff at `1eabb7b` on `refactor/datamodel-workflow`, updated 2026-09-28 with saved CQ decisions and explicit next-attempt binding. This is a continuation record, not acceptance of all four workpackages. Detailed contracts remain in [WP26](Workpackage26.md), [WP27](Workpackage27.md), [WP28](Workpackage28.md), [WP29](Workpackage29.md), and the [whole-import design](workpackage27/WholeImportActivation.md).

[WP30](Workpackage30.md) is planned as the CQ workspace and flow-view continuation
over these owners. Its dedicated Pipelines tab will supersede the separate batch
interface and expose input/output relationships and result audits. The thread now
has a connected overview and one shared palette alongside editable stage prompts;
reusable text-first prompt components, versioned CQ editing, full graph authoring
and batch-interface replacement remain open.

[WP31](Workpackage31.md) records manual CQ decisions over exact saved question
or plan stages and earlier decisions in the same private thread. It preserves
source/result wording, links, reason, actor and time through existing audit items.
A new attempt uses a result only after explicit selection and a saved recipe
binding to `prepared.cqs`; a consuming plan preserves those questions, while a
CQ stage explicitly proposes their revision.
The common worker outcome fix preserves completed responses when a concurrent
note or decision advances the revision. Saved initial-intent authoring and CQ-only
generation are browser verified; cross-thread sources and optional CQ-Manager
capture remain open. Use the
[local walkthrough](workpackage31/LocalAcceptance.md), not a new CQ store or runner.

The 2026-09-27 execution record added an independent proposed-CQ artifact and typed
plan input through the same executor. A plan consuming CQs must preserve their
exact content, while the original plan-first recipes remain valid. Source lookup
now shares scoped ID-prefix pagination between Sources and thread controls.
Exact-ID entry remains available for uncaptured RG records. These are software
capabilities. The manual decision slice records consolidation; `@` insertion
and semantic parity were separate acceptance questions. Live NER/OPA execution
retirement is recorded in [WP15](Workpackage15.md); consult the completion plan
for current acceptance status.

## Historical implementation evidence and reusable boundaries

The implementation descriptions and browser/test receipts below document
bounded slices at their recorded dates. They preserve contracts and evidence;
the completion plan remains the sole source for current status.

The 2026-09-28 implementation record covers independent ontology artifacts, offline ABox
verification and cited AI assessment through the same stage runner and checker.
Named source segmentation uses exact parent revisions and the existing corpus
visibility fence; paged summaries and immutable detail are separate reads.
Verification/assessment and segmentation passed the maintained browser trial;
reports and segments stayed distinct from model/publication authority. Reasoned
import absence decisions and human stage pause/resume have since passed separate
fictional browser trials. Semantic mapping and full workflow replacement remain
open; the completion plan remains the only scheduling authority.

Before continuing, use the [current ownership contracts](ArchitectureAlignment.md#module-contracts-and-independent-use)
and [categorized tests](../tests/README.md). Shared RDF primitives now live outside
the checker; CQ catalogues have one codec; publication has its own package.
Dataset composition takes explicit validated resource limits. Extraction drafts
now use server-authorized selection, the existing thread worker and inbox review;
real pilot review and release remain open. Reuse these boundaries rather than rebuilding them in imports,
mapping or pipeline composition.

| Package | Owner and usable contract in this snapshot | Boundary recorded then |
| --- | --- | --- |
| WP26 | [`CorpusRepository`](../src/datamodel_workflow/corpus/repository.py) owns immutable scoped text revisions, exact hashes, first-read RG capture, current heads, conflicts, idempotent manual saves, history and exact pinned reads. The [corpus routes](../src/datamodel_workflow/routes/corpus.py) and [source panel](../frontend/src/components/source/SourceRevisionPanel.tsx) expose correction, comparison and explicit next-attempt refresh. The shared [visibility fence](../src/datamodel_workflow/corpus/visibility.py) commits bootstrap/save publication with the scoped version. Named exact-line derivatives have reviewed recipe/version and parent references, paged history and immutable detail in Sources. | Linguistic lemma semantics, complete onboarding and legacy generation cutover remain open. Earlier attempts and accepted evidence stay pinned; a changed source makes old derivatives stale and requires explicit refresh/revalidation. RG lemma IDs and abbreviation fields are not an NLP lemmatization result. |
| WP27 | [`ImportService`](../src/datamodel_workflow/corpus/imports/service.py) stages bounded owner-scoped pages, seals ordered terminal generations and activates them by one source-pointer/receipt/version transaction. [`GenerationMembers`](../src/datamodel_workflow/corpus/generation_members.py) stores revision references only; the repository resolves current, pinned and historical evidence with legacy heads. The [parser](../src/datamodel_workflow/corpus/imports/inputs.py), [installed Mongo reader](../src/datamodel_workflow/corpus/imports/mongo_source.py) and [Sources workspace](../frontend/src/components/source/CorpusWorkspace.tsx) cover CSV/JSON/text and configured Mongo pages. [`ScanService`](../src/datamodel_workflow/corpus/imports/scan.py) and the shared [worker scheduler](../src/datamodel_workflow/runtime/work_scheduler.py) journal and resume bounded installed-source pages without a second job engine. Sealed installed scans require reasoned keep/exclude decisions for missing prior members; the [absence decision owner](../src/datamodel_workflow/corpus/imports/absence.py) pins reviewed current evidence in a chained audit and activation checks its digest and visibility version. Raw pages or running scans cannot activate. Owner-scoped cursor pages expose review rows beyond the first 100, with stale-review fencing and historical receipt statuses. | The installed upload/page limits remain 4 MiB/500 records. The scan observes successive pages, not an upstream transactional snapshot; stop prevents new claims but preserves in-flight staged evidence for replay. Connector administration policy, a dedicated read-only production credential, a full-source run and human historical review remain open. See the [whole-import contract](workpackage27/WholeImportActivation.md). |
| WP28 | [WP28's mapping design](Workpackage28.md) assigns source-to-datamodel interpretation, deterministic cleaning/mapping, reviewed assertions and the CQ/SHACL integration gate to one mapping boundary. The shared [WP21 prospective dataset checker](workpackage21/Implementation.md) now previews additions/replacements/removals through the existing checker, binding exact supplied members and provenance. | Mapping recipes/execution and authoritative destination checks remain open. The draft endpoint has no persistence, acceptance or export authority. Raw import activation is source evidence, not semantic integration or SHACL approval. |
| WP29 | [`PromptSet` v2](../src/datamodel_workflow/generation/prompts.py) and the [installed stage catalogue](../src/datamodel_workflow/generation/pipelines.py) support typed annotation/CQ/plan/model, independent TBox/ABox/SHACL and separate verification/assessment reports. [RecipeControl](../frontend/src/components/threads/RecipeControl.tsx) edits bindings and tools, browses owner-scoped Git recipes, and presents a shared palette and connected overview. The [checkpoint codec](../src/datamodel_workflow/generation/modelling_checkpoint.py) and [thread decision owner](../src/datamodel_workflow/threads/stage_review.py) now save exact completed stages, pause at `review_after` and resume the same attempt under its cumulative budget. CQ-only, ontology artifacts, composed model, reports and human gates were browser verified without paid calls. The local Core snapshot pins the [five-label proof of concept](workpackage29/CoreAnnotationLabelsCandidate.md) and generated guideline at DMW commit `dd2de105dfba6c5eeeb2e31e53a01848a961655a`; NER preview showed exact Core IRIs and German labels. | Scoped dynamic material requests, reusable prompt components and `@document` insertion, full NER/OPA replacement and historian-approved Core labels/guidelines remain open. Stage decisions and independent reports do not approve models or release extraction. |
| WP30 (planned) | [CQ codec](../src/datamodel_workflow/validation/catalogue.py), saved [modelling proposals](../src/datamodel_workflow/generation/stages/modelling.py), [PromptSet](../src/datamodel_workflow/generation/prompts.py), prepared attempts and batches already own the underlying identities and execution. The thread has a shared palette and connected overview; the legacy regest CQ display loads automatically. | Edit draft and released CQs through their versioned owners, add the dedicated Pipelines tab and eventually graph authoring for the same validated recipe. Keep layout separate from executable revision and use the same one-record/accepted-batch paths. See [WP30](Workpackage30.md). |

Do not create another source-text store, prompt store, stage-order definition, scheduler, import-as-thread job, permission authority or CQ/SHACL checker. WP26 owns source revisions; WP27 owns retrieval/manifests and generation activation; WP28 owns interpretation and semantic integration; WP29 selects authorized capabilities through the existing generation boundary. Preserve exact source/prompt/ontology pins and protected audit history across new attempts, imports and recipe edits. MongoDB 5+ replica-set transactions are required for current corpus publication and version-bound reads, including whole-generation switching.
WP30 adds no execution owner: its graph serializes WP29's recipe, and its CQ
editor uses thread revisions or reviewed module Git changes. Separate software
readiness for a draft trial from historian CQ expectations and release approval.
The [benefice-petition example](workpackage29/BeneficePetitionPipelineExample.md)
starts with manual CQ consolidation and source evidence before proposing any Core
term or annotation-label change. The linked source review now confirms CQ-Manager's
consolidation API and the export/history gaps. Confirm Daniel Motz's intended version
and address project-access checks before live integration; capture exact result and
discussion snapshots while the reviewed Git catalogue owns executable releases.
Its tailored plan → model recipe `benefice_petition_design_20260925` was saved
to personal Git at `c04eca775bcb5ae8a640f9a1ebbc8f3d760bd3a5` with the
installed `term_search` and `term_details` tools; this is a recipe artifact,
not a consolidated CQ decision or historical result.

## Recorded evidence and acceptance boundaries

Independent progress while the saved Core proposal is corrected and reviewed:
[WP16](workpackage16/Implementation.md) proves non-RG modelling/review and explicit
same-thread source refresh using the existing worker; [WP21/WP28](workpackage21/Implementation.md)
adds draft prospective-dataset checking without a second execution or storage path.
These use synthetic fixtures and do not satisfy the real-source publication gate.
The [WP21 implementation record](workpackage21/Implementation.md#verification-and-local-use)
records the newer full local verification and the draft-only API/browser checks.

An earlier combined verification on 2026-09-28 passed **1,026 offline backend tests, 206 disposable-Mongo tests and 262 frontend tests**, with two unconfigured Fuseki skips. Strict type checks, lint and the production build passed. The local browser saved and reloaded a CQ decision, preserved the old draft, saved an explicitly bound recipe and previewed the exact selected questions; its graph showed all three nodes and both connections. No generation requests were sent. See the [WP31 evidence and walkthrough](workpackage31/LocalAcceptance.md#evidence-and-remaining-acceptance) and the earlier [WP29 source-picker and workflow checks](workpackage29/LocalAcceptance.md#cq-first-and-source-lookup-verification-2026-09-27).

The latest clean full offline run had **1,107 passed**, with 242 integration tests
deselected. Full integration had **242 passed**, including Fuseki. Full frontend
had **305 passed**, followed by 45 focused presentation tests; TypeScript, lint
and the production build passed. The earlier [report and source browser trial](archive/RefactorLocalAcceptance-2026-09-30.md#offline-verification-cited-assessment-and-reviewed-source-segments)
used 9/9 scripted replies and no paid calls. The later [human-gate and absence browser trial](archive/RefactorLocalAcceptance-2026-09-30.md#paused-workflow-review-and-installed-source-absence-decisions) used
6/6 scripted replies and no paid calls; its fictional installed scan proved
reasoned keep/exclude decisions and a stale-preview rejection. Historian
quality and release remain separate.

The earlier live local import trial captured seven fictional records in three pages through HTTP and the background worker. All stayed invisible until explicit activation; replay preserved the receipt, source pins and corpus version. The [WP27 local guide](workpackage27/LocalAcceptance.md) separates that capture from the newer missing-row browser decision trial, a full original-Mongo scan and production credentials. Real-provider design work remains in the [WP11 execution note](workpackage11/RealCoreReview.md).

The selected six-module Core baseline and local `coreApplied` correction remain
the starting point; the [resolver replay](workpackage4/README.md#linked-data-correction-and-core-review-candidate)
clears inherited DOAP vocabulary failures. A software trial does not bypass real
source interpretation and release review. The completion plan separates D1's
repeatable draft journey from D4's historian-approved model/extraction release.
WP28 production semantic integration follows that release and destination contract.
Do not mark WP26–29 complete from bounded slices.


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

Delivered next software slice: WP21's reviewed extraction-to-modelling handoff.
A new datamodel discussion preserves the selected saved extraction attempt,
reviewer reason, exact source revision, draft, candidate and input identities.
Retries resolve to the same thread without a provider call or changing the
extraction history. Existing
datamodel-to-datamodel continuation now shares its recovery lifecycle with this
[new-discussion handoff](workpackage21/Implementation.md#return-extraction-evidence-to-model-design).
The current extraction draft can supply one verified source passage and a reviewer
reason; exact attempt/candidate/check references survive compaction and the next
Mode A preparation. Existing-discussion linking and the real historian-reviewed
correction/release decision remain open. Do not add a second handoff engine.
This can be exercised on fictional evidence before a real model release.

The local browser created a discussion
from the labelled fictional extraction trial, reloaded it and returned to the exact
source draft; only the handoff command was sent, with no generation call.
The [WP29 capability contract](Workpackage29.md) describes continued proof of
annotation/CQ/plan/model, independent artifact and report composition, durable
human pause/resume, scoped material requests and reviewed runs through the same
worker. Live legacy executors are retired; the completion plan owns current
semantic-parity and remaining acceptance status.
The shared managed-record picker is implemented; textual `@document` insertion
remains planned. Exact-ID fallback resolves uncaptured RG records, including
`1/82` as `10100082`, through the existing source loader. The thread graph
overview and palette are delivered; full graph authoring remains last.

Recorded implementation state (2026-09-25): WP27 has migrated repository reads and
activation to atomic whole-import generations, with current/pinned/history/manual-edit
regressions. Bounded generation review pagination, a replayable page journal and
worker-driven installed-Mongo scans are implemented and tested with disposable
Mongo. The shared worker alternates thread and import claims under one concurrency
ceiling. The scan binds successive observed pages to one generation without a
growing manifest array or duplicated source text. A full live source scan,
dedicated read-only credentials and human historical review remain open. Reasoned
keep/exclude decisions over fictional missing scan members passed the maintained
browser trial; they do not establish an upstream snapshot or historical deletion
policy for the original corpus.
The WP20/21 implementation record documents immutable draft-pilot membership and projects the latest
matching attempt and exact review evidence through the existing extraction inbox.
Reuse that cohort and input-hash contract; it does not approve an extraction release.
The WP17 implementation record documents owner-scoped personal API connections through the existing
worker and profile, with discovery for the selected connection only. Usage and
routing policy remain open.
WP29 implementation evidence includes saving and browsing personal recipes on the configured Git branch and
composes typed annotation/CQ/plan/model, independent ontology parts and report
stages. The earlier four-stage RG preview and stale-hash rejection were technical
preparation; the later independent-artifact and reviewed-report browser trials
prove bounded execution without historian approval. The selected Core guidelines
are technically usable but await historian review. Further stage types, skills,
scoped material requests and deterministic mapping remain open while the real
Core proposal awaits content correction and review.

The recorded WP18/19 trial covers owner-scoped pairing, profile status/revoke, server-fenced
dispatch, an outbound thin client and an official SDK adapter for stock local
Claude Code under integration test. The local client was paired online/ready;
the shared catalogue showed five exact SDK model IDs. A separate neutral Haiku
SDK call succeeded with zero tools/MCP and reported usage. A second neutral request
passed through the running website, paired client and remote adapter. One later
local Haiku extraction attempt traversed the DMW HTTP, worker and gateway path
against a fictional source and fixture-seeded modelling draft. Its persisted
draft failed `invalid_json` and needs input; a parser correction passed an offline
replay of the exact frozen response without another paid call or changing that
history. This was a technical draft trial, not review or release. No full DMW
modelling thread has yet called Claude. Product deployment terms, adversarial and OS
evidence, signed installers, guided sign-in and observed setup remain open. See
[WP18](Workpackage18.md) and [WP19](Workpackage19.md); neither is complete.
