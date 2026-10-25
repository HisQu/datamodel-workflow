# RG seed compatibility and provenance (M3-9-C4, C5, C16)

Checked on 2026-10-25 in `wt/demo-seed`. Only disposable databases and fictional
accounts were used. Source quotations remain inside the existing seed and local
conversion outputs. The seed's stored files, pins and digests were not edited.

## C4: recordings belong to B, not A

The source commits used in the rehearsal are:

- A: `b5b325e810ce45c02a770bd26ef4c4d36f752cfa`.
- B: `915131829fbf23e5085795c224c562459624a712`.

The actual `tools/rg` converter was run on the exact Git bytes of each commit's
`rg_json/rg*.json`, extracted into disposable folders. All 29 document hashes named
by the eight recordings match B. At A, 22 of those hashes differ. This is source
text incompatibility, rather than a Q-133 layout, pin or digest error. For example,
`10300862` records `sha256:b3e23be9b22d84dac7a8d32a2d532eddb12ebfa90b413e1d01f8e5261f15cd0c`,
but A's converted text is
`sha256:5f08cb9d8796d45fce14c1378bc7ea9bb5ce753c021aec200d1c36bc6117a846`.
The server correctly refused the first affected recording with `document_differs`.

The seeder now checks the mapped corpus documents before replaying a recording's
change sets. Missing or changed documents produce an explicit `OMITTED` report
with every affected key and reason. Later compatible recordings still import.
Other API failures still stop seeding. The importer retains its existing checks.

| Recording | Keys with changed text at A; omitted there |
|---|---|
| 01, annotation guideline | None; imports |
| 03, modelling RG3 | `10300862`, `10406019` |
| 04, modelling RG5 | `10500240`, `10504307`, `10901735`, `10603158` |
| 05, modelling RG7 | `10407524`, `10412790`, `10605113`, `10700441`, `10702058`, `10702866` |
| 06, modelling RG9 | `10409028`, `10508135`, `10700441`, `10702205`, `10900631`, `10901420`, `10901735`, `10905046` |
| 07, extraction RG8 | `10801796` |
| 08, competency questions | None; imports |
| 09, RG extension | `10300690`, `10406019`, `10500240`, `10504307`, `10505982`, `10508135`, `10603158`, `10605113`, `10605564`, `10700441`, `10702866`, `10901735`, `10905046` |

