# Dedicated-instance rehearsal findings, 2026-10-25

Package `demo-rehearsal`, branch `wt/demo-rehearsal`, base `5b44cb00`.
No product code was changed. No push was made. The original scripts at
`C:/Users/Johannes/Documents/DMW/.local/m39/clickpath/` were read-only.
Steps 6–7 were repeated on `0c7f0115` after provisional correction fix `643429e8`
and Q-137 (a) fixes `450ac50a` through `bfa50dae`. The worktree was clean at that
exact HEAD before starting; no dependency sync was needed.

## Video click-through, 2026-10-26: current prepared output

Owner-authorized route: normal B re-run instead of tailored narrow evidence.
No product code changed. Both prepared saved runs were shown. The B re-run,
participant confirmation, curator acceptance, two releases, real Hanna EDTF form
save, correction acceptance and ordinary ResearchSpace read-back all passed.
The current exact clicks are in the presenter's README steps 3–7.

**Finding V3-1 — content impact / B evidence comparison.** Four broad evidence
quotes in prepared A result `01a1758e-bff4-74b9-90d3-6242e1c873bf#48` span double
spaces that B normalises. The byte-exact impact report marks these whitespace-only
changes as changed: 4 changed, 5 unchanged, 4 moved, no removed anchors. All 13
belong to a mixed result; bulk carry skips the entire result by design. Reviews
offers no per-dependent/per-span decisions. Cora acknowledged the need to re-run
before merging B. Proposal: the content-impact owner should assess how to present
whitespace-only differences and provide an explicit reviewed path; do not weaken
exact evidence matching or manufacture carry decisions for changed quotes.

**UI route limit.** Fork preserves document/corpus and can refresh only model and
Workflow versions (`forkVersions.ts` and its existing contract test). Therefore
the B run started through Sources at latest B → Start a Thread → normal extraction
Workflow, not a Fork pretending to use B. The independent old A result must be
unchecked explicitly in **each** release form. This was done for versions 1 and 2.

**Finding V3-2 — extraction/model guidance and Finder configuration.** The B agent
used FCO `nameMentioned` for the people. The prepared Finder label predicates do
not include it. Abeken returned no result; Bremen's `surfaceForm` search succeeded
and its real link opened. Proposal: the owners should align name-property guidance
and configured label predicates. Neither output nor configuration was edited to
hide this difference; README uses the actually demonstrated search.

The live B turn ran once on pc2 / Codex `gpt-6.1-sol`, 01:11:17.051–01:12:54.397
UTC, **97.346 seconds**. It returned 10 statements / 16 individuals / 36 triples.
The model left widowhood, deceased status, personal diocesan affiliation and
specifically plenary remission as disclosed model gaps. Source date retained
EDTF `1451-02-26`. No completed turn was retried. No new tool approval was needed;
the prepared exact-version pc2 abbreviation approval remained in ask mode.

Video dataset `01a175c6-a784-70b0-81cb-aba8e32faa38`: v1 has 3,119 quads / 13
graphs; v2 has 3,120 / 13. The old changed A result was excluded from both.
Hanna's form submitted once, HTTP 200, delivered true. Correction
`01a175c9-57ab-74a3-bcc4-fc08f92f4a19#61` revises B's reviewed `...#58`, using its
B evidence and `.../54/entities/` root. Cora accepted it. After external generation
and installation for v2, the ordinary regest page shows only `1451-02-27`, with
author fallback, correction-Thread link and time. V1 still downloads with SHA-256
`7be8b81f72fe4feb95c002b258b840b3646476573ed0fd4bdd0c527ddb2823c8`.

Evidence is retained under `.local/video/video-mvp3/`: raw recordings, timestamped
screens/DOM text, `data-evidence.json`, `researchspace-save.json`, generator
receipts/manifests, `ordinary-readback.json`, `ordinary-provenance.json` and
`release-integrity.json`. These IDs are video evidence, not reset starting IDs.
The labelled shape fixture and external configuration caveats remain unchanged.

## Observed result

