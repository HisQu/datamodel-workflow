# MVP 3 presenter's walkthrough

Rehearsed on 2026-10-25 from `5b44cb00`, with steps 6–7 repeated from `0c7f0115`
after the correction and Q-137 fixes. **The carried-result correction round trip
now passes**, including the ordinary ResearchSpace page and provenance line.
The clean starting point still awaits the seed/server fixes and explicit go for
snapshot/reset preparation. The labelled shape fixture remains necessary.

All accounts are fictional. RG passages are published source text. Changing
`1451-02-26` to `1451-02-27` is a rehearsal value, not a historical correction.

## Start and stop

One PowerShell command each, without opening another browser or terminal window:

```powershell
& C:\Users\Johannes\Documents\DMW\.local\demo\demo-up.ps1
& C:\Users\Johannes\Documents\DMW\.local\demo\demo-down.ps1
```

The implementation is [demo.ps1](../../../scripts/demo/demo.ps1). `demo-up` starts
the retained MongoDB, ResearchSpace/QLever/Hydra/gateway, one DMW server, one web
server and both paired connectors. Allow about 30 seconds for DMW/connectors and
up to a minute for ResearchSpace. `demo-down` closes connectors through their
shutdown lifecycle, stops web/server and stops containers. It deletes no data.
**Do not use `just rs-down`: it deletes ResearchSpace volumes.**

Open <http://localhost:5173>, choose **RG**, and sign in as
`cora.curator@example.invalid` or `hanna.historian@example.invalid`. Their fictional
demo password is `correct horse battery staple`. ResearchSpace is
<http://localhost:10217>. Keep Cora and Hanna in separate browser contexts.

