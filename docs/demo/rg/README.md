# The RG project: walkthrough

A project on the **Repertorium Germanicum** (RG), set up in about half a minute: the real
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

The project is MVP 1's generic processes plus bindings, nothing else. No server, connector
or web app code knows the RG.

| Generic (MVP 1's items, unchanged) | Bound to RG |
|---|---|
| Workflows, steps, prompts, tools, skills | — |
| Label list | v1's 9 core labels |
| Annotation guideline | v1's guideline; "Build the annotation guideline" makes its successor |
| Few-shot pool | v1's worked example RG 1 10100377, plus reviewed modelling runs |
| Abbreviation table | v1's 561 RG abbreviations (Embedding package) |
| Ontology | core ontology `core@d9cb1be6`, six modules |
| Shapes | **none**: the core ontology has no SHACL shapes at that commit, so the check step runs consistency and competency questions only. Johannes is asked whether shapes exist elsewhere; if not, a later run can propose initial shapes as a change set. |
| Embedding model for few-shot selection | `paraphrase-multilingual-mpnet-base-v2` (v1's index `paraphrase-multilingual-mpnet_resolved`), bound once the selection items are authored in the app |
| Corpus and segmentation | RG 1 to RG 10 from `HisQu/RG_data`, `head` and `subentry` segments |
| Reference only | the historians' taxonomy (v1 `main@1390cd8`), bound by nothing |

## Set up

1. **Choose the source.** The seed's default remains the read-only historical clone,
   `../legacy/corpus/RG_data` at `19056a1`, because the saved modelling run needs that
   text. The current source is a separate clone at `335bd2dcead037e54e0636458c79221afe72f275`.
   From `v2/`, prepare the current XML and deterministic sample with:

   ```powershell
   git clone git@github.com:HisQu/RG_data.git ..\components\RG_data  # once
   $env:RG_DATA_DIRECTORY = (Resolve-Path ..\components\RG_data).Path
   uv run --directory tools/rg --project ../../server python -m dmw_rg.prepare `
       --rg-data "$env:RG_DATA_DIRECTORY" --work-directory ../../.local/rg-source-update `
       --include-keys-from ../../server/seed/rg/rg-derived/saved-runs
   ```

   A fresh clone elsewhere works the same way: set `RG_DATA_DIRECTORY` to its root.
   Both `just seed-rg` and `just seed-rg-full` read that variable. `prepare` now prefers
   unified XML, while old clones use JSON; changed source digests/revisions invalidate
   the conversion cache. Current output is 72,696 documents, with 361 in the sample.
   **The saved modelling run for `10600302` cannot import against the new text.**
   Do not run the complete seed against this source until the parent resolves that
   historical run; [the source review](../../research/rg-source-update.md#saved-runs)
   records its exact version and old/new hashes. No saved run or process item was changed.
   Remove the variable to use the historical seed: `Remove-Item Env:RG_DATA_DIRECTORY`.
2. **Start a stack** and set up the first administrator (the repository README, "Set up"
   and "Run"), or use the runbook in [../2026-10-21/RUNBOOK.md](../2026-10-21/RUNBOOK.md).
   That administrator is the curator account the seed and the campaign use.
3. **Load the project:**

   ```powershell
   just seed-rg <curator email>                    # 360 entries, both example Threads
   just seed-rg <curator email> RG --server https://dmw.example.org   # any server origin
   just seed-rg-full <curator email>               # all 72,070 entries
   ```

   It asks for the password (or reads it with `--password-stdin`). It converts RG_data
   once into `.local/dmw/rg-import/`, writes the sample, creates the project "RG", imports
   the corpus in chunks of 2,000 entries, merges the 41 items as one change set, then
   replays and imports the saved runs. Running it again changes nothing. A larger sample:
   `just rg_per_volume=200 seed-rg <email>` (or `RG_SAMPLE_PER_VOLUME`).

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

**Times on this PC** (Windows 11, local MongoDB in Docker, 2026-10-20):

| Step | Time |
|---|---|
| Convert RG 1 to RG 10 (72,070 entries, 152,610 subentries) | 4.5 s |
| `just seed-rg` on an empty database: conversion, sample, items, 360 entries, 2 saved runs | 33 s |
| Again on the loaded project (nothing changes) | 14 s |
| `just seed-rg-full` on an empty database: all 72,070 entries in 37 imports, items, 2 saved runs | 37 min (2,236 s) |

The full import is slow because the server syncs every stored document to disk: 14 ms per
document on Windows, against 1.6 ms without the sync. Writing an import's documents as one
Git pack would sync once ([roadmap inputs](../../roadmap-inputs.md), content).

## Walkthrough

| Step | What you do | Time | Cost |
|---|---|---|---|
| 1 | Open the project | seconds | none |
| 2 | See the corpus and an entry with its segments | seconds | none |
| 3 | Open the saved example Threads | a minute | none: nothing runs |
| 4 | Run one modelling turn live on a new entry | about 5 minutes | about 2 to 3 USD of Claude Code use |
| 5 | Review the change set | 5 minutes | none |

1. **Open the project.** Sign in, choose **RG** under *Project*.
2. **The corpus.** *Sources* lists *Repertorium Germanicum* with its documents, one per
   Petentenvita, named by RG key. Open one: the full text, the volume as metadata, and the
   segments `head` and `subentry.1`, `subentry.2` …
3. **The saved example Threads.** *Threads* lists two Threads marked "Saved example run,
   recorded … with …": they were recorded once on a disposable stack with Claude Code and
   imported by the seed; no model ran when you loaded them.
   - *Build the annotation guideline (RG core labels)*: a tool step, no prompt, writes the
     guideline from v1's 9 labels and the core ontology and proposes it; the change set
     was merged. No trigger examples yet: no class of the core ontology has an
     `rg:stringInRG`.
   - *Modelling mode: RG 6 10600302*: the abbreviations are written out, Claude Code
     annotates the entry (18 annotations), a curator confirms them with a comment, Claude
     Code models the entry with the ontology-lookup skill and proposes one change set (the
     entry as a few-shot example, a competency question, new terms `Petition`, `Death`,
     `Vacancy`, `hasDate`, `locatedIn` and others), and the checks pass. The curator
     acknowledged the conflict findings (examples that use the extended terms) and merged
     it. Few-shot examples come from the lookup skill by tag, not by similarity yet.
4. **Run one modelling turn live.** Pair the connector (`just connector-pair`, then `just
   connector-run`), open an entry from *Sources*, **Start a Thread with this document**,
   choose *Modelling mode: annotate and model*, and **Go live** on Claude Code. Claude
   Code does not report its context size; the seed's modelling run brought the project's
   override for it (200,000 tokens, under the agent's own name
   `@agentclientprotocol/claude-agent-acp`), so nothing needs asserting. The annotate turn
   takes about 20 seconds, the modelling turn about 4 minutes.
5. **Review it.** Confirm or correct the annotations in the Thread. When the change set is
   proposed, open it under *Reviews*: the ontology diff, the few-shot example, the
   competency question, the checks. Approve and merge; if the conflict check lists
   examples that use changed terms, acknowledge them with a note.

## The saved example runs

| Run | Recorded | Turns | Cost |
|---|---|---|---|
| Build the annotation guideline | 2026-10-20, connector 0.1.0 | one tool step (0.5 s) | none |
| Modelling mode: RG 6 10600302 | 2026-10-20, Claude Code (claude-agent-acp 0.93.0, its default model), connector 0.1.0 | expand (0.5 s), annotate (16 s), propose (4 min), checks | 2.24 USD as Claude Code reported it: annotate 0.48, propose 1.77 |

**Still to record:** an extraction run and a competency-question run wait for the generic
prompts that name the corpus through a binding (their prompts still say "an invented
register"), and the modelling run with similarity-based few-shot selection and
equivalent-term candidates waits for those items; all are authored in the app first
([campaign.md](campaign.md)).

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

- **Reviews** lists import proposals with added/modified/removed keys, character
  and segment counts, source digests, and the exact head to merge or scrap. Merged
  proposals link to current documents. This is an unpaginated change list without
  an inline old/new text diff.
- `GET /api/projects/{project}/corpus-change-sets` lists proposals;
  `GET /api/content/corpus-change-sets/{id}` shows changes and provenance;
  `POST .../{id}/merge` requires a corpus curator, reviewed head and reason.
- `GET /api/corpora/{corpus}/versions` shows history and parents;
  `GET /api/corpora/{corpus}/versions/{commit}/documents` lists exact references.
  Read both versions through `GET /api/content/documents/{reference}` or the MCP
  `read_source_text` tool. A read-only Git diff also compares stored document files.

To repeat: convert the historical clone's `rg_json` and current clone's `rg_xml`
separately; create a disposable corpus with the converter's segmentation; import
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
- The parent decides how to preserve or replace the modelling saved run's old document
  version before making the updated source the default for the complete seed.
