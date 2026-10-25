# Dedicated-instance rehearsal findings, 2026-10-25

Package `demo-rehearsal`, branch `wt/demo-rehearsal`, base `5b44cb00`.
No product code was changed. No push was made. The original scripts at
`C:/Users/Johannes/Documents/DMW/.local/m39/clickpath/` were read-only.
Steps 6–7 were repeated on `0c7f0115` after provisional correction fix `643429e8`
and Q-137 (a) fixes `450ac50a` through `bfa50dae`. The worktree was clean at that
exact HEAD before starting; no dependency sync was needed.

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
approvals during rehearsal and video creation, including these three, relayed by
the orchestrator. No automatic approval rule was enabled. No further approval was
made while his answer was pending.

| Tool | Exact version | Demo connector folder | UTC approval |
|---|---|---|---|
| `convert_rg_source` | `01a15f71-83d3-7424-aef1-aba9d04678f6@544c579026660d9a7235aac3102e1c9c93a2b01f` | `C:/Users/Johannes/Documents/DMW/.local/demo/pc2` | `2026-10-25T20:50:38.121Z` |
| `expand_abbreviations` | `01a15806-d722-75c5-a78e-28c1322e487b@7099b7a0df9a8e294f77fe395cda63ef20cc8585` | `C:/Users/Johannes/Documents/DMW/.local/demo/pc2` | `2026-10-25T20:55:56.407Z` |
| `convert_rg_source` | `01a15f71-83d3-7424-aef1-aba9d04678f6@544c579026660d9a7235aac3102e1c9c93a2b01f` | `C:/Users/Johannes/Documents/DMW/.local/demo/pc1` | `2026-10-25T21:01:28.761Z` |

## Clean-start follow-up

No A mongodump was taken before advancing. Current B data must remain in place
for further preparation. **No working `demo-reset` or ready snapshot is claimed
yet.** Steps 6–7 now pass, but the orchestrator explicitly deferred reset work
until the rebuilt RG guideline and human-edit validation fixes land, followed by
an explicit go. No reset construction was attempted in this follow-up.

Both actual A runs were exported with the native `dmw-saved-run-export`, after
detaching their completed Threads, to:

```text
C:/Users/Johannes/Documents/DMW/.local/demo/recordings/changed-at-a.json
C:/Users/Johannes/Documents/DMW/.local/demo/recordings/unchanged-at-a.json
```

They retain the original `@agentclientprotocol/codex-acp 2.2.2`, model
`gpt-6.1-sol`, connector `0.1.0`, entries, quotes and timestamps. Both export zero
change sets. Native saved-run import validates their documents against A. Import
them as recordings, then make explicit curator acceptance decisions; do not
invent fresh live provenance or run the models again. Rebuild model cost is zero.
For comparison, two fresh live runs tonight cost 163.742 seconds of model time;
those measured outputs, rather than a time guarantee, are retained.

The agreed clean preparation is:

1. Stop the used instance and preserve it for the fix re-run. Use a new dedicated
   database/volume and isolated filesystem root for reconstruction, never a real
   data database. Do not replace the used folders' scoped keychain identities.
2. Set a dedicated RG clone to exact A and run `just seed-rg` with fictional Cora
   and Hanna. Use the real identity/pairing screens for two independent connector
   folders. Keep consent mode ask and approve only the exact tools under Johannes's
   recorded authorization. Establish the full A baseline by the normal converter
   import and Reviews merge, retaining source provenance.
3. Import the two retained recordings through `seed_saved_runs` / the normal
   `/projects/{project}/threads/imports` path with the newly seeded content/corpus
   mappings. Verify document hashes and explicitly accept the reviewed outputs.
   Verify both connector identities and note recovery. No dataset release yet.
4. Keep the source at A; no B update or rehearsal/video output belongs in this
   clean point. Stop the whole instance, then capture a consistent Mongo dump,
   all DMW repositories/knowledge/uploads/config, both connector folders and the
   ResearchSpace runtime, QLever and Hydra data/config. Document the scoped OS
   keychain dependency; directory copies cannot recreate private device keys.
5. Implement `demo-reset` to stop the instance and restore **all** those captured
   domains, replacing intervening rehearsal data completely, then restore the A
   source ref. It must preserve the immutable snapshot and refuse a missing or
   incomplete snapshot. Check restoration after deliberately making a fictional
   change in every data domain, not just after a database change.
6. Record video on a separate instance, then reset the demo. Rehearsal/video
   captures, corrections, releases and connector/RS changes must not survive reset.

Do not hand-edit the current database back to A or call a Mongo-only restore a
complete reset. No reset script stub was shipped as though it worked.

## Verification and retained evidence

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