`demo-up` restores **tonight's used B state**, with three releases, the accepted
correction and retained earlier diagnostic proposals. Its installed ResearchSpace
configuration reads version 3. It does not reset to A. The orchestrator deferred
`demo-reset` and its clean snapshot until the remaining seed/server fixes land
and an explicit go is given. See the
[complete reset boundary and reconstruction plan](rehearsal-findings.md#clean-start-follow-up).
Do not present this state as a fresh run.

The dedicated resources are MongoDB `dmw-demo-mongo` (`dmw.owner=demo`, 1 GiB/one
CPU, loopback **27080**, named volume `dmw-demo-data`), database
`dmw_demo_20261026`, DMW server **8086** and web **5173**. Configuration,
repositories and the independent `pc1` / `pc2` connector folders live under
`C:/Users/Johannes/Documents/DMW/.local/demo/`. Device credentials remain in the
OS keychain, scoped to those exact paths. ResearchSpace was prepared with
`just rs-up`; its measured Compose project is `hisqu_datamodel`. All three RS
volumes are retained. The launchers need this worktree and its dependencies at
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

In **Sources → Set up sources and workspace**, use **Create workspace**, **Create
source** (`RG demo`), then **Mount source** (`rg`, path `rg_json`, Automatic).
The audience sees shared workspace setup without an API fallback (C1/C2).

PC 1's fictional `work/notes.md` autosaved on the normal **60-second cadence**;
restarting PC 2 recovered its exact content without revoking PC 1. Allow a minute,
or show the prepared note.

### 2. Source connection and automatic update — PASS

In the setup panel, save the mirror URL
`C:/Users/Johannes/Documents/DMW/.local/demo/RG_data`, branch `main`, then **Fetch
saved mirror**. A is `b5b325e810ce45c02a770bd26ef4c4d36f752cfa`. Connect
**Repertorium Germanicum** to **Update the source**, policy **Automatic**.
Cora hosts its update Threads. Establish full A through the converter and Reviews
merge before advancing: the seed alone is not a source baseline (C5/Q-139).

Advance only the dedicated clone to B,
`915131829fbf23e5085795c224c562459624a712`, then click **Fetch saved mirror** once:
**0.07 s**. The automatic Thread converted **72,696 documents**, zero error
findings; its connector turn took **5.35 s**, followed by proposal construction.
Open the Thread to show the commit/converter ([screen](screens/03-update-thread.png)).
The connection now shows upstream B and imported B ([screen](screens/02-source-connected.png)).

If an exact tool version has not run on that PC, its owner answers the local
consent prompt, then uses **Run again** for that unexecuted step. Completed turns
are never retried. Both converter installations used tonight are approved.

### 3. Reviews, diff, impact and carry-forward — PASS; acknowledgement not applicable

Open **Reviews → Update the corpus from the source (72696 documents)**.
For `10100193`, choose **Inspect segments**, then expand **head**
([screen](screens/04-regest-diff.png)). Full A→B has 626 additions, 57,313 changes,
14,757 unchanged documents and no removals.

Scroll to **Impact on saved runs and other dependents**: **2.66 s**. It found
**seven unchanged and four moved anchors**, none changed or removed. Entry
`10600001` changes, but the extraction's quotes survive. No acknowledgement
checkbox is required in this case; this rehearsal did not exercise that checkbox.

Enter a reason and click **Merge: new corpus version** once: **13.77 s**. Then
**Carry forward unchanged and moved anchors (11)**: **3.01 s**, eleven decisions
applied ([screen](screens/17-impact-carry.png)). In **Data → Proposed**, review
**10 statements, Carried forward** and merge as Cora. The unchanged document's
accepted result needs no revision. No API fallback was used.

### 4. Extraction, acceptance, release and export — PASS

These two real Codex / `gpt-6.1-sol` runs were prepared at A exactly once:

| Entry | Live time | Accepted result |
|---|---:|---|
| `10600001`, changed by B | 78.58 s | Ten statements, including EDTF `1451-02-26` |
| `10100001`, unchanged | 85.16 s | Fifteen statements |

From a source choose **Start a Thread with this document → Extraction: extract
instance data**. Exact-key search found `10600001` in **0.05 s**: add it and remove
the initial entry. Choose **Go live → Clickpath pc2 → Codex → 6.1 Sol → Put live**
([screen](screens/05-live-codex.png)). The first abbreviation consent stopped
before execution; only that unexecuted step was retried after local approval.
Confirm the human review, inspect **Data / ABox**, then merge as Cora
([screen](screens/06-abox-review.png)).

Create dataset **MVP 3 - RG rehearsal 2026-10-26**. The version form selects the
carried and unchanged accepted heads, leaving the earlier A revision unchecked
(C14). Export **Version 1 → ResearchSpace QLever → Export**: **2,892 quads,
13 graphs** ([screen](screens/07-release-export.png)). Wait for the new version's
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

Before this step, install configuration from **version 1**, which publishes the
accepted carried result r1. In the follow-up, Hanna submitted one fresh real form
save: HTTP 200 in **0.478 s**, `state: delivered`, `delivered: true`.
The correction reviews r1's B document and evidence, and records
`reviewed_output: 01a174d8-59ef-7633-9fb0-ba0431563b47#54/r1`.
No earlier failed capture or completed model turn was replayed.

The earlier dedicated rehearsal's failed carried save and older-publication diagnostic
fallback remain in history; neither is needed on this fixed path.

### 7. Correction acceptance, corrected release and ordinary-page read-back — PASS

In **Data → Proposed**, open Hanna's result and **Open in the Thread**. The
**Correct knowledge data** Thread `01a1750e-1ec2-7099-a084-6959f3fa32e8` records her
answer **#57**, answering **#56**, at **2026-10-25 21:53:42.188 UTC**
([screen](screens/12-dmw-step-answer.png)). Its proposed ABox contains
`1451-02-27`, using the carried result's B evidence and original individual IRIs.

As Cora, click **Merge into the project's knowledge data**, confirm once, and wait
for **Accepted**: **0.035 s**. This becomes the lineage's next accepted head.
In the dataset, the new version form selects this head and the unchanged-entry
result; the carried r1 and original A results are unchecked automatically.

Create **version 3 with 2 results**: **0.194 s**. Open that version's **Export**
and send it to ResearchSpace: **0.637 s**, **2,899 quads / 13 graphs**
([screen](screens/13-corrected-release.png)). Install the generated configuration
from version 3 before reading it in ResearchSpace. One installed configuration
selects one publication; exporting alone does not switch that configuration.

Open the **ordinary regest individual page**. It shows **only `1451-02-27`**, with
no `1451-02-26`; no verification-table fallback is needed
([screen](screens/14-rs-ordinary-corrected.png)). Read and screenshot took **2.15 s**.
The provenance line shows Hanna's user IRI, the corrected Thread result link and
`2026-10-25T21:53:42.188Z`. The assertion and provenance graphs are both release
members, and the generator reports no missing provenance graphs.
Versions 1 and 2 still download with their exact original SHA-256 digests.
Q-137 (a) is exercised in the ordinary page, without deleting older release data.

## Evidence and follow-up

[Rehearsal findings](rehearsal-findings.md) records the owner/proposal, consent
audit, reset plan, verification and cleanup. The [first rehearsal](first-rehearsal.md)
retains C1–C17's original findings; [seed compatibility](seed-compatibility.md)
explains the need for the two live A runs. Fresh screenshots are under 110 KB each.
The harness was copied before changes; `.local/m39/clickpath/` remains read-only.