| Step | Result | Measured operations |
|---|---|---|
| 1 Workspace/two PCs | Pass in Cora-hosted scope; setup UI, distinct keys, PC 2 note recovery after restart | Normal autosave cadence 60 s; machine/account scope is C3/Q-124 |
| 2 Source update | Pass; full A baseline established through the normal import, then real A→B | B fetch 0.069 s; converter turn 5.353 s; proposal construction follows |
| 3 Diff/impact/merge/carry | Pass in UI; no changed/removed evidence requiring acknowledgement | Initial impact 2.663 s; merge 13.771 s; bulk carry 3.006 s, eleven decisions |
| 4 Live extraction/release | Pass; each model turn completed once; two accepted A results; carried result accepted | Changed `10600001`: 78.584 s; unchanged `10100001`: 85.158 s; key lookup 0.050 s |
| 5 ResearchSpace/navigation/search | Pass, with the existing labelled shape fixture | First sign-in 3.346 s; backlink 0.760 s; Finder 1.393 s |
| 6 Form/correction handoff | Follow-up PASS: real Hanna save against published carried r1 | 0.478 s; HTTP 200, delivered true; exact r1/B review input and evidence |
| 7 Accept/corrected release | Follow-up PASS: next accepted head, version 3, ordinary RS page contains only corrected date and provenance | Acceptance 0.035 s; version creation 0.194 s; export 0.637 s; read/capture 2.152 s |

The sample seed ran for about 154 s. It imported two recordings and explicitly
omitted six incompatible recordings, matching [seed compatibility](seed-compatibility.md).
The full A converter produced 72,070 documents; B produced 72,696. Both zero-error
converter executions completed once, after a consent refusal before execution.
Two abbreviation runs took 0.128 s and 0.396 s before their distinct model turns.
No completed model turn was retried.

The impact report found seven unchanged and four moved evidence anchors on the
changed entry. None changed or disappeared, so the acknowledgement UI was not
required or exercised. The entirely unchanged document needed no revision.

## M3R-1: original failure and successful follow-up

**Owners:** API composition `server/src/dmw/api/companion_proposals.py`, module C's
Thread review inputs and module D's carried result handoff. Assigned by the
orchestrator to `demo-correction`. Fixed provisionally by `643429e8`, awaiting
acceptance of the review-provenance contract. This package did not decide its
design. The failure below describes the initial dedicated rehearsal, before that fix.

Version 1 publishes accepted `01a174d8-59ef-7633-9fb0-ba0431563b47#54/r1`.
The carried result's document is
`01a174d1-0f5e-75c3-9c26-6b67fada1f79@539aeeb8469639232326129dc03ebe636d697a4e`.
`_answer_correction` forks at original Thread entry 54. The requested human review
input retains document
`01a174d1-0f5e-75c3-9c26-6b67fada1f79@84484dae09fa215b0b2317de4cec0be1d6e285eb`.
`_check_response` requires the edited result to keep the reviewed kind/versions;
therefore the carried correction fails with `output_invalid`.

Real capture `01a174e4-65b6-70c8-8783-d80ea8afbff0` is `delivery_failed`. Its fork
`01a174e4-65ec-7615-a9fd-68ccc6ec683c` waits at human request 56. No answer was
manufactured and the capture was not resubmitted.

For diagnosis only, version 2 explicitly published the original accepted A result
instead of r1. Capture `01a174e6-bf86-7118-8090-ab0fbf7c5469` delivered Hanna's real
answer `01a174e6-bfb0-7480-a91a-d4956473db38#57`, at
`2026-10-25T21:10:42.076Z`, answering request 56. Cora's attempted acceptance
correctly refused `correction_base_stale`: r1 is already the accepted head.
The diagnostic fallback is not a viable presentation route.

**Regression expectation:** save a real custom-typed field against a published,
accepted carried revision; deliver a review of that exact revision's B document
and evidence, preserve its entity root, accept as curator and export/read back
the corrected release. The original base failed at this handoff.
Do not weaken kind/version or stale-base checks, rewrite evidence to A, or accept
the older revision to get around the refusal.

