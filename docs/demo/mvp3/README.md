# MVP 3 presenter's walkthrough

Rehearsed on 2026-10-25 from `5b44cb00`, on the dedicated demo instance. Steps
1–5 work through the new screens. The EDTF form submits, but correcting a carried
revision is blocked at the Thread handoff. **The complete live demo is not ready.**
The `demo-correction` owner will fix that boundary, then steps 6–7 will be repeated.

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

`demo-up` restores **tonight's used B state**, with two releases and the unmerged
correction. It does not reset to A. The orchestrator deferred `demo-reset` and its
clean snapshot until after the correction re-run. See the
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

### 6. Hanna's EDTF save — FORM PASS, carried-result delivery BLOCKED

As Hanna, choose **Open form** on the regest. The generated field loads
`1451-02-26`; enter the fictional `1451-02-27` and **Submit proposal**
([screen](screens/10-rs-form.png)). The generator preserves EDTF without a
handwritten datatype workaround (C10).

The actual save against carried version 1 returned HTTP 200 in **0.32 s**, but
its receipt says **delivery_failed / delivered: false**. The fork reviews A while
the carried correction names B, so the handoff rejects `output_invalid`.
HTTP 200 is not a successful correction.

An explicit diagnostic fallback published version 2 from the original accepted A
result. Its form save delivered Hanna's answer in **0.52 s**, but step 7 cannot
accept it. This fallback is not a usable presentation path.

### 7. Correction acceptance and corrected release — BLOCKED

In **Data → Proposed**, open Hanna's result and **Open in the Thread**. The
**Correct knowledge data** Thread records her answer **#57**, answering **#56**
([screen](screens/12-dmw-step-answer.png)). Its proposed ABox contains
`1451-02-27`.

Cora's merge is refused with **correction_base_stale**, because the accepted head
is the newer carried revision ([screen](screens/13-correction-blocked.png)).
There is **no accepted correction and no corrected release**. Await the fix and
the orchestrator's re-run; do not click merge repeatedly.

The ordinary ResearchSpace page still shows the published original date
([screen](screens/14-rs-union-after.png)). The labelled **Version 1 verification**
table reads only its `dcterms:hasPart` graphs and shows `1451-02-26`
([screen](screens/16-rs-release-scoped.png)). Both existing packages remained
byte-for-byte unchanged after a full stack stop/start. Q-137 is unchanged; two
published dates were not re-demonstrated tonight.

## Evidence and follow-up

[Rehearsal findings](rehearsal-findings.md) records the owner/proposal, consent
audit, reset plan, verification and cleanup. The [first rehearsal](first-rehearsal.md)
retains C1–C17's original findings; [seed compatibility](seed-compatibility.md)
explains the need for the two live A runs. Fresh screenshots are under 110 KB each.
The harness was copied before changes; `.local/m39/clickpath/` remains read-only.
