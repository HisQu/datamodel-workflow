# Local review: refactor capabilities through the WP11 conversation slice

This is one review guide for the existing DMW refactor PR. Start in
`C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow-refactor` on
`refactor/datamodel-workflow`. The original checkout remains separate.

Scope update, 2026-09-23: Johannes selected Daniel's six-module Core as the new
baseline. Old-version support is not a refactor acceptance requirement. The legacy
steps below describe checks already available in the current local scaffold, not
features to extend. The new baseline's intent/CQ review can be rehearsed with the
[fictional regest walkthrough](workpackage4/RegestWalkthrough.md).

## New backend review: WP6–10

The separate worker, accepted-example retrieval, shared prompt engine and
CQ/SHACL checker are implemented. The existing app remains at port 3012 with the
authorized [WP9a inbox prototype](Workpackage9a.md) alongside its record tools. The new API is
documented at [local API docs](http://127.0.0.1:8012/docs). Core activation still
waits for the concrete [source-contract gaps](workpackage4/CoreActivationDraft.md).

## Inbox prototype: first browser check

Open [Threads](http://127.0.0.1:3012/app?view=threads) or the Threads action on a
Regest. Save a request, link a second record, add a note and reload. Open either
linked record: the original work area should remain familiar, with its connected
threads beside it. A datamodel discussion can also start without a record.

Save, notes and links persist locally without generating anything. Core annotation
generation remains gated by real Core inputs; the WP11 modelling conversation is
implemented and has a synthetic local demonstration. The prototype
supports first acceptance of a draft; replacing an already accepted result still
needs an explicit comparison/replacement UI and must conflict rather than overwrite.
See [WP9a](Workpackage9a.md#local-acceptance-to-perform) for the complete review path.

Verified on 2026-09-23: 626 offline backend tests, 42 disposable Mongo integration
tests, 57 frontend tests, the TypeScript check and configured Python lint/type
checks pass locally. Actual browser checks cover multi-record links, reload,
notes, concurrent edits, an interrupted response without duplicate notes, late
responses after switching threads, dark/light and 375/768/986/1440px layouts.
These establish functionality, not historian approval or real Core generation.

## WP11 modelling conversation: quick review

Open the explicitly **synthetic** [two-source demonstration](http://127.0.0.1:3012/app?view=threads&thread=thread_wp11_synthetic_review_20260924).
It uses two invented sentences and recorded mock outputs, not historical evidence
or a live provider. Browser verification has already marked its first proposal
reviewed, continued the thread and saved a correction.

1. Read the two assistant replies and the proposed question. Reload: both the
   conversation and the earlier review decision must remain.
2. Open the quoted source from the proposal: it must use the existing record viewer.
3. Read the saved correction and open Revise proposal. It uses the latest saved
   instruction and selected linked records. Real generation remains unavailable
   until Core/prompt configuration is resolved; no click silently substitutes a mock.
4. Later, with real Core enabled, repeat this with your own two records: correct an
   interpretation, compare changed questions and evidence, then mark the new draft
   reviewed. Review must not publish or overwrite the earlier draft.

No immediate historian sign-off is required to continue implementation. The actual
quality comparison remains a completion gate before activating the research workflow.
See [WP11 implementation and remaining work](workpackage11/Implementation.md).

## Remaining backend review

For this slice, the meaningful checks are:

1. Restart using `scripts/local_wp2.py stop`, then `start` with `.venv` Python.
   `status` should show backend, worker and frontend running. All use the isolated
   local Mongo database; credentials are passed only to backend/worker processes.
2. Repeat the existing browser checks below: view the six Core modules, switch
   model providers and use dummy annotation on the copied test regest. This checks
   the maintained interface for regressions; it does not test the new inbox.
3. Run the worker/HTTP tests below. They exercise the actual Mongo persistence,
   review and acceptance services with a deterministic provider. They cover the
   new flow while Core source artifacts and the interface are being completed.
4. Review the fictional regest's intended answers with the ontology owner. We need
   meaningful answers and data requirements, not approval of generated examples
   or invented module identifiers.

```powershell
.\.venv\Scripts\python.exe scripts/verify_workflow_local.py
.\.venv_test\Scripts\python.exe -m pytest -q -m integration tests/test_thread_worker.py tests/test_thread_routes.py
.\.venv_test\Scripts\python.exe -m pytest -q tests/test_validation_checker.py tests/test_validation_route.py
```

`verify_workflow_local.py` signs into the actual local API with the existing test
reviewer and checks correct/incorrect answers and missing required data. It reads
the thread list, creates no thread, uses no model and publishes nothing.

The checker tests include a correct answer, a deliberately wrong answer, an
expected empty answer, invalid data against SHACL and substituted CQ catalogue
bytes. Passing confirms the machinery distinguishes these cases; it does not
approve historical meaning. [WP9's handoff](workpackage9/Implementation.md) and
[WP10's checker contract](workpackage10/Implementation.md) explain the API and
remaining rollout gates. Intent-to-CQ generation is now connected through WP11; real-data quality is still
a separate review gate.

## What changed

- GitHub reads pin a commit before loading files. Shared immutable caching replaces
  version-only merge caching, and moved tags are reported instead of silently
  changing history.
- WP5 adds isolated drafts, frozen attempts and recoverable acceptance with
  revision checks. WP8/9 now use them through the new backend API; the existing UI
  keeps its legacy acceptance routes; WP9a consumes the new API separately.
- Google names omit `models/` in the shared catalogue's display label. API IDs
  retain it. The generation filter and provider selection remain shared.
- Annotation draft identity and guideline identity are separate. Reviews and
  exports disclose when an older record lacks its original guideline release.

## Start and repeat the automated local checks

The instance is already configured at [localhost:3012](http://127.0.0.1:3012).
API: `127.0.0.1:8012`; Mongo: `127.0.0.1:27027/dmw_refactor_wp2`.

```powershell
.\.venv\Scripts\python.exe scripts/local_wp2.py start
.\.venv\Scripts\python.exe scripts/verify_wp2_local.py
.\.venv\Scripts\python.exe scripts/verify_wp3_local.py verify
```

The checks read the Core preview and local corpus, then exercise synthetic
generation/edit/accept/batch on copied regest `99990001`. They use provider metadata
discovery but send no paid completion and publish no ontology to GitHub. The
original record `10100002` stays unchanged. Verifier versions `9.9.9001` and
`9.9.9002` are reserved; repeated runs preserve their accepted results.

To repeat the new WP5 crash/concurrency checks and WP4 cross-process cache checks:

```powershell
.\.venv_test\Scripts\python.exe -m pytest -q -m integration tests/test_thread_repository.py tests/test_acceptance.py tests/test_snapshot_mongo_integration.py
```

These tests use unique `dmw_wp4_disposable_*` / `dmw_wp5_disposable_*` databases at
the fixed loopback Mongo port. They drop only their generated test database, not
the application database. No new inbox or thread UI is claimed by these tests.

## Johannes's browser review

Sign in as `wp3-reviewer` using the local password in `.local/wp3/login.json`.
If still signed in as the reader, sign out first; `wp2-reader` remains read-only.

| Step | What to do | Expected result |
|---|---|---|
| 1 | Reload [copied regest 99990001](http://127.0.0.1:3012/app?rid=99990001&type=raw&sort=id). Open annotation, ontology and Batch model pickers. | Google labels have no `models/`; provider names remain visible. Embedding, speech, video and moderation models stay out of generation pickers. Test mode remains available. |
| 2 | Open [Core](http://127.0.0.1:3012/app?view=ontology&ontology_source=core), then historical main `v1.17.1`, then Core again. Check structured and raw views. | The six-module preview and historical ontology stay distinct. Switching/reopening does not reuse another branch's graph. |
| 3 | On copied regest `99990001`, select **Test mode (dummy annotations)** and an available guideline version that has not already been generated on this copy. | A new review opens without a paid provider call. Its annotation version remains its review/save identity. |
| 4 | In that review, remove one existing annotation, accept, and reopen it. | The edit persists on the copied record. Check that the labels and guideline provenance message make sense to you as a historian. |
| 5 | Download JSON or text from the review. | Annotation version and guideline version are distinct fields. Unknown or inferred guideline provenance is disclosed. |

Known historical data gap: `v1.17.1` has no `files/guidelines/relevant-labels.md`.
The editor reports that missing release artifact rather than silently using the
current label list. Existing annotation types remain visible. Adding a label from
a verified release list cannot be accepted for this tag until that contract is
supplied; do not treat the missing list as a provider failure.

This old-version gap is outside the agreed refactor scope. Do not spend acceptance
time repairing it; new-baseline runs must supply their own explicit label contract.

Browser acceptance asks whether the controls and provenance are clear. Synthetic
results test persistence, not historical accuracy. Johannes represents both the
operator and historian user stories.

## Evidence and open gates

The implementation was checked on 2026-09-23: **626 offline backend tests,
36 disposable Mongo integration tests and 43 frontend tests passed**. TypeScript
5.9.3 and all Python lint/type commands from CI also pass locally. Actual local HTTP checks
cover Core/corpus, catalogue identity, synthetic review persistence and correct/
incorrect CQ answers plus SHACL failure. Backend, worker and frontend run locally.
The package wheel includes the bundled prompt YAML; Docker Compose validates. Browser
automation was unavailable in this session; the visual/domain review above remains
Johannes's acceptance step.

WP4's real Core activation waits for [module/import inputs](workpackage4/CoreReleaseInputs.md).
The unconfigured full-closure endpoint deliberately returns 409. The existing
Core preview stays usable. Signed webhook behavior is tested locally; actual
staging delivery remains pending. Multi-file atomic publishing remains WP12.

Google and Anthropic metadata discovery now work with the updated credentials;
real generation/tool acceptance remains separate. Anthropic's new completion
consumer is WP8; local subscription connections are WP18/19. Credential steps
remain in [WP3 LocalTesting](workpackage3/LocalTesting.md#update-local-provider-credentials).

The backend through WP10 is ready for integration review. Real example ranking
still needs an explicitly configured vector producer/index revision; no examples
is a supported clean start. CQs still originate in user intent; their generation
and ontology-design iteration are WP11. Expected answers and mandatory SHACL
requirements need domain review; optional ODK uses the same checker and pinned inputs.

GitHub's Python jobs currently cannot fetch private dependency repositories. The
workflow is prepared for the Actions secret `DEPENDENCY_READ_TOKEN` and uses
GitHub CLI's credential helper only during dependency installation. A maintainer
must supply a read-only Contents token with access to the pinned repositories in
`tests/requirements.txt` (including their private transitive dependencies). Local
credentials are not copied into GitHub. Then rerun the jobs; a local pass is not a
remote CI pass. Frontend CI previously passed independently of this gate.