### Re-run on 0c7f0115

`demo-up` restored the retained B state. The existing helper regenerated and
installed configuration from carried **version 1**, with labelled fixture graph
`urn:dmw:m39:FIXTURE:shapes` explicitly recorded under
`separately_supplied_shapes_graphs`. It did not add that graph to release members.

Hanna opened the real ResearchSpace form and changed the lexical EDTF date from
`1451-02-26` to the rehearsal value `1451-02-27`. Capture
`01a1750e-1e2b-7346-8db3-57021679083d` delivered in **0.478146 s**. The answer is
`01a1750e-1ec2-7099-a084-6959f3fa32e8#57`, authored by Hanna at
`2026-10-25T21:53:42.188Z`, answering human request 56. The requested input,
answer document and every evidence span name B document version `539aeeb…` above.
The generation facts retain exact `reviewed_output` `...#54/r1`, and entity root
`01a174d8-59ef-7633-9fb0-ba0431563b47#50` preserves the individuals.

Cora accepted that correction at `2026-10-25T21:54:35.004Z`, decision
`01a1750e-ed7c-707d-b127-84a37453a3e5`: **0.034669 s**. The API reports it as the
lineage's accepted head. The version form selected only that head and unchanged
result `01a174db-32af-77e4-9697-9e2d9da12bf8#46`; both the carried and original A
revisions were unchecked. The earlier diagnostic proposal remains pending in
history and was not accepted or deleted.

Version 3 creation took **0.194244 s**, export **0.637417 s**: 2,899 quads in
13 graphs. The helper then regenerated/installed configuration from **version
3**. The **ordinary individual page** at the existing regest IRI shows only
`1451-02-27`, with the old date absent; read plus screenshot took **2.152 s**.
The English and German property labels both display the same single date value.
The provenance line is visible, showing Hanna's user IRI
`http://localhost:5173/id/users/01a174d6-7d27-769b-9e70-e1c8b4a17ff5`, link to
Thread result `.../threads/01a1750e-1ec2-7099-a084-6959f3fa32e8/entries/57` and
time `2026-10-25T21:53:42.188Z`. It displays the user IRI, not a resolved person
name. The assertion/provenance graphs are both members; `missing_provenance_graphs`
is empty. No verification-view or SPARQL API fallback was needed for this read.

The only follow-up automation timeouts were read-only locator checks: the new
page renders the date inside a property paragraph with a line break, rather than
a standalone exact-text cell. Inspecting that DOM and matching its whitespace
resolved the observer checks. No form save, acceptance, export or model turn was
repeated because of those timeouts. Connector logs show **zero new turns** in
this follow-up, and no additional tool consent was needed.

Other findings remain at their existing owners: historian hosting C3/Q-124;
guideline/model differences C8 (observed during both live turns); reviewed shapes
C9; source binding C5/Q-139; seed review provenance/local consent preflight C16.
The Q-137/C15 ordinary-page issue now passes in the follow-up. The generated
datatype, initial sign-in target, HTML backlink, Finder, source setup and
lineage-default fixes were exercised.
Claude's login was not re-tested by a new turn; both requested real turns used
Codex. No reviewed RG SHACL success is claimed.

## Releases and read-back

Dataset: `01a174e0-4ffa-75ed-831d-c5ca79e4730b`.

| Version | Members | Quads / graphs | Package SHA-256 |
|---|---|---|---|
| 1 | Carried r1 and unchanged A result | 2,892 / 13 | `57e78e9337e4c82b4bda7df4b037b1c9db38b832f1d1a35e0f9c255aba647f20` |
| 2 | Original A result and unchanged A result; diagnostic fallback | 2,899 / 13 | `beda7d2e24995f6afe7352c94297a86ec844d054f0e1a295b595a924a6deda83` |
| 3 | Corrected carried-lineage head and unchanged A result | 2,899 / 13 | `d9bda2970e96530ab75d6ff556a358e255e851d492e3faa243dd3d0d4558869d` |