**Carry-forward remains unfulfilled at A.** Recordings 01 and 08 name no corpus
documents. No entry whose text changes A→B has a compatible saved run seeded at A.
RG6 `10600302` still has no recording; its incompatible older recording was
deliberately removed earlier ([source review](../../research/rg-source-update.md#saved-runs)).
No historical run or model output was invented for this fix.

A read-only history check in a disposable local clone found no commits after B:
`git log --all 915131829fbf23e5085795c224c562459624a712..` returned no entries.
Its branch and `origin/HEAD` were B; `origin/main` was
`335bd2dcead037e54e0636458c79221afe72f275`. No remote fetch was made and the shared
repository was not changed. There is therefore no local C with which to demonstrate
a real B→C update. A live extraction at A on an entry changed by B remains a demo
preparation task for the orchestrator.

## C16: missing history is not proof of no review

The connector's terminal and approval page share `vouchOf`. Its old sentence said
“nobody reviewed it (merged without a review, or seeded)”. The exported seed
provenance records item versions and originating change sets, but contains no
author/reviewer identities or approval decisions to restore. Replaying a merge
does not create an approval decision. `item_review` consequently returns no
approving reviewers for these versions.

The display now says: “This project records no review for this version (it may have
been imported with a seed).” The web app's existing approval guidance explains the
same limitation in English and German. Approval counts, review policy, protocol
messages and local consent are unchanged. No approval is manufactured.

Options for Johannes, unimplemented:

1. **Importing curator approval.** A real, explicit review of the imported version
   could record that curator's approval. Automatically recording one during seeding
   would invent a review, so this option must never mean unconditional seed approval.
2. **Show the merger separately.** The change display could name who merged the
   imported change. That explains custody but does not establish who reviewed it;
   the merger must not silently count as an approving reviewer.
3. **External historical provenance in export/import.** Extend exports with the
   source project's author, reviewers, decision heads and provenance. Imports would
   display those as external history, distinctly from local approval decisions.
   Identity verification and whether any external review can satisfy local policy
   need Johannes's decision.

Recommendation: retain the truthful display now; pursue option 3 if preserving
historical reviews is required. It preserves the distinction between historical
evidence, project approval and the PC owner's local execution consent.

**Consent preflight proposal, connector owner:** reuse the existing consent details
and per-version decision store before queuing execution. Show the exact tool version,
author/review history, runtime, dependencies, reads and limits while waiting for
the PC owner's answer. A refusal should remain a consent outcome; a later approval
must not execute a queued turn automatically without the existing explicit start or
retry action. Version changes require the usual consent gate again. No preflight
or policy change was built here.

## C5: bind evidence, not a bare commit label

Today, `source_connections.imported_into` advances `last_imported` after a merged
corpus change set carrying server-owned `source_version` provenance. The seed's
JSON Lines import has no such provenance. Creating a connection after seeding
therefore correctly reports “imported none”. A sample is also not evidence that
the connection's entire source scope was imported.

Options, unimplemented:

1. **Import the source normally at the desired baseline.** Run the existing pinned
   converter on the hosted commit and merge its reviewed import before advancing
   the source. This already records a baseline through the normal path. It repeats
   work and can replace the small sample with the full selected source scope.
2. **Verified binding of an existing import.** Add an explicit operation that names
   the exact corpus version/import, hosted source commit, converter version and
   source/sample selection. The server must verify that converting that immutable
   selection produces exactly the existing imported records, including their
   segmentation and metadata, then record an auditable binding. A mismatch refuses
   the binding. Preserve the old import history; do not rewrite its commit or accept
   a client-supplied commit label as proof. Authorization and selection semantics
   need Johannes's decision.
3. **Carry verified source provenance with future seed imports.** Extend the seed
   preparation/import path to retain the immutable source and converter inputs and
   the sample selection, and verify them when loading. This makes future seeds
   reproducible but does not bind existing imports retrospectively.

Recommendation: option 2 for the requested existing-import use case, with explicit
sample scope. Option 1 is the available demo route until that design is accepted.
Do not write `last_imported` directly or treat the 361-document sample as a full
source baseline.

## Verification

Full sample seeds ran through the real in-process application and MongoDB on
`127.0.0.1:27074`, with separate disposable databases for A and B. Each loaded the
library history and items, RG history and items, library bindings and saved runs.
The normal deterministic sample rule plus every recording's keys produced 361
documents at A and 360 at B.

- A: success, two imported recordings and six explicit omissions.
- B: success, all eight recordings imported, no omissions.
- The two new MongoDB regression cases cover changed text and a missing key,
  continuation to a compatible recording, no replay of the omitted run's change
  sets, and the command's visible omission reason. The changed-text case first
  failed with the original 422 `document_differs`, then both passed with the fix.
- `pytest tests/seeding tests/seed -q`: 106 passed.
- Connector `npm run check`: 394 passed, one existing opt-in test skipped;
  typecheck, lint, size, provider boundary and build passed. The wording assertion
  failed against the old sentence before passing with the display fix.
- Web app `npm run check`: 562 passed; typecheck, lint, maintainability, locale
  checks and build passed. English and German were updated together and the
  translation-source marker was refreshed for this key only.
- Server ruff, format, mypy, import contracts without cache, Python-size and
  code-map checks passed. All four seed `repin.py --check` entry points passed;
  `git diff -- server/seed` was empty.
- All tool-package checks passed: ResearchSpace configuration 207 tests, RG 48,
  annual reports 36, text corpus 23 and check-engine harness 37. Generated files,
  including OpenAPI, matched their generators.

`just verify` was attempted. Its first pass stopped because this fresh worktree's
tool environments had not been installed (`ruff` was missing). After installing
those local dependencies, the remaining tool, generated-file and code-map checks
passed. The optional whole-server suite was then interrupted during the API tests
to return this completed package to the orchestrator's integration gate. No failure
had been reported before interruption; the whole-server suite is **not verified**.
Live ACP turns, external ResearchSpace/QLever/NRESE stacks and a browser rehearsal
were not run. A complete `just verify` pass is **not claimed**.

This verifies every phase of loading the RG sample, not a 72,696-document corpus
load or a live carry-forward demonstration. No model run was recorded.

## Handoff and cleanup

- `dd98de52`: C4 compatibility preflight, explicit omission report and regression.
- `849b35ed`: C16 truthful consent display and English/German guidance.
- C5 binding and C16 historical provenance/preflight remain proposals above.

Both full-seed test databases were dropped on exit. Temporary source extracts and
the history-check clone were removed by their temporary-directory contexts.
The owned `dmw-demo-seed-mongo` container was stopped and its `--rm` lifecycle
removed it and both anonymous volumes. No owned server/test process remained.
Local dependency caches and build outputs remain for integration review.

Automatic approval review rejected both recursive and individually scoped native
PowerShell deletion of the owned scratch folder with the reason “blocked by
policy”. No other deletion mechanism was attempted. The orchestrator was notified:
`C:\Users\Johannes\Documents\DMW\.local\relay2\demo-seed-scratch` remains, with an
owner/expiry file, 51 generated conversion/sample/report files and 111,830,063 bytes.
Their verification results are preserved in this report; the files need no further
use. No reclaimed-space figure is claimed for this blocked cleanup.
