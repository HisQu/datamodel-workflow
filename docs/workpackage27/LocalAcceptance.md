# WP27 bounded import: local acceptance

Current combined verification and remaining scope: [WP26–29 continuation handoff](../Workpackage26-29-Continuation.md). The counts below retain their original slice context.

This note covers the 4 MiB / 500-record upload and installed-Mongo sample. It is a review guide, not a WP27 completion certificate. Source activation stores reviewed evidence in the WP26 corpus; it does not map RDF or pass SHACL.

## Try the user path

1. Open **Sources → Import sources** as an authorized corpus editor. Check the displayed byte/record limits and installed Mongo connection list.
2. Use [this fictional example](../../tests/fixtures/corpus/import-example.json): choose JSON, ID field `id`, text field `text`, metadata field `source_note`. Preview the rows and inspect the proposed text before activation. CSV and UTF-8 text files use the same review flow.
3. Activate the preview. Open `demo/petition-1` in Sources, expand Source revisions and try correcting `Petcr` to `Peter` with a reason. Use the record's Threads panel to start a discussion. These source and thread mechanics are browser-tested; paid generation and historian acceptance are separate gates.
4. Stage the same content again and confirm it creates no new source text revision. Correct an imported row locally; a same-content upstream sample must preserve the correction. A changed upstream row must show a three-way conflict and must not activate over that correction.
5. Select **RG corpus - original Mongo (read-only test)** and preview its five-record sample from `UserData.RG_raw`. Inspect a row and the collapsed Source details. The actual connector preview passed through the browser; the original database was never written. Johannes authorized the existing read/write account for read-only testing on 2026-09-24. A dedicated read-only account is required before release.
6. With more than 50 managed records, open Sources in two tabs. In the second tab save a correction; in the first choose **Load more**. The old list should clear with a short notice and **Refresh list**, while any open record stays open. Refresh starts a consistent new list. A change in another corpus must not invalidate this list. The automated tests cover this without needing a large real import.
7. Preview a staged import, save a correction elsewhere in the same corpus, then try activation using the old preview. It must ask for another review and publish nothing. Refresh/reopen the preview; an unrelated correction should then allow activation, while a changed imported record still requires conflict resolution. Successful retry of the same activation must not duplicate revisions or advance publication twice.

The first source contains 71,503 `RG_raw` records. Its registry has no `Core` branch or collection. Daniel's remote six-module ontology Core at `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` is a separate baseline. `core2duo` is not the approved selection; exact external pins, import closure and ontology activation remain separate WP4 gates.

## Local evidence and limits

The isolated local WP2 Mongo at `127.0.0.1:27027` was converted to a one-node replica set for atomic import tests. A pre-conversion backup is at `.local/wp27/pre-replica.archive`; the original local database retained 19 collections and 423 documents after migration. The original application's remote Mongo topology and data were not changed.

The shared visibility slice also requires this MongoDB 5+ replica-set topology for manual source publication and version-bound reads. Head changes and the corpus version commit together; the existing journal repairs history afterward without another version increment. Standalone publication is explicitly unavailable. Remote CI authentication is now resolved: all four checks passed for the preceding [recipe/import slice](https://github.com/HisQu/datamodel-workflow/actions/runs/36022487396). Earlier counts below describe the initial bounded-import slice; current verification is recorded in the [cleanup audit](../CleanupAudit-2026-09-24.md).

The local connector is configured in the ignored `.local/wp2/project.yaml`. Its
`uri_env` names `CORPUS_SOURCE_RG_URI`; `.local/wp2/corpus-source.json` explicitly
forwards `MONGO_URI` from the original checkout's `.env` under that source-only
name. The app's own Mongo destination remains the isolated local database. Before
release, point this profile at a private file containing the dedicated read-only
credential, and restart the local application. Do not put credentials into project
YAML or Git. Local launcher restarts preserve this profile.

Browser evidence is under `.local/wp27/`: import, source editing view, thread return
and original Mongo preview at 1440, 986 and 375 pixel widths. No model generation
or ontology publication was invoked by these checks. The source corpus remains
independent of the selected ontology baseline; no Core release was activated here.

Verification on this slice: 745 offline backend tests, 92 disposable Mongo tests
and 124 frontend tests passed locally. The Mongo total includes the added concurrent
seed/import regression; affected source/import tests were rerun after final review.
Configured Ruff/strict mypy, TypeScript and the production frontend build passed.
Tests cover the 500-record ceiling, atomic rollback, permission boundaries, stale
previews, unchanged local corrections, section identity and retry receipts. Remote
Python CI reuses the existing GitHub App; Actions configuration and installation
access to dependency repositories were resolved after this initial slice. See the
[cleanup audit](../CleanupAudit-2026-09-24.md) for the later verification.

The [parser](../../src/datamodel_workflow/corpus/import_inputs.py), [Mongo reader](../../src/datamodel_workflow/corpus/mongo_source.py), [import service](../../src/datamodel_workflow/corpus/import_service.py), [corpus repository](../../src/datamodel_workflow/corpus/repository.py) and [HTTP routes](../../src/datamodel_workflow/routes/corpus_imports.py) share one source-revision authority. Local integration tests cover staging privacy, exact sections, stale review, local correction conflicts, transaction rollback, concurrent edits, snapshot reads and lost-response replay. Full durable worker paging/resume, complete refresh/removal reconciliation, connector administration permission, read-only production credentials and historian review remain open.