Versions 1 and 2 downloaded byte-for-byte unchanged after stopping/restarting
the stack in the first rehearsal and again after exporting version 3 in the
follow-up. The earlier native verification table reads only version 1 and still
documents its original `1451-02-26`. It is no longer a necessary fallback: the
ordinary page now reads version 3's members and shows only `1451-02-27`.

## Tool consent audit

These are all approvals made by this rehearsal, through the terminal with consent
mode **ask**. The PC owner, Johannes, subsequently explicitly consented to tool
approvals during rehearsal and video creation, including the original three, relayed by
the orchestrator. No automatic approval rule was enabled. No further approval was
made while his answer was pending.

| Tool | Exact version | Demo connector folder | UTC approval |
|---|---|---|---|
| `convert_rg_source` | `01a15f71-83d3-7424-aef1-aba9d04678f6@544c579026660d9a7235aac3102e1c9c93a2b01f` | `C:/Users/Johannes/Documents/DMW/.local/demo/pc2` | `2026-10-25T20:50:38.121Z` |
| `expand_abbreviations` | `01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585` | `C:/Users/Johannes/Documents/DMW/.local/demo/pc2` | `2026-10-25T20:55:56.407Z` |
| `convert_rg_source` | `01a15f71-83d3-7424-aef1-aba9d04678f6@544c579026660d9a7235aac3102e1c9c93a2b01f` | `C:/Users/Johannes/Documents/DMW/.local/demo/pc1` | `2026-10-25T21:01:28.761Z` |
| `convert_rg_source` | `01a15f71-83d3-7424-aef1-aba9d04678f6@544c579026660d9a7235aac3102e1c9c93a2b01f` | `C:/Users/Johannes/Documents/DMW/.local/demo/ready/pc1` | `2026-10-26T00:11:19.127Z` |
| `expand_abbreviations` | `01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585` | `C:/Users/Johannes/Documents/DMW/.local/demo/ready/pc2` | `2026-10-26T00:11:56.647Z` |

## Clean-start follow-up

Built from clean `bd23e18d` on 2026-10-26. Connector dependencies were rebuilt in
this worktree only; no product source changed. The used B database, folders and
RS volumes stayed intact until the new instance passed restoration and UI checks.
The separate database is `dmw_demo_ready_20261026` on `dmw-demo-ready-data`, under
`.local/demo/ready`.

### Why two new live runs were necessary

Native import refused the old changed-entry recording before writing anything:
five exact pins no longer resolved, including the old annotation guideline
`01a15806-d722-75c5-a78e-28c778ca98ac@7c7afc17bbe2a22c43211d854e9120a47ca6982d`.
It used outdated `hisqu.de/ontology#` terms. We did not edit recordings or replay
historical item versions into the clean instance. The orchestrator replaced the
zero-model-cost reconstruction instruction with two new live extractions using
the current seed, once each.

The clean guideline is
`01a15806-d722-75c5-a78e-28c778ca98ac@16ff594eb0f3f3e45e08df70ed56a585cd2a8721`.
Both runs used `@agentclientprotocol/codex-acp 2.2.2`, model `gpt-6.1-sol`,
connector `0.1.0`, on `ready/pc2` at A. Both human reviews were confirmed and
accepted. Threads were detached with no open turn, then exported with native
`export_saved_run` through `prepare.py export_recordings`. No completed turn was
retried. The abbreviation consent refusal executed no tool; only that unexecuted
step was retried after approval.

| Entry | Model turn UTC, 2026-10-26 | Seconds | Statements | MCP calls, old → new |
|---|---|---:|---:|---:|
| `10600001`, changes in B | `00:14:16.005`–`00:15:47.411` | 91.406 | 12, including `1451-02-26` | 41 → 37 |
| `10100001`, unchanged | `00:11:57.750`–`00:13:28.050` | 90.300 | 11 | 35 → 18 |

Calls are native recordings' `tool_call` entries. The old runs took 78.584 and
85.158 seconds: fewer calls did not reduce elapsed time here. These are two
observations, not a model benchmark. New recordings are
`.local/demo/ready/recordings/{changed,unchanged}-at-a.json`; the immutable host
archive includes them. Later resets restore the accepted state and call no model.
The earlier recordings are superseded audit evidence.

