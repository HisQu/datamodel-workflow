# Local review: snapshots, safe acceptance and model labels

This is one review guide for the existing DMW refactor PR. Start in
`C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow-refactor` on
`refactor/datamodel-workflow`. The original checkout remains separate.

Scope update, 2026-09-23: Johannes selected Daniel's six-module Core as the new
baseline. Old-version support is not a refactor acceptance requirement. The legacy
steps below describe checks already available in the current local scaffold, not
features to extend. The new baseline's intent/CQ review can be rehearsed with the
[fictional regest walkthrough](workpackage4/RegestWalkthrough.md).

## What changed

- GitHub reads pin a commit before loading files. Shared immutable caching replaces
  version-only merge caching, and moved tags are reported instead of silently
  changing history.
- WP5 adds isolated drafts, frozen attempts and recoverable acceptance with
  revision checks. These are backend contracts; the existing UI still uses its
  legacy acceptance routes until WP8/9 connects the new workflow.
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

The implementation was checked on 2026-09-23: **549 offline backend tests,
23 disposable Mongo integration tests and 43 frontend tests passed**. TypeScript
5.9.3 and focused strict Python types/lint also pass. Actual local HTTP checks
cover Core/corpus, catalogue identity and synthetic review persistence. Browser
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

Next independent implementation boundaries are [WP6 retrieval](workpackage6/RetrievalHandoff.md)
and [WP10 checking](workpackage10/CheckerHandoff.md). CQs still originate in user
intent. Expected answers and mandatory SHACL requirements need domain review;
optional ODK uses the same checker and pinned inputs.
