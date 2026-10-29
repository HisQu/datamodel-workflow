# The RG project: walkthrough

A project on the **Repertorium Germanicum** (RG), seeded in about **9–10 minutes** on Khaleesi: the real
corpus, v1's real artifacts, the v1 workflow as processes, and finished example Threads.
Seed: [server/seed/rg](../../../server/seed/rg/README.md). What comes next is the in-app
authoring campaign: [campaign.md](campaign.md).

**Rights.** No open licence for the RG or for datasets derived from it is known; DHI Rom
publishes it ([licensing research](../../research/licensing.md), "RG Online and RG-derived
datasets"). The seed loads the corpus from `RG_data` at seed time and commits no RG text,
except in one folder, `server/seed/rg/rg-derived/`, which needs the DHI's permission before
publication. The saved runs name entries by key and version and keep only the text a run
needs.

## Generic processes, RG bindings

No server, connector or web app code knows the RG. The table below describes the
**initial v1 core bindings**, before the seed replays later changes. Today's seed pins
the generic DMW library and builds on Daniel Motz's FCO 0.8.0, FCX 0.3.0 and RGO 0.6.0
only ([ontology move, phase 3](ontology-move-phase-3.md), repinned to `core@946e76d4` by OM-CS-8): the old core, the bridge, the
old shapes and the campaign's examples have left `main` and stay readable in the history.
Use the app's current items and that report for the current inventory.

| Generic (MVP 1's items, unchanged) | Bound to RG |
|---|---|
| Workflows, steps, prompts, tools, skills | — |
| Label list | v1's 9 core labels |
| Annotation guideline | v1's guideline; "Build the annotation guideline" makes its successor |
| Few-shot pool | v1's worked example RG 1 10100377, plus reviewed modelling runs |
| Abbreviation table | v1's 561 RG abbreviations (Embedding package) |
| Ontology | core ontology `core@d9cb1be6`, six modules (initial; replaced by Daniel's six modules, phase 3) |
| Shapes | **none**: the core ontology has no SHACL shapes at that commit, so the check step runs consistency and competency questions only. Johannes is asked whether shapes exist elsewhere; if not, a later run can propose initial shapes as a change set. |
| Embedding model for few-shot selection | `paraphrase-multilingual-mpnet-base-v2` (v1's index `paraphrase-multilingual-mpnet_resolved`), fixed by the reviewed embedding tools in the library ([v1-parity.md](v1-parity.md)) |
| Corpus and segmentation | RG 1 to RG 10 from `HisQu/RG_data`, `head` and `subentry` segments |
| Reference only | the historians' taxonomy (v1 `main@1390cd8`), bound by nothing |

## Set up

Fresh Windows PC: start with the [numbered Khaleesi setup](../2026-10-21/khaleesi-setup.md).

1. **The source.** `just seed-rg` reads `../components/RG_data` by default (lane B,
   2026-10-20): branch `fix/json-from-unified-xml`, proposed upstream as
   [HisQu/RG_data#31](https://github.com/HisQu/RG_data/pull/31), whose last commit
   (`9151318`) holds the regenerated `rg_json` (72,696 documents) with its manifest.
   Clone it once and check out that branch:

   ```powershell
   git clone -c core.autocrlf=false git@github.com:HisQu/RG_data.git ..\components\RG_data
   git -C ..\components\RG_data checkout fix/json-from-unified-xml
   uv run --python 3.13 --directory ../components/RG_data python scripts/rg_XML_to_json.py rg_xml rg_json
   ```

   Regeneration is required after this checkout: its manifest was produced with mixed
   line endings, so a fresh clone can report `Stale RG_data export`. Use only your own
   clone; leave an existing shared RG_data folder alone. The exporter takes about 20 seconds.
   `RG_DATA_DIRECTORY` points the seed at another clone. The first run converts the
   source and takes longer; changed source digests invalidate the conversion cache.
   The seed loads the library project first, then RG with its bindings, then six
   saved runs: `01` (the annotation guideline), the RG campaign's `03`, `04`, `07` and
   `08`, whose generic items come from the library, not from copies, and `09`, the open
   proposal of the RG extension on Daniel Motz's stack ([the ontology move](ontology-move-phase-2.md)). The old modelling run on RG 6
   10600302 is gone: it no longer matched the updated text
   ([source review](../../research/rg-source-update.md#saved-runs)). The modelling runs on
   RG 7 and RG 9 are gone too: their last turn proposed nothing, so their Threads ended
   failed (F43, H-15, 28 Oct); their merged change sets stay in the history.
2. **Start a stack** and set up the first administrator (the repository README, "Set up"
   and "First steps"), or use the [Windows setup](../2026-10-21/khaleesi-setup.md).
   That administrator is the curator account the seed and the campaign use.
3. **Load the project:**

   ```powershell
   just seed-rg <curator email>                    # 360 entries including saved-run subjects, six Threads
   just seed-rg <curator email> RG --server https://dmw.example.org   # any server origin
   just seed-rg-full <curator email>               # all 72,696 entries; much longer
   ```

   It asks for the password (or reads it with `--password-stdin`). It converts RG_data
   once into `.local/dmw/rg-import/`, writes the sample, creates the project "RG", imports
   the corpus in chunks of 2,000 entries, merges the 41 items as one change set, then
   replays and imports the saved runs. Allow 9–10 minutes, including library history and
   saved-run replay; this is not a half-minute corpus-only import. Running it again changes nothing. A larger sample:
   `just rg_per_volume=200 seed-rg <email>` (or `RG_SAMPLE_PER_VOLUME`).

   The recipe first stages the packaged historians' taxonomy in
   `.local/dmw/workspace/rg/historians-taxonomy-1390cd8.ttl`, verifies its pinned digest,
   and leaves it available to the `annual-reports` permission profile. It needs no
   legacy checkout. To stage it separately after updating an existing installation:
   `uv run --no-project --python 3.13 scripts/local_setup.py prepare-rg-workspace`.

**A local stack with RG loaded, from a fresh clone** (the repository README, Path A;
PowerShell, one window each for the long-running ones):

```powershell
just install
just configure-local                 # local settings and a setup token
just db-start
just server                          # window 1
just web                             # window 2
just setup-token; just open          # "Set up the first administrator": the curator
just seed-rg ada.curator@example.invalid
just connector-pair; just connector-run   # window 3; Claude Code logged in on this PC
```

The first administrator is curator of every item kind the seed has and of the corpus, so
they can merge what the campaign proposes. To keep a campaign Thread as a saved run, save
(detach) it and export it ("Add a run" below).

**Times on this PC** (Windows 11, local MongoDB in Docker, 2026-10-20 and 2026-10-21):

| Step | Time |
|---|---|
| Convert RG 1 to RG 10 (72,070 entries, 152,610 subentries) | 4.5 s |
| Historical `just seed-rg`: conversion, sample, items, 360 entries, 2 saved runs (before lane B and library history) | 33 s |
| Current fresh-clone rehearsal, 2026-10-21: library history, 360 entries, 8 saved runs; full checks running concurrently | **660.7 s (11 min)**; plan for about 9–10 min, longer under load |
| Again on the loaded project (nothing changes) | 14 s |
| `just seed-rg-full` on an empty database: all 72,070 entries in 37 imports, items, 2 saved runs | 37 min (2,236 s) |

The full import is slow because the server syncs every stored document to disk: 14 ms per
document on Windows, against 1.6 ms without the sync. Writing an import's documents as one
Git pack would sync once ([roadmap inputs](../../roadmap-inputs.md), content).

## Local RG baseline

**Load status:** complete and verified; the stack is stopped and its data is retained.

The 20 October 2026 baseline uses the patched `components/RG_data/rg_json`,
72,696 documents and 238,316 segments (including whole-entry segments). Its
MongoDB container is **`dmw-rg-baseline`**, bound only to `127.0.0.1:27042`;
the database volume is **`dmw-rg-baseline-data`**. It never uses the shared test
MongoDB on 27018. The database name is `dmw_rg_baseline`.

The file stores are also required: keep **`.local/rg-baseline/content/`**,
**`search/`** and **`knowledge/`** alongside the MongoDB volume. Configuration is
`.local/rg-baseline/dmw.local.toml`. The API uses port **8042**, the web app
**5192**. The curator is fictional: `rg.curator@example.invalid`.

Start the existing database, then the servers in separate PowerShell terminals
from `v2/`. These commands leave other stacks' configurations alone:

```powershell
docker start dmw-rg-baseline
$env:UV_NO_SYNC = "1"
$env:DMW_LOCAL_CONFIGURATION_FILE = (Resolve-Path .local/rg-baseline/dmw.local.toml).Path
uv run --no-sync --directory server dmw-server
```

```powershell
$env:DMW_DEV_SERVER_URL = "http://127.0.0.1:8042"
node frontend/node_modules/vite/bin/vite.js frontend --host 127.0.0.1 --port 5192 --strictPort
```

Open `http://127.0.0.1:5192`. Stop both servers with Ctrl+C, then:

```powershell
docker stop dmw-rg-baseline
```

The volume and file stores stay. Do not remove that volume or use the global
reset recipe for this baseline. Final stop and verification status is recorded
with the load timing below.

The load used the normal recipe with a **generic, explicit** seed option:

```powershell
$env:UV_NO_SYNC = "1"
$env:RG_DATA_DIRECTORY = (Resolve-Path ../components/RG_data).Path
just origin=http://127.0.0.1:8042 seed-rg-full rg.curator@example.invalid RG --without-saved-runs --request-timeout-seconds 600
```

`--without-saved-runs` loads corpus and items while skipping recorded Threads.
It applies to every seed and preserves the recordings.
`--request-timeout-seconds 600` explicitly extends each HTTP request for this
slow full import; the default stays 120 seconds. The first load attempt reached
30,000 documents before that default timeout; the same idempotent recipe resumed
without deleting any data. The in-app campaign will
record runs on the new source and replace the old 10600302 modelling recording.
The default seed source stays historical for existing recordings.

Disk synchronisation was **off for this disposable test baseline**; production
defaults are unchanged. Source and patched commit plus XML/JSON digests are in
the [baseline manifest](../../research/records/rgdata-baseline-manifest-2026-10-20.json).
The [proposal](../../research/rgdata-proposal-2026-10-20.md) records comparison
counts, corrections and the unresolved duplicate IDs.

**Completed baseline:** 72,696 documents, 41 project items, and no saved Threads.
Every persisted document's text and metadata and all **238,316 stored segments**
were compared directly with RG_data's regenerated JSON: **zero missing documents
and zero text, metadata or segment mismatches**. Corpus Git head:
`42475e832e085fcb397f896a105504b7c72b6931`.

**Load time on this PC:** **83 min 15 s wall time**, including the interrupted
attempt and the operational pause to add the explicit timeout option. The seed
processes ran **4,910.668 s** in total: **794.419 s** before the initial 120-second
client timeout, then **4,116.249 s** for the successful idempotent resume.
The successful resume rechecked retained chunks before adding the remainder;
this is not an uninterrupted clean-load benchmark. The longest successful
request was **446.819 s**; no request exceeded the 600-second cap on the resume.
The full sequence below also records the later drop in request time rather than
claiming monotonic growth or a measured cost breakdown.

The database check found **1 project, 1 fictional user, 2 content collections,
72,737 item-location records (72,696 documents + 41 items), and 0 Threads**.
The container `dmw-rg-baseline` and both owned servers are **stopped**. The
`dmw-rg-baseline-data` volume and the host file stores are retained for restart.


<!-- rg-baseline-timings:start -->
### Import-speed evidence

The timed requests below use 2,000 documents per chunk (the final chunk has 696).
“Confirmed documents” counts successful responses; the resume first rechecks the
30,000 documents retained from the interrupted attempt. Timings are server HTTP
request durations, not CPU profiles. The failed initial request hit the 120-second
client cap and is excluded from the successful-request timings. The resume cap
is 600 seconds; it will not be raised if a request times out.

| Attempt | Chunk | Input records | Confirmed documents | Request seconds |
|---|---:|---:|---:|---:|
| initial | 1 | 2,000 | 2,000 | 39.391 |
| initial | 2 | 2,000 | 4,000 | 43.506 |
| initial | 3 | 2,000 | 6,000 | 60.288 |
| initial | 4 | 2,000 | 8,000 | 43.195 |
| initial | 5 | 2,000 | 10,000 | 43.299 |
| initial | 6 | 2,000 | 12,000 | 22.576 |
| initial | 7 | 2,000 | 14,000 | 26.700 |
| initial | 8 | 2,000 | 16,000 | 24.170 |
| initial | 9 | 2,000 | 18,000 | 30.678 |
| initial | 10 | 2,000 | 20,000 | 31.402 |
| initial | 11 | 2,000 | 22,000 | 65.278 |
| initial | 12 | 2,000 | 24,000 | 62.796 |
| initial | 13 | 2,000 | 26,000 | 70.106 |
| initial | 14 | 2,000 | 28,000 | 57.138 |
| initial | 15 | 2,000 | 30,000 | 39.916 |
| resume | 1 | 2,000 | 30,000 | 183.783 |
| resume | 2 | 2,000 | 30,000 | 13.726 |
| resume | 3 | 2,000 | 30,000 | 14.682 |
| resume | 4 | 2,000 | 30,000 | 12.538 |
| resume | 5 | 2,000 | 30,000 | 13.750 |
| resume | 6 | 2,000 | 30,000 | 12.610 |
| resume | 7 | 2,000 | 30,000 | 12.443 |
| resume | 8 | 2,000 | 30,000 | 15.712 |
| resume | 9 | 2,000 | 30,000 | 14.361 |
| resume | 10 | 2,000 | 30,000 | 13.637 |
| resume | 11 | 2,000 | 30,000 | 12.594 |
| resume | 12 | 2,000 | 30,000 | 14.477 |
| resume | 13 | 2,000 | 30,000 | 17.761 |
| resume | 14 | 2,000 | 30,000 | 15.499 |
| resume | 15 | 2,000 | 30,000 | 12.197 |
| resume | 16 | 2,000 | 32,000 | 33.147 |
| resume | 17 | 2,000 | 34,000 | 33.423 |
| resume | 18 | 2,000 | 36,000 | 30.849 |
| resume | 19 | 2,000 | 38,000 | 30.747 |
| resume | 20 | 2,000 | 40,000 | 35.264 |
| resume | 21 | 2,000 | 42,000 | 36.086 |
| resume | 22 | 2,000 | 44,000 | 32.529 |
| resume | 23 | 2,000 | 46,000 | 40.338 |
| resume | 24 | 2,000 | 48,000 | 38.950 |
| resume | 25 | 2,000 | 50,000 | 39.248 |
| resume | 26 | 2,000 | 52,000 | 307.355 |
| resume | 27 | 2,000 | 54,000 | 344.389 |
| resume | 28 | 2,000 | 56,000 | 436.733 |
| resume | 29 | 2,000 | 58,000 | 397.008 |
| resume | 30 | 2,000 | 60,000 | 446.819 |
| resume | 31 | 2,000 | 62,000 | 379.283 |
| resume | 32 | 2,000 | 64,000 | 434.768 |
| resume | 33 | 2,000 | 66,000 | 405.162 |
| resume | 34 | 2,000 | 68,000 | 76.974 |
| resume | 35 | 2,000 | 70,000 | 49.695 |
| resume | 36 | 2,000 | 72,000 | 50.179 |
| resume | 37 | 696 | 72,696 | 42.314 |

These measurements extend the existing [corpus import-speed roadmap item](../../roadmap-inputs.md)
(`docs/roadmap-inputs.md:54`); disk synchronisation is off in this run. Machine-readable
[chunk timings](../../research/records/rg-baseline-chunk-timings-2026-10-20.jsonl) preserve
completion times in UTC. They contain counts/timings only, with no corpus text.

Cheap source inspection confirms whole-corpus work on each request:
`server/src/dmw/content/services/corpora.py:378` calls `read_corpus_state`;
`content/corpus/corpus_repository.py:83–91` enumerates every document, reads its
blob and parses the full stored document/segment tree. Planning rebuilds the
key map and scans the kept documents at `content/corpus/import_planning.py:104–128`.
The import-permission check also enumerates/sorts document files even for its
one-document page (`api/routes/content/corpora.py:193`,
`content/corpus/corpus_repository.py:160–164`). This is confirmed scaling work,
not a profile proving how much of the measured delay each step costs.
The Git writer explicitly rewrites only changed directories
(`content/versioning/pygit2_store.py:290–334`); inspection does **not** support a
claim that it rewrites every blob or rehashes the whole corpus. No import-speed
code was changed for this task.

<!-- rg-baseline-timings:end -->

## Walkthrough

New to DMW? The help in the app (`/help`) explains Threads, reviews and Workflows.

| Step | What you do | Time | Cost |
|---|---|---|---|
| 1 | Open the project | seconds | none |
| 2 | See the corpus and an entry with its segments | seconds | none |
| 3 | Open the saved example Threads | a minute | none: nothing runs |
| 4 | Run modelling live on a new entry | varies; first approvals and model downloads add time | your selected agent's usage; see the turn details |
| 5 | Review the change set | 5 minutes | none |

1. **Open the project.** Sign in, choose **RG** under *Project*.
2. **The corpus.** *Sources* lists *Repertorium Germanicum* with its documents, one per
   Petentenvita, named by RG key. Open one: the full text, the volume as metadata, and the
   segments `head` and `subentry.1`, `subentry.2` …
3. **The saved example Threads.** *Threads* lists six recordings, marked "Example run,
   recorded ... with ...". The seed imports them; no model runs or costs accrue while
   loading them. They include the guideline rebuild, modelling on RG 3/5, extraction,
   competency questions, and an open ontology-extension proposal. The older RG 6 10600302
   run is no longer imported because its source text changed.
4. **Run one modelling turn live.** Pair the connector (`just connector-pair`, then `just
   connector-run`), open an entry from *Sources*, **Start a Thread with this document**,
   choose *Modelling mode: annotate and model*. If **Runs with** asks, **Choose**:
   Claude Code; if it isn't running, **Put live**. Claude
   Code does not report its context size; the seed's modelling run brought the project's
   override for it (200,000 tokens, under the agent's own name
   `@agentclientprotocol/claude-agent-acp`), so nothing needs asserting. First handle
   [Morning approvals](#morning-approvals): expansion precedes annotation. Live timings
   depend on the selected agent and on first-time tool/model preparation.
5. **Review it.** Confirm or correct the annotations in the Thread. When the change set is
   proposed, open it from **Input** in the Threads sidebar: the ontology diff, the few-shot example, the
   competency question, the checks. **Approve**, then **Merge this version**; if the conflict check lists
   examples that use changed terms, acknowledge them with a note.

## The saved example runs

The six files in `server/seed/rg/rg-derived/saved-runs/` are:

| File | Example |
|---|---|
| `01` | Build the annotation guideline |
| `03`, `04` | Modelling RG 3 10300058, RG 5 10500240 |
| `07` | Extraction RG 8 10801796 |
| `08` | Competency questions |
| `09` | Ontology extension proposal, left open for review |

See [campaign.md](campaign.md) for recorded outcomes. Their Thread banners and turn
entries show the recording date, agent and reported use. They are examples, not live
sessions: start a new Thread to work on your own entry. Earlier RG 6 timings (16 seconds
for annotation, roughly 4 minutes for modelling, 2.24 USD total) describe the retired
recording and are not a promise for the current matching Workflow.

**Add a run.** Finish and save (detach) a Thread, then from `server/`:

```powershell
uv run dmw-saved-run-export --thread <thread id> --email <curator> --server <origin> `
    --to seed/rg/rg-derived/saved-runs/03-<name>.json [--after-change-set <id> …]
```

`--after-change-set` names change sets the run needed that were merged before it, such as
the capability override. The file holds the Thread's log, the change sets to replay with
each changed item's exact file, the corpus keys, and when and with what it was recorded.

**How the import works.** The seed replays the change sets through the change-set API as
a curator would, then posts the recording to `POST /api/projects/{id}/threads/imports`.
The server maps the recording server's IDs (project, users, Thread, turns, collections,
documents by key and text, change sets) to its own and keeps item versions as they are.
It refuses, before writing anything, a version it does not have, a document whose text
differs, a digest that does not match its value, and a run that ends live. It writes the
entries through the Thread log, numbered 1 to n with idempotency keys and their recorded
times; a second import returns the same Thread. Imported entries set off nothing (no
annotation proposal, no knowledge data). The Thread carries `imported_example`.

**Known limits.** The model versions an imported Thread names are this project's version
at import, not the recording's (the item versions are exact). Check-run IDs inside a check
report keep the recording's values. A replayed change set does not name the imported
Thread as its origin.

## Reviewed source update (FR-CORPUS-3)

This earlier flow check used the retired XML fallback. Its comparison counts
predate milestone recovery and known-error fixes; use the
[current proposal](../../research/rgdata-proposal-2026-10-20.md) for the regenerated
JSON and the local baseline above.

On 20 October 2026, a disposable **corpus-only RG project** loaded the old JSON
and proposed all current XML documents as a `replace_all` update. It used the
application's `CorpusChangeSetService.propose_import`, the same proposal flow
called by Workflow tool output. A fictional curator read the authenticated API
review and merged its exact `reviewed_head`. This exercised the API/service flow;
it was not a connector run or browser campaign. No seed items or saved runs were
loaded, edited or replayed.

Result: **72,070 → 72,696 documents**, **626 added, 57,326 modified, none removed**.
All **14,744 unchanged document blob hashes** stayed identical. History has four
reachable versions: creation, old import, proposal and curator merge. The old
import `ce405ac9` remains readable; proposal `45556be1` was merged as `f44b9e81`,
with the old version and proposal as its two parents. Provenance carries all ten
XML digests and the RG_data revision. Repeating the same proposal is a no-op.
Hashes and parents were independently checked directly in the corpus Git store.

**Observed full-corpus times, Windows on this PC:** old import **538.8 s**;
proposal creation **442.0 s**; old-import commit to reviewed-merge commit
**508 s (8 min 28 s)**. The last figure is a Git timestamp interval, including
preparation/review/merge after the old load, not the merge API response latency.
Windows read-only Git objects interrupted cleanup before the precise monotonic
merge timing report was saved; history and successful assertions were recovered
and independently verified. The run used one full import/proposal, limits of
100,000 documents / 128 MiB, disk synchronisation **off**, and concurrent checks.
It does not replace the default seed's 37-minute measurement. The test database
and disposable Git/knowledge stores were removed; source clones and conversions
remain available for reuse.

**See what changed:**

- An import proposal, opened from **Input** in the Threads sidebar, lists
  added/modified/removed keys, character and segment counts, source digests, and the
  exact head to merge or scrap. Merged
  proposals link to current documents. This is an unpaginated change list without
  an inline old/new text diff.
- `GET /api/projects/{project}/corpus-change-sets` lists proposals;
  `GET /api/content/corpus-change-sets/{id}` shows changes and provenance;
  `POST .../{id}/merge` requires a corpus curator, reviewed head and reason.
- `GET /api/corpora/{corpus}/versions` shows history and parents;
  `GET /api/corpora/{corpus}/versions/{commit}/documents` lists exact references.
  Read both versions through `GET /api/content/documents/{reference}` or the MCP
  `read_source_text` tool. A read-only Git diff also compares stored document files.

To repeat: regenerate the current clone's `rg_json` with RG_data's patched scripts,
then convert the historical and current JSON separately; create a disposable corpus with the converter's segmentation; import
the old documents; propose the complete new records and XML provenance through
`propose_import`; review and merge its head; compare references at both commits.
The ordinary `dmw_rg.upload` imports directly and does **not** exercise review.

## Source questions for Johannes

- The [source review](../../research/rg-source-update.md) settles the old RG 10 question:
  all 5,610 old head-only entries now have regests; the final October correction fixed
  11 residual cases. All 568 RG 2 `_AM_` IDs still exist as separate entries.
- Upstream must confirm the distinct-text duplicate IDs `10600077` and `10700081`.
  Relative to the GS export, `10600677` and `10700681` are missing. The converter reports
  these collisions and retains the first occurrence; it does not rename source data.
- For the local baseline, the generic `--without-saved-runs` option retains the old
  recordings without importing them. The in-app campaign will record against the new
  source and replace the old modelling run before the default seed source changes.

## Morning approvals

The v1-parity items ([v1-parity.md](v1-parity.md)) are merged and validated, but a tool
version runs on a PC only after its owner approves it there, on the connector's approval
page or in a terminal. Existing Khaleesi
connector folders contain the model and wheel; **a fresh installation does not**.
Before the embedding steps, prepare them (SSH access to `HisQu/Embedding` required;
allow extra download time for Python 3.12, dependencies and the model):

```powershell
just embedding-model-fetch paraphrase-multilingual-mpnet-base-v2 4328cf26390c98c5e3c738b4460a05b95f4911f5
```

This builds `embedding-0.5.0` through the `tool-wheels` dependency and downloads the
pinned model into this checkout's connector data folder. Run modelling Threads under a profile with
`item_tools = "allow"` and the workspace (`annual-reports`), as the earlier modelling runs
did, since the term matcher reads the taxonomy from it.

First start the Thread and put it live. The first unapproved tool **does not run yet**:
the connector records a consent request and the step shows **Waiting for approval**. Approve it on the
connector's own approval page ([connector.md, Tool approval](../../components/connector.md#tool-approval)):

1. The connector's window prints `Approve it on this PC: http://127.0.0.1:<port>/#unlock=…`,
   a one-time sign-in link, and opens it in this PC's browser unless
   `[tool_consent.page] open_browser = "never"`. The waiting step's notice in the app offers
   **Open the approvals on** your PC, which opens the same page; on the locked page choose
   **Sign in from this PC**. `dmw-connector tools page` does the same from another terminal.
2. Check author, reviewers, runtime, dependencies, limits, model use and what it reads,
   then choose **Approve**, **Decline** or **Later**. A tool from a pinned library (in RG,
   the DMW library's matching and embedding tools) arrives with its library version:
   **Approve all** approves every tool version of that library version in one decision,
   each recorded on its own.
3. Nothing to retry: the server sends the step again every few seconds, and it runs once approved.

Only the PC owner answers, on that PC; the app and the server cannot approve. A rule in
`[tool_consent.auto_approve]` is not applied until reviews are signed; approve on the page.

**Fallback: the terminal.** In another terminal, use the same config, server origin and
`DMW_CONNECTOR_DATA_DIRECTORY` as the running connector. For the normal
`just configure-local` setup:

```powershell
$env:DMW_CONNECTOR_DATA_DIRECTORY = Join-Path $PWD '.local/dmw/connector-data'
node connector/dist/cli/main.js tools list --server http://127.0.0.1:<web-port> --config .local/dmw/connector.toml
just connector-approve-tool
```

Replace `<web-port>` with your configured web port: 5173 by default, 5199 in the
[Khaleesi setup](../2026-10-21/khaleesi-setup.md). The approval command needs a real
terminal: review author, reviewers, runtime and dependencies, then type **`y`** to
approve, `n` to decline, or Enter to decide later. Only the PC owner answers. The waiting
step runs by itself once approved. Each changed
version needs new consent. Never disable consent to rehearse. The Workflow order is:

1. **"Modelling mode: annotate and model"** on one RG entry, in this order:
   `expand_abbreviations`; then the **agent annotation turn** and **human annotation
   review**; then `match_term_candidates`. Next, **Match equivalent terms** and
   **Select similar examples** each reach `embed_units`, `vector_query`, `lexical_match`,
   `merge_rankings` in that order. Consent is per tool version, so an identical version
   already approved by the other sub-Workflow needs no second answer. Then start or
   skip `plan`, run `propose`, run the checks, start or skip `assess`, and review the
   proposed change set from **Input** in the Threads sidebar.
2. **"Check trigger coverage"** in the RG project: `check_trigger_coverage` (the new
   version); it reads the whole bound corpus once.
3. Left from the ontology move ([phase 2](ontology-move-phase-2.md#3-what-waits-for-johannes-at-the-pc)):
   `render_annotation_guideline` for the guideline rebuild, and `read_pinned_ontology_files`
   for the import Workflow.