### Prepared starting point

The current RG sample was seeded at exact A with `just seed-rg`. Six incompatible
B recordings were explicitly omitted; the guideline and competency-question
recordings imported. The real source-connection Workflow converted full A
(72,070 documents, zero error findings, 3.697 s tool runtime), then its proposal
was merged in Reviews (16.232 s). The Automatic connection has upstream A and
imported A, with no pending request. No source-baseline shortcut or database edit
was used.

Both independently paired Cora connectors come online with different fingerprints.
The workspace and Automatic `rg_json` source mount are prepared. Accepted heads:

- Changed: `01a1758e-bff4-74b9-90d3-6242e1c873bf#48`, entity root `#44`, local individual `regest1`.
- Unchanged: `01a1758a-2846-768c-8a30-75d807abe9fb#31`.

The starting state has no dataset, release, B update, carry-forward revision,
Hanna correction, diagnostic proposal or rehearsal note. Steps 1–2 show prepared
setup; step 3 starts before B; step 4 can show the accepted A runs; step 5 starts
with bootstrap-only ResearchSpace; steps 6–7 start without a correction/release.
The earlier full click-through supplies end-to-end evidence. This follow-up
verified the new starting point, not another complete A→B/correction presentation
with the new outputs.

### Bootstrap and fresh browser sign-in

The approved model-only envelope is `urn:dmw:demo-bootstrap-not-a-dmw-release`,
label **demo bootstrap, not a DMW release**. It lists six current ontology modules
and contains no extraction assertions. `bootstrap.py` generated/installed pages
with separately supplied `urn:dmw:m39:FIXTURE:shapes`, `ui_languages = ["en"]`
and the label predicates. No DMW dataset version was created. QLever also holds
ResearchSpace's ordinary configuration/assets graphs. The fixture is not a release member.

Fresh-browser sign-in reproduced `http://localhost:8086/login` → 404. Cause:
Hydra's browser login URL used the API origin, and DMW returns relative `/login`.
The demo override now supplies Hydra login, consent and logout URLs on
`http://localhost:5173/api/accounts/companion/...`. The demo advertises the web
origin for pairing; its Vite wrapper forwards `/git` alongside existing API and
identifier proxies. No product fix was necessary.

A new isolated Playwright context signed Hanna in and returned to the exact
Regest target: 4.627 s initially, **1.994 s after reset**. The fresh sanitized
[bootstrap screenshot](screens/19-rs-bootstrap-signin.png) is below 110 KB.
After exporting a version, the presenter must run `generate.py <dataset> 1` and
`just rs-restart` outside DMW. Generation/installation took about 1 s in the reset
probe; restart through HTTP-ready took **12.451 s**. Repeat for the corrected
version. This is explicit preparation, not an automatic export feature.

### Complete snapshot and reset proof

The immutable snapshot was captured at `2026-10-26T00:29:04.197431Z`, in
**34.519 s**, with applications and data containers stopped. It contains:

- A native gzip Mongo dump of `dmw_demo_ready_20261026`, plus a stopped raw archive
  of the complete `dmw-demo-ready-data` volume.
- The complete `ready` folder: repositories, knowledge store, uploads, search
  indexes, source clone, both connector folders/caches, configuration and recordings.
- Generated ResearchSpace configuration/templates, bootstrap and local identity
  files, copied without displaying credentials.
- Stopped RS runtime, QLever and Hydra/PostgreSQL volume archives.

Artifacts and SHA-256 manifest live outside the restored tree at
`.local/demo/ready-snapshot`, approximately 744 MiB compressed. Reset verifies
all hashes, refuses missing/unowned/shared resources and linked paths, normally
stops the processes, replaces every persisted domain, then recreates RS containers
to apply restored environment files. It starts and checks DMW, web, both connectors,
ResearchSpace, Hydra and QLever. A lifecycle lock serializes commands; a partial
restore marker blocks ordinary startup until reset succeeds.

