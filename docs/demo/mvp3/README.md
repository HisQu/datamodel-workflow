# MVP 3 presenter's walkthrough

The full click-through passed on 2026-10-25, with steps 6–7 repeated after the
correction and Q-137 fixes. The clean starting point was rebuilt from `bd23e18d`
on 2026-10-26 with the corrected RG guideline and two new accepted A extractions.
**Reset now restores the complete prepared state.** The labelled shape fixture
remains necessary. The older screenshots and operation timings below document
the earlier click-through; the clean-start checks and fresh sign-in are recorded
in [the findings](rehearsal-findings.md#clean-start-follow-up).

All accounts are fictional. RG passages are published source text. Changing
`1451-02-26` to `1451-02-27` is a rehearsal value, not a historical correction.

## Presenter's checklist

From PowerShell, before presenting or after any rehearsal, run:

```powershell
& C:\Users\Johannes\Documents\DMW\.local\demo\demo-reset.ps1
```

`demo-reset` verifies the immutable snapshot, stops the instance, restores it and
starts it. Measured **43–52 seconds**, including startup; allow one minute. It
removes intervening demo data. To continue an existing session, use `demo-up`:

```powershell
& C:\Users\Johannes\Documents\DMW\.local\demo\demo-up.ps1
# At the end:
& C:\Users\Johannes\Documents\DMW\.local\demo\demo-down.ps1
```

The implementation is [demo.ps1](../../../scripts/demo/demo.ps1). `demo-up`
starts MongoDB, ResearchSpace/QLever/Hydra/gateway, one DMW server, one web server
and both paired connectors, and checks their readiness: **22 seconds** measured.
It resumes the current state. `demo-down` closes connectors normally, stops
web/server and containers, and preserves data: **5 seconds** measured.
**Do not use `just rs-down`: it deletes ResearchSpace volumes.**

Open <http://localhost:5173>, choose **RG**, and sign in as
`cora.curator@example.invalid` or `hanna.historian@example.invalid`. Their fictional
demo password is `correct horse battery staple`. ResearchSpace is
<http://localhost:10217>. Keep Cora and Hanna in separate browser contexts.

After reset, the source and imported baseline are at A, all **72,070 documents**
are present, the workspace/mount and two Cora-owned connectors are prepared,
and the two reviewed live extractions are accepted. There are **no datasets,
releases or corrections**. Show the saved runs rather than paying for another
extraction. Their current IDs are in `.local/demo/ready/ids.json`.

ResearchSpace initially uses `urn:dmw:demo-bootstrap-not-a-dmw-release`, labelled
**demo bootstrap, not a DMW release**. It contains ontology/model graphs and
configuration, with no extracted instances. Fresh Hanna sign-in through
`:5173/login` returned to the exact class page in **1.99 seconds after reset**
([screen](screens/19-rs-bootstrap-signin.png)).

After step 4 exports version 1, prepare its ResearchSpace configuration **outside
DMW**, from this worktree. Copy the dataset UUID from its DMW URL:

```powershell
$datasetId = 'paste the dataset UUID here'
& server\.venv\Scripts\python.exe scripts\demo\generate.py $datasetId 1
just rs-restart
```

Generation/installation took about **1 second**; restart to HTTP-ready took
**12.45 seconds**. Allow 15 seconds, then open the resource in ResearchSpace.
Repeat with version 2 after the correction. Exporting alone does not switch the
installed configuration. The clearly labelled date shape is supplied separately
to the generator; it is absent from dataset packages. This is the remaining C9
fallback, not a reviewed RG SHACL demonstration.

The dedicated resources are MongoDB `dmw-demo-mongo` (`dmw.owner=demo`, 1 GiB/one
CPU, loopback **27080**, named volume `dmw-demo-ready-data`), database
`dmw_demo_ready_20261026`, DMW server **8086** and web **5173**. Configuration,
repositories and the independent `pc1` / `pc2` connector folders live under
`C:/Users/Johannes/Documents/DMW/.local/demo/ready/`. The snapshot is outside it,
at `.local/demo/ready-snapshot/`. Reset replaces the full DMW database, repositories,
knowledge/uploads/config, both connector folders, source clone and all RS/QLever/
Hydra data and generated configuration. Device credentials remain in the Windows
keychain, scoped to the exact connector paths. Do not move these folders or delete
their keys: keys and agent logins are external prerequisites, not snapshot files.
The three clean RS volumes are `dmw-demo-ready-rs-data`,
`dmw-demo-ready-qlever-data` and `dmw-demo-ready-hydra-data`, Compose project
`hisqu_datamodel`. The launchers need this worktree and its dependencies at
`C:/Users/Johannes/Documents/DMW/.local/wt/demo-rehearsal`.

## Steps 1–7

Times are observed operation times, excluding explanation. The two live model
runs were prepared at A before advancing the source. For a short presentation,
show those saved runs and their provenance.

### 1. Workspace and two PCs — PASS in the Cora-hosted scope

Show **Profile → Connectors**: **Clickpath pc1** and **Clickpath pc2** are both
online with different fingerprints ([screen](screens/01-connectors.png)). They
are isolated installations on one PC, not two physical machines. Both belong to
Cora; the historian-owned hosting scenario remains Q-124/C3.

In **Sources → Set up sources and workspace**, show the prepared workspace,
`RG demo` source and `rg` mount (`rg_json`, Automatic). Do not create duplicates.
The audience sees the setup screens and two independent installations (C1/C2).

In the earlier rehearsal, PC 1's fictional `work/notes.md` autosaved on the normal
**60-second cadence**; PC 2 recovered it after restart without revoking PC 1.
The clean point contains no rehearsal note. Allow a minute if showing this live.

### 2. Source connection and automatic update — PASS

In the setup panel, save the mirror URL
`C:/Users/Johannes/Documents/DMW/.local/demo/ready/RG_data`, branch `main`, then **Fetch
saved mirror**. A is `b5b325e810ce45c02a770bd26ef4c4d36f752cfa`. Connect
**Repertorium Germanicum** to **Update the source**, policy **Automatic**.
Cora hosts its update Threads. Full A is already converted and merged through
this connection; show **Up to date** before advancing (C5/Q-139).

Advance only the dedicated clone to B, then click **Fetch saved mirror** once:

```powershell
git -C C:\Users\Johannes\Documents\DMW\.local\demo\ready\RG_data checkout -B main 915131829fbf23e5085795c224c562459624a712
```

Earlier measured operations:
**0.07 s**. The automatic Thread converted **72,696 documents**, zero error
findings; its connector turn took **5.35 s**, followed by proposal construction.
Open the Thread to show the commit/converter ([screen](screens/03-update-thread.png)).
The connection now shows upstream B and imported B ([screen](screens/02-source-connected.png)).

If an exact tool version has not run on that PC, its owner answers the local
consent prompt, then uses **Run again** for that unexecuted step. Completed turns
are never retried. In the clean snapshot, the converter is approved on PC 1 and
the abbreviation tool on PC 2. If a tool is routed to another PC, that PC's owner
must approve its exact version in ask mode before retrying the unexecuted step.

### 3. Reviews, diff, impact and carry-forward — PASS; acknowledgement not applicable

Open **Reviews → Update the corpus from the source (72696 documents)**.
For `10100193`, choose **Inspect segments**, then expand **head**
([screen](screens/04-regest-diff.png)). Full A→B has 626 additions, 57,313 changes,
14,757 unchanged documents and no removals.

Scroll to **Impact on saved runs and other dependents**. In the earlier run,
this took **2.66 s** and found
**seven unchanged and four moved anchors**, none changed or removed. Entry
`10600001` changes, but the extraction's quotes survive. No acknowledgement
checkbox is required in this case; this rehearsal did not exercise that checkbox.

Enter a reason and click **Merge: new corpus version** once: **13.77 s**. Then
**Carry forward unchanged and moved anchors**: earlier **3.01 s**, eleven decisions
applied ([screen](screens/17-impact-carry.png)). In **Data → Proposed**, review
the **Carried forward** result and merge as Cora. The new prepared changed result
has twelve statements; impact counts can differ from the earlier recording.
The unchanged document's
accepted result needs no revision. No API fallback was used.

### 4. Extraction, acceptance, release and export — PASS

The clean point includes these real Codex / `gpt-6.1-sol` runs at A:

| Entry | Live time | Accepted result |
|---|---:|---|
| `10600001`, changed by B | 91.41 s | Twelve statements, including EDTF `1451-02-26` |
| `10100001`, unchanged | 90.30 s | Eleven statements |

They supersede the earlier recordings, whose annotation guideline used outdated
`hisqu.de/ontology#` IRIs. Native import refused the old missing pins; those files
were not edited. The orchestrator authorized these two new live runs with the
rebuilt guideline, once each. Calls fell from 41 to 37 and 35 to 18 respectively;
elapsed time increased slightly. Later resets run neither model again.

From a source choose **Start a Thread with this document → Extraction: extract
instance data**. Exact-key search found `10600001` in **0.05 s**: add it and remove
the initial entry. Choose **Go live → Clickpath pc2 → Codex → 6.1 Sol → Put live**
([screen](screens/05-live-codex.png)). The first abbreviation consent stopped
before execution; only that unexecuted step was retried after local approval.
Confirm the human review, inspect **Data / ABox**, then merge as Cora
([screen](screens/06-abox-review.png)).

Create dataset **MVP 3 - RG demo 2026-10-26**. The version form selects the
carried and unchanged accepted heads, leaving the earlier A revision unchecked
(C14). Export **Version 1 → ResearchSpace QLever → Export**
([earlier screen](screens/07-release-export.png)). The reset test exported the two
new A results successfully (3,180 quads / 13 graphs), then removed that test release.
Wait for the new version's
row before Export; an early automation click tonight harmlessly exported version
1 again while version 2 refreshed. No completed model turn was replayed.

### 5. ResearchSpace pages, sign-in, backlink and Finder — PASS; shape fixture remains

Use DMW's **Open in ResearchSpace**. Hanna's first sign-in restored the exact
target in **3.35 s**. Show the **Regest** class ([screen](screens/08-rs-class.png))
and regest individual ([screen](screens/09-rs-individual.png)).

The class's **Open in DMW** opens its exact pinned model-item HTML page in
**0.76 s** ([screen](screens/18-dmw-backlink.png)). In ResearchSpace choose
**Search resources**, type **Abeken**, press Enter: **Abeken Melsinghes** appears
in **1.39 s** ([screen](screens/15-rs-search.png)). The local label configuration
includes `rdfs:label`, FCO `surfaceForm` and `variantNameForThePerson`, which this
release uses. No keyword-query API fallback was needed.

**Remaining fallback, C9:** RG has no reviewed shapes. A clearly labelled fixture
shape supplies the date field only to the configuration generator and is absent
from dataset packages. This does not demonstrate reviewed RG SHACL acceptance.
Configuration installation remains a local preparation step.

### 6. Hanna's EDTF save on carried r1 — PASS

As Hanna, choose **Open form** on the regest. The generated field loads
`1451-02-26`; enter the fictional `1451-02-27` and **Submit proposal**
([screen](screens/10-rs-form.png)). The generator preserves EDTF without a
handwritten datatype workaround (C10).

Before this step, generate configuration from **version 1** and restart
ResearchSpace, as in the checklist. This publishes the accepted carried result r1.
Expect the correction to review r1's own B document and evidence. The earlier
follow-up verified this real form handoff: HTTP 200, delivered true in **0.478 s**.
The clean point contains no correction; the audience sees Hanna make it live.

### 7. Correction acceptance, corrected release and ordinary-page read-back — PASS

In **Data → Proposed**, open Hanna's result and **Open in the Thread**. The
**Correct knowledge data** Thread records her answer to the correction request
with her generation time ([earlier screen](screens/12-dmw-step-answer.png)).
Its proposed ABox contains
`1451-02-27`, using the carried result's B evidence and original individual IRIs.

As Cora, click **Merge into the project's knowledge data**, confirm once, and wait
for **Accepted**: **0.035 s**. This becomes the lineage's next accepted head.
In the dataset, the new version form selects this head and the unchanged-entry
result; the carried r1 and original A results are unchecked automatically.

On a fresh demo, create **version 2 with 2 results**. The earlier used instance's
equivalent release was version 3: **0.194 s**. Open the new version's **Export**
and send it to ResearchSpace: earlier **0.637 s**
([screen](screens/13-corrected-release.png)). Install the generated configuration
from the corrected version, then `just rs-restart`, before reading it in
ResearchSpace. One installed configuration
selects one publication; exporting alone does not switch that configuration.

Open the **ordinary regest individual page**. It shows **only `1451-02-27`**, with
no `1451-02-26`; no verification-table fallback is needed
([screen](screens/14-rs-ordinary-corrected.png)). Read and screenshot took **2.15 s**.
The provenance line shows the author, corrected Thread result link and generation
time; the current generator uses a readable user fallback and date. The assertion
and provenance graphs are both release
members, and the generator reports no missing provenance graphs.
The earlier rehearsal verified both older releases retained their original digests.
Q-137 (a) is exercised in the ordinary page, without deleting older release data.

## Evidence and follow-up

[Rehearsal findings](rehearsal-findings.md) records the owner/proposal, consent
audit, complete reset verification and cleanup. The [first rehearsal](first-rehearsal.md)
retains C1–C17's original findings; [seed compatibility](seed-compatibility.md)
explains the need for the two live A runs. Fresh screenshots are under 110 KB each.
The harness was copied before changes; `.local/m39/clickpath/` remains read-only.
