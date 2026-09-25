# Local review: source-led modelling, continuation and checked publication

Updated 2026-09-25 for the existing refactor PR. Use
`C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow-refactor`, branch
`refactor/datamodel-workflow`. The original checkout remains separate.

UI: [localhost:3012](http://127.0.0.1:3012/app?view=threads).
API: [localhost:8012/docs](http://127.0.0.1:8012/docs).
Mongo: `127.0.0.1:27027/dmw_refactor_wp2`. Corpus and thread writes use this isolated
local database. Ontology publication and personal-prompt saving have separate,
explicit Git destinations; both remain unset locally.

## Three useful checks for Johannes

The first **real-source** conversation is now available in the
[Core/RG review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_core_rg_mainpath_20260924).
It contains two model-generated CQ proposals, the first failed response and a saved
correction with a populated draft. It still has validation errors and cannot be
marked reviewed. Read the request, questions and the linked original record; assess
whether the questions fit the research intent and whether abbreviations/uncertainty
are treated appropriately. Do not use this draft as an accepted historical model.
The [execution note](workpackage11/RealCoreReview.md) separates model errors, checker
findings and remaining acceptance work. Opening/reloading it makes no model call.

Sign in as `wp3-reviewer` with the local password in `.local/wp3/login.json`.
The `wp2-reader` account remains read-only. Johannes represents both operator and
historian; machinery tests do not approve historical meaning.

1. Open the [synthetic two-source conversation](http://127.0.0.1:3012/app?view=threads&thread=thread_wp11_synthetic_review_20260924).
   Read both assistant replies, the proposed question and the saved correction.
   Reload and open a cited source: history should persist and the Sources view
   should open the exact document ID. These are invented records and mock replies, clearly labelled.
2. Open **Context for the next attempt**, then **Preview context**. Check whether the original
   intent, active corrections, pending notes and reviewed proposal are distinguished
   clearly. **Save context snapshot** preserves the audit. **Continue in new thread**
   starts another conversation with those decisions; **Open previous conversation**
   takes you back to its full history. Neither operation generates or publishes.
3. Open [Threads](http://127.0.0.1:3012/app?view=threads), switch between linked records
   and conversations, and check whether the active work is obvious. Batch status
   should remain compact. The delivered batch supports annotation jobs; it is not
   yet the complete reviewed extraction workflow.

Focus feedback on whether evidence, pending instructions and review decisions are
clear, and whether continuation preserves what matters. No immediate domain sign-off
is needed to continue engineering. The real-source comparison remains a release gate.

The latest slice adds registered draft-pilot progress and replaces partial batch
scheduling with atomic creation. Local annotation batches need a pinned annotation
prompt and compatible pinned label guidelines; extraction reports the missing configured
Core candidate and extraction prompt. These messages are expected until those
inputs are selected. Automated tests cover the machinery; do not interpret them
as a completed real Core pilot. The new pilot panel still needs a visual review.

## Independent checks while Core vocabulary review is pending

An invalid model draft now offers **Request changes**. It cannot be marked reviewed.
After that decision, **Manage linked records → Use current source versions** can
refresh the same thread for its next attempt. A reviewed draft can likewise be
continued and then refreshed. Earlier attempts still cite their original source
revisions. Try this on a synthetic thread; keep the saved real Core example intact
until its interpretation is reviewed.

The second-project automated proof uses a non-RG corpus with nonnumeric IDs and
the existing worker/review path; see [WP16](workpackage16/Implementation.md).
For the new combined-data check, run from the refactor repository:

```powershell
.venv/Scripts/python.exe scripts/verify_workflow_local.py
```

The script sends fictional records through the local API: individually they pass,
together they fail a declared SHACL rule, and a removal preview resolves the
conflict. It also checks replay and stale member identities. No provider calls,
data writes or approvals occur. This is an API prerequisite, not the finished
extraction UI; [WP21's record](workpackage21/Implementation.md) states the limits.

## Edit and validate a modelling recipe

Open the [Core review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_core_activation_review),
then **Generate datamodel proposal → Recipe and prompts → Customize copy**.
Edit a prompt section or add a supported model stage, then **Validate recipe**.
Unsaved changes block generation. **Use installed recipe** restores the configured
selection. Validation is free of model calls; personal saving needs an explicit
Git write branch and is disabled locally. See [the short WP29 guide](workpackage29/LocalAcceptance.md).

## Source correction review on the seeded synthetic record

For the new upload and original-Mongo preview flow, use the
[WP27 guide and fictional example](workpackage27/LocalAcceptance.md).
**Sources** reuses the source revision editor and record threads; imported IDs
do not have to follow RG's numbering conventions. Import activation saves source
evidence only, before the separate ontology mapping and SHACL integration gate.
If sources change between pages, **Refresh list** restarts the list and preserves
the open record. An import preview also needs review again after a corpus change.
The local Mongo replica set already meets this publication requirement.

At [local app port 3012](http://127.0.0.1:3012/app), sign in as `wp3-reviewer`
and open Regest `99992601` in the existing record viewer. The new **Source
revisions** panel shows its captured original and current revision. The synthetic
`Petcr` → `Peter` correction is already saved. Compare those versions first; for
your own save, choose another obvious fictional typo, enter a reason and preview
the diff before saving.
Reload and compare the current text with the original revision: both exact texts
and their references should remain available. Open the
[synthetic source-review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_wp26_browser_review),
use **Use current source versions** for its next attempt and check that older
results still cite the old source. The existing Regest results below the panel
remain on original `RG_raw` and can change through the legacy path; the managed
revision history is the stable correction record. A text correction does not run
generation or require SHACL approval. Automated local browser checks passed
correction, original comparison, reload and explicit thread refresh at 1440, 986
and 375 px without overflow or JavaScript errors. Historian review remains open.

## What is implemented and what is still gated

- The shared provider catalogue, immutable ontology snapshots, owner-scoped threads,
  durable worker, supported annotation/modelling recipes and CQ/SHACL checker are implemented.
- WP12 adds exact-candidate preparation and recoverable Git commit/tag publication.
  Independently reviewed CQ answers and shape requirements are required; an earlier
  **Mark reviewed** action does not publish. The publication UI is available only
  when a project publication repository is configured. This local instance has not
  activated real Core publication.
- WP13 adds durable, bounded annotation batches on the same queue and integrates
  publication/continuation controls. **Retry scheduling** reuses a stored batch's
  frozen inputs after interrupted scheduling; it does not rerun completed jobs or
  retry failed model executions. Remaining legacy UI/CLI consumers still need migration.
- WP14 adds context snapshots and new-thread continuation. Provider-native session
  reuse remains pending GTA adapter support; no token-saving claim is made.
- WP15 removes the duplicate HTTP cache and blocks legacy release bypasses when the
  new project contract is enabled. OPA/NER/haiu dependencies still serve active old
  consumers, so full deletion and production cutover are not complete.
- WP26 now persists exact source-section revisions, first-read RG baselines and
  correction history behind scoped read/edit policy. The Regest entry hosts a neutral
  correction panel; linked sources can be refreshed explicitly for the next attempt.
  Legacy generation still uses original `RG_raw`, as the UI notes. Named lemma and
  segmentation versions remain open. WP27 now preserves upload bytes/provenance and
  supports reviewed bounded activation; durable whole-source refresh remains open.
  WP29 now edits and validates supported recipes in-app; broader pipeline
  composition, new stage types and corpus tool grants remain open.
- WP16 unifies current source reads for preparation, linked records and accepted
  examples, with a configured versioned non-RG store. The upload/connector sample UI
  is available; a real second-domain run remains pending. Selected sources do not
  grant corpus search.

Daniel's six-module Core at commit `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` is the
chosen starting baseline. Its [pinned 15-module closure](workpackage4/CoreActivationDraft.md)
is now active locally for exploratory modelling. The current/historical snapshot APIs
and preparation against record `10100081` passed without a provider call. Initial
CQs still come from intent. Annotation on this baseline awaits its guidelines; real
publication remains disabled. Old-version compatibility is not a refactor acceptance goal.
The read-only [Core preview](http://127.0.0.1:3012/app?view=ontology&ontology_source=core)
remains available. A blocked real run does not silently substitute a mock.

## Repeat automated checks locally

```powershell
.\.venv\Scripts\python.exe scripts/local_wp2.py start
.\.venv\Scripts\python.exe scripts/local_wp2.py status
.\.venv\Scripts\python.exe scripts/verify_workflow_local.py
.\.venv\Scripts\python.exe scripts/verify_corpus_local.py
.\.venv_test\Scripts\python.exe scripts/run_tests.py -q
.\.venv_test\Scripts\python.exe -m pytest -q -m integration --allow-hosts=127.0.0.1,::1
```

`verify_workflow_local.py` signs in to the actual API and checks correct and wrong CQ
answers, invented vocabulary and missing required SHACL data. It also checks that
ontology example facts cannot fill missing data, subclass constraints apply, and
unsupported inference fails explicitly. It creates no thread,
makes no model call and publishes nothing. Integration tests use uniquely named
disposable databases and delete only those databases, never the application database.
`verify_corpus_local.py` uses separate synthetic record `99992602` and a pinned
thread to check exact CRLF text, original comparison, save replay, explicit refresh
and history. It passed twice against the local API without model calls.
`local_wp2.py stop` also stops local Mongo; do not run it during integration tests.

Provider credentials remain in the private local configuration; see
[the credential guide](workpackage3/LocalTesting.md#update-local-provider-credentials).
Google labels omit `models/` while exact API identifiers retain it. Discovery and
completion support do not establish subscription authentication; WP17-19 own that work.

## Evidence and remaining acceptance

The [current execution record](workpackage15/ExecutionReview.md) records combined tests,
browser checks, source counts and their limits. The browser exercise uses synthetic
records and no paid completion. Publisher tests use fake Git boundaries plus real
disposable Mongo; actual staging GitHub publication/recovery is still pending.

Before a real release: review the exploratory Core identities/pins, CQ expected answers
and mandatory data requirements with the ontology owner, rehearse publication in a
disposable staging repository, verify viewer/generation consumption and preserve
unfinished work during cutover. WP20/21 extraction release is a separate gate.
Optional ODK remains optional; the same shared checker owns validation.

Remote Python CI reuses the existing GitHub App through Actions variable
`APP_ID` and secret `APP_PRIVATE_KEY` (PEM contents, not a local path). These map to
the existing local App credentials; Actions reserves names starting with `GITHUB_`.
The shared install action requests Contents read access only for repositories in
`tests/requirements.txt`. The App installation must include all those repositories.
No separate `DEPENDENCY_READ_TOKEN` is needed. Local credentials are not copied to
GitHub automatically. Setup is now verified: [all four CI jobs passed](https://github.com/HisQu/datamodel-workflow/actions/runs/36013429362)
at `48103e2`, after correcting a cross-drive Windows artifact path bug. See the
[cleanup audit](CleanupAudit-2026-09-24.md) for the evidence and subsequent changes.