The destructive probe created a real dataset, version and export of the new A
results (**3,180 quads / 13 graphs**), installed its configuration, changed the
source clone to B, added an unknown Mongo collection, extra host/repository/PC
files and markers in all four volumes, and recreated Hydra with the wrong login
origin. Both clean-state/removal checks failed before reset. After reset they
passed: no dataset/release/assertion graphs, A restored, both accepted results
unchanged, every marker and unknown collection gone, and Hydra uses `:5173`.
The original used project, dataset and correction Thread return 404. Fresh RS
sign-in passed again.

Successful reset plus startup took **43.330 s**; ordinary startup **22.446 s**;
normal shutdown **4.927 s**. Read-only Git pack files stopped one restore safely.
A test reproduced this Windows behavior; deletion now clears only that read-only
attribute at verified owned paths. Locked/inaccessible files still fail.
Four safety tests pass, with red checks before/without each fix: root junction
protection, nested junction archive refusal, corrupt backup refusal under Python
`-O`, and removal of owned read-only Git objects. Three independent review rounds
ended with no substantive finding. The final reviewer did not independently rerun
the live proof.

OS-keychain device keys and agent logins remain external prerequisites. Reset
never reads/exports them or moves canonical paths. If those credentials are
deleted, the PC owner must pair/sign in again; directory archives cannot recreate
them. Video uses a separate instance and must not feed data into this snapshot.

### Verification and cleanup of the clean instance

Passed: real cross-domain contamination/reset proof; fresh Playwright sign-in
before/after reset; A and 72,070 documents; two distinct online connector keys;
current guideline; exactly two accepted reviewed results; no open extraction turn;
no datasets/releases/correction data; bootstrap manifest and absence of extraction
graphs; old used IDs return 404. The source clone already contains A and B;
presentation advances its local main ref, without pulling its original clone remote.

Four safety tests, Python compilation, scoped script Ruff (`E,F,I,UP`) and formatting,
PowerShell parser, Node syntax checks, `just check-python-size`, `just check-code-map`
and `git diff --check` pass. Full `just verify` refused because no disposable
`DMW_TEST_MONGO_URL` was supplied. The retained demo database was never substituted
for a disposable test database; the product suites were not rerun for these
machine-local lifecycle helpers. A full server-policy Ruff invocation is not a
passing check for these standalone scripts; the scoped script check is the one
reported here. No push was made.

After successful restoration and fresh UI checks, removed the old used Mongo
container and `dmw-demo-data`, plus `dmw-rs-runtime-data`, `dmw-rs-qlever-data`
and `dmw-rs-hydra-db-data`. Their measured file sizes total **277,209,315 bytes**.
Removed the old repositories, source clone, converter output, knowledge/indexes,
connector folders and generated used configuration: **1,686,669,014 host file
bytes**. These are logical sizes; shared Git hardlinks mean physical free-space
recovery can be smaller. The old two device keys were deleted through the native
connector `forget` command, scoped to the exact old folders and `:8086` origin.
The clean keys on `ready/pc1`, `ready/pc2` and `:5173` remain paired.

Structured earlier receipts, native superseded recordings and immutable release
packages moved to `.local/demo/evidence/earlier-rehearsals` for audit. Active data,
the ready snapshot, cached images, dependencies/wheels and the worktree remain
for tomorrow. No Docker prune or unrelated resource cleanup was used.

The final state is reset and stopped. `demo-up` brings back the clean A instance,
both paired connectors and the bootstrap ResearchSpace/QLever/Hydra stack.
`demo-reset` always restores that point before starting. The full new-output
A→B/correction presentation and video remain for the separate video package;
human-edit validation and seed format v2 were not required by this snapshot brief.
The final public launcher smoke repeated reset/start in **52.349 s**, then stopped
everything again. A Mongo-only read-back confirmed zero datasets, versions or
captures, four extraction records, five Threads and the original seven turn
records, with no reset-probe collection. Mongo was stopped normally afterward.

## Verification and retained evidence (earlier rehearsals)

