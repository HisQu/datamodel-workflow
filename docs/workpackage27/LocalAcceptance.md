# WP27 bounded import: local acceptance

Current combined verification and remaining scope: [WP26–29 continuation handoff](../Workpackage26-29-Continuation.md). The counts below retain their original slice context.

This note covers bounded upload and installed-Mongo page staging, paged generation review and atomic generation activation. It is a review guide, not a WP27 completion certificate. Source activation stores reviewed evidence in the WP26 corpus; it does not map RDF or pass SHACL. Durable worker paging and explicit removal decisions remain open.

## Try the user path

1. Open **Sources → Import sources** as an authorized corpus editor. Check the displayed byte/record limits and installed Mongo connection list.
2. Use [this fictional example](../../tests/fixtures/corpus/import-example.json): choose JSON, ID field `id`, text field `text`, metadata field `source_note`. Preview the rows and inspect the proposed text before activation. CSV and UTF-8 text files use the same review flow.
3. Activate the sealed upload preview. Open `demo/petition-1` in Sources, expand Source revisions and try correcting `Petcr` to `Peter` with a reason. Use the record's Threads panel to start a discussion. The earlier source and thread mechanics were browser-tested; the generation activation path has integration-test evidence but still needs a fresh human browser pass. Paid generation and historian acceptance are separate gates.
4. Stage the same content again and confirm it creates no new source text revision. Correct an imported row locally; a same-content upstream sample must preserve the correction. A changed upstream row must show a three-way conflict and must not activate over that correction.
5. Select **RG corpus - original Mongo (read-only test)** and preview its five-record sample from `UserData.RG_raw`. Inspect a row and the collapsed Source details. A raw Mongo page must show that it cannot activate; a sealed terminal generation is required. The actual connector preview previously passed through the browser without source writes; that historical check does not establish the new generation UI path. Johannes authorized the existing read/write account for read-only testing on 2026-09-24. A dedicated read-only account is required before release.
6. With more than 50 managed records, open Sources in two tabs. In the second tab save a correction; in the first choose **Load more**. The old list should clear with a short notice and **Refresh list**, while any open record stays open. Refresh starts a consistent new list. A change in another corpus must not invalidate this list. The automated tests cover this without needing a large real import.
7. Preview a staged import, save a correction elsewhere in the same corpus, then try activation using the old preview. It must ask for another review and publish nothing. Refresh/reopen the preview; an unrelated correction should then allow activation, while a changed imported record still requires conflict resolution. Successful retry of the same activation must not duplicate revisions or advance publication twice.

The first source contains 71,503 `RG_raw` records. Its registry has no `Core` branch or collection. Daniel's remote six-module ontology Core at `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` is a separate baseline. `core2duo` is not the approved selection; exact external pins, import closure and ontology activation remain separate WP4 gates.

## Local evidence and limits

The isolated local WP2 Mongo at `127.0.0.1:27027` was converted to a one-node replica set for atomic import tests. A pre-conversion backup is at `.local/wp27/pre-replica.archive`; the original local database retained 19 collections and 423 documents after migration. The original application's remote Mongo topology and data were not changed.

The shared visibility slice requires this MongoDB 5+ replica-set topology for manual source publication, generation pointer activation and version-bound reads. A pointer, activation receipt and corpus version commit together; the manual head journal still repairs history without another version increment. Standalone publication is explicitly unavailable. Remote CI authentication was resolved for the preceding [recipe/import slice](https://github.com/HisQu/datamodel-workflow/actions/runs/36022487396); that run predates generation activation.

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

Current combined automated verification (2026-09-25): **912 offline backend tests, 134 disposable Mongo integration tests and 174 frontend tests passed**. Focused corpus checks passed 76 tests; configured Ruff and strict mypy passed. Generation regressions cover inert pages, one pointer flip, exact pins/history, manual overlays, stale reviews, nonterminal Mongo-page rejection, seal replay, unresolved absences, complete review pagination and transaction rollback. These checks do not constitute a fresh human browser acceptance of the generation UI, a full 71,503-record worker run, production connector access or historian approval. The earlier 745/92/124 local results and remote CI run belong to the bounded-import slice.

The [parser](../../src/datamodel_workflow/corpus/imports/inputs.py), [Mongo reader](../../src/datamodel_workflow/corpus/imports/mongo_source.py), [import service](../../src/datamodel_workflow/corpus/imports/service.py), [generation membership](../../src/datamodel_workflow/corpus/generation_members.py), [corpus repository](../../src/datamodel_workflow/corpus/repository.py) and [HTTP routes](../../src/datamodel_workflow/routes/corpus_imports.py) share one source-revision authority. Automated pagination checks cover conflicts beyond row 100, unresolved absences, stale cursors and historical activated rows; a human browser pass through Load more remains pending. Full durable worker paging/resume, removal decisions, connector administration permission, read-only production credentials and historian review remain open.