One headless Chromium, isolated Cora/Hanna contexts, serial connector turns. The
first harness was copied before edits. Screenshots show fictional accounts or
mask the ResearchSpace navbar's opaque subject. Every current PNG is under 110 KB.

Lifecycle review found and corrected startup/readiness, process ownership,
graceful connector shutdown, stale command-file and Windows PowerShell array
issues. Review follow-up identified concurrent start and early-cancellation risks;
the wrapper now serializes lifecycle commands, registers children before waiting
for readiness and retains a stop request until the connector hub has started.
The final status/check results are reported with the package commit.

The third review's remaining findings were fixed at the wrapper level: `down`
reconciles the interpreter PID against the exact demo command and creation time;
the connector latches hub startup independently of rotating logs; process-stop
exceptions are collected per process. A simulated stale launcher registry and
rotated active logs exercised shutdown directly. The first launcher-recovery test
exposed a local/UTC comparison error and left the server running; after converting
both timestamps to UTC, the same recovery passed and stopped the exact interpreter.
Both connectors stopped and released their locks after rotation. Original log
files were restored with shutdown events appended. Three review rounds were used.

Observed checks: full stop/start retained B's imported cursor, two online devices,
both package byte digests and ResearchSpace scoped read; duplicate up refused
without a registry change; an overlapping lifecycle command was refused by the
lock; graceful down removed connector locks; repeated down succeeded. Initial
empty-registry down failed before the array fix and passed afterwards.
`just verify` was attempted and refused at its required `DMW_TEST_MONGO_URL`
precondition. The dedicated demo database was not offered to the test suite.
No whole-project verification pass or extra live verification turns are claimed
for these local scripts/docs. Code-map, Python-size, script syntax and screenshot
size checks passed. No product behavior fix is claimed by this package.

Local evidence remains under `.local/demo/`: `seed.log`, `ids.json`,
`turn-timings.json`, `http-timings.ndjson`, `impact-b.json`, `carried-result.json`,
`carried-correction-finding.json`, both `researchspace-save*.json`,
`correction-thread-answer.json`, `integrity.json`, `consents-approved.json`, the
two recording exports and generated configuration inputs. These support the
planned correction/reset follow-up. Local dependency caches and source/conversion
data are retained for that planned reuse.

Cleanup retains the stopped MongoDB container and named volume, both paired
connector folders, DMW repositories and all RS data/config. It removes only owned
obsolete scratch. The obsolete form screenshot (22,336 bytes) and script bytecode
(3,954 bytes) were removed: **26,290 bytes reclaimed**. No Docker prune or other
owner's resource was touched. The final package report records stopped processes
and containers.


Follow-up evidence under `.local/demo/`: `followup-researchspace-save.json`,
`followup-correction-thread.json`, `followup-correction-result.json`,
`followup-correction-accepted.json`, `followup-version-defaults.json`,
`followup-version-3.json`, `followup-rs-ordinary-read.json`,
`followup-integrity.json` and `followup-http-timings.ndjson`. The two superseded
blocked/union screenshots were removed and replaced by the corrected-release and
ordinary-page screenshots. All current PNGs remain below 110,000 bytes.

At the end of the follow-up, Chromium, both connectors, DMW, web and the RS stack
were stopped through the existing helpers. No demo listener remains; MongoDB and
all volumes/folders remain in place. `demo-up` brings back the used three-version
B state with version 3's release-scoped ResearchSpace configuration. No reset,
new model turn, further tool approval or product-code edit was made. This was a
UI rehearsal plus docs/screenshots update, not a whole-project verification run.

Final shutdown inspection found MongoDB exited 137 after Docker's default
ten-second stop window. It was not OOM-killed; its WiredTiger log confirmed the
shutdown checkpoint had completed. The lifecycle helper now gives only MongoDB
60 seconds. A Mongo-only recovery/ping and stop through the helper then passed:
exit 0, OOM false, container stopped. No DMW/web/connector or model was restarted
for that check. Receipt: `.local/demo/followup-shutdown.json`.
