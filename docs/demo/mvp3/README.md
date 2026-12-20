# MVP 3 presenter's walkthrough

The full click-through passed on 2026-10-25, with steps 6–7 repeated after the
correction and Q-137 fixes. The clean starting point was rebuilt from `bd23e18d`
on 2026-10-26 with the corrected RG guideline and two new accepted A extractions.
**Reset now restores the complete prepared state.** The labelled shape fixture
remains necessary. The older screenshots and operation timings below document
the earlier click-through; the clean-start checks and fresh sign-in are recorded
in [the findings](rehearsal-findings.md#clean-start-follow-up).

The video click-through on 2026-10-26 found that the new A extraction's broad
quotes do not survive B's whitespace normalisation byte for byte. The current
route below therefore re-runs the changed entry on B, once. It does not carry r1.
The complete B re-run, human correction and two-release read-back passed. Older
screenshots document the earlier outputs; use the current clicks and counts below.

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

The implementation was `scripts/demo/demo.ps1`, one machine's kit. It left the product
repository after origin/v2 6dcbba42a (EDGES-4); read it there with
`git show 6dcbba42a:scripts/demo/demo.ps1`. `demo-up`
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
releases or corrections**. Show both saved runs. After the B merge, re-run only
the changed entry as described in steps 3–4; its mixed evidence cannot be bulk
carried. Their current IDs are in `.local/demo/ready/ids.json`.

ResearchSpace initially uses `urn:dmw:demo-bootstrap-not-a-dmw-release`, labelled
**demo bootstrap, not a DMW release**. It contains ontology/model graphs and
configuration, with no extracted instances. Fresh Hanna sign-in through
`:5173/login` returned to the exact class page in **1.99 seconds after reset**
([screen](screens/19-rs-bootstrap-signin.png)).

Since F2/F5 (knowledge-data.md K-12, K-13) DMW does the ResearchSpace side itself: a
release published to ResearchSpace from the Ontology page's **Release…** dialog is exported,
its configuration regenerated and applied, and ResearchSpace restarted; the dialog waits
until it answers. Before the first release, switch "Publish releases to ResearchSpace" on in
the project's settings. The demo configuration needs `[data.researchspace]` set: the
ResearchSpace export target, the configuration tool (`tool_command = ["uv", "run",
"--no-sync", "--directory", "<checkout>/tools/researchspace-config", "python", "-m"]`, as
`just configure-local` writes it; the platform ships no tool, so without it publishing is
off), the RG label predicates and the clearly labelled date shape as
a separately supplied shape (it is absent from dataset packages; the remaining C9 fallback,
not a reviewed RG SHACL demonstration). Measured before F2: generation and installation
about **1 second**, restart to HTTP-ready **12.45 seconds**.

The dedicated resources are MongoDB `dmw-demo-mongo` (`dmw.owner=demo`, 1 GiB/one
CPU, loopback **27080**, named volume `dmw-demo-ready-data`), database
`dmw_demo_ready_20261026`, DMW server **8086** and web **5173**. Since MongoDB Search became
the default search engine (27 Oct, content.md D-16), a server on this standalone MongoDB
needs light mode (`DMW_CONTENT__SEARCH_ENGINE=sqlite_fts5`, [light-mode.env](../../../light-mode.env));
for MongoDB Search, budget about 1 GiB more RAM for its mongot (measured 0.25 GiB idle,
0.45 GiB searching 20,000 fictional documents, capped at 1 GiB) and a replica-set MongoDB
beside it (README.md, "Search and light mode"). Configuration,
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

Show **Profile → Connectors**: **Desk PC** and **Laptop** are both
online with different fingerprints ([screen](screens/01-connectors.png)). They
are isolated installations on one PC, not two physical machines. Both belong to
Cora; the historian-owned hosting scenario remains Q-124/C3.

Since F4 (26 Oct, [content.md D-18](../../components/content.md#d-18--one-way-in-for-documents-the-workspace-with-the-project-files-per-run-f4)),
the setup card is gone: the workspace comes with the project, and a source is connected
in one step under **Dokumente → Importieren → Cloud**. Steps 1 and 2 below record the
rehearsal as it was run.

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

### 3. Reviews, diff and impact — current prepared results require a B re-run

Open **Reviews → Update the corpus from the source (72696 documents)**.
For `10100193`, choose **Inspect segments**, then expand **head**. The complete
A→B diff has 626 additions, 57,313 changes, 14,757 unchanged documents and no
removed documents. The example head loses two whitespace characters.

Scroll to **Impact on saved runs and other dependents** and expand **All dependent
anchors (13)**. With the current prepared changed result, the report has **4
changed, 5 unchanged and 4 moved** evidence anchors. Four broad head quotations
span the double spaces normalised by B. This is a byte-exact evidence comparison;
do not describe these as substantive historical changes.

The entire result is a mixed group. **There are no per-span decision controls in
the current Reviews UI.** Bulk carry-forward skips mixed results by design, so
even its unchanged/moved anchors are not bulk eligible. This route does not make
a carried revision. The older rehearsal's seven unchanged/four moved counts
belonged to different model output.

Enter **Why**, tick **I have reviewed the changed and removed anchors and
acknowledge their impact**, and fill **Impact acknowledgement: what needs review
next**. State that the changed entry will be re-run on B and reviewed before
publication; the unchanged entry stays accepted. Click **Merge: new corpus
version** once. Wait for **Import merged.** The resulting **Carry forward
unchanged and moved anchors (0)** is disabled; show that state without clicking.
Do not resubmit a slow merge. Keep the review open until the confirmed state
appears; operation durations vary.

Reload **Sources** after the merge. Confirm **72,696 documents** and source
upstream/imported `91513182…`, **Up to date**. The page can retain its earlier
corpus reference until reload.

### 4. Saved extractions, one B re-run, acceptance, release and export — PASS before D4; release checks not rehearsed

Show the two prepared accepted A runs in **Threads**:
**Ready A: changed 10600001** (12 statements, 91.41 seconds in its original
connector recording) and **Ready A: unchanged 10100001** (11 statements, 90.30
seconds). They are saved real Codex `gpt-6.1-sol` runs, not new work at reset.
Their exact model, document and Workflow versions and human confirmations remain
in their Threads. Keep the unchanged result; re-run only the changed entry.

**Do not use Fork to update the corpus.** The current Fork dialog refreshes only
model/Workflow versions; it preserves the original document and corpus. Instead:

1. In **Sources**, open the changed document at latest B. In **Open a document or
   segment by its reference**, enter `01a17585-8ca0-7397-a57b-9406661905e2` without
   an `@version`, then press Enter. Confirm key `10600001` and B document version
   `1ef574595a2b7c60beb5fca9daf6bf4be111c235`.
2. Click **Start a Thread with this document**. Select **Extraction: extract
   instance data**, keep the newest model, title it **B re-run: changed 10600001**,
   and **Start**. No tailored evidence request or changed process is supplied.
3. **Go live → Laptop → Codex → 6.1 Sol → dmw_tools_only → Put live**.
   The normal Workflow expands abbreviations and extracts once. The prepared
   abbreviation approval on the Laptop (`pc2`) was sufficient for the video; consent stays ask.
4. Wait for **Review the instance data**. Inspect every statement against B,
   retain the model gaps as gaps, add a review comment and **Confirm**. This
   confirms the current set; the current form does not edit it or demonstrate
   SHACL re-checking of human edits.
5. In **Data → Proposed**, open **Reviewed by a participant**, inspect the ABox,
   then **Merge into the project's knowledge data**, confirm once and wait for
   **Accepted**. Do not accept the separate unreviewed agent output.

The video's B run completed once in **97.346 seconds** (connector start to finish),
with **10 statements, 16 individuals and 36 triples**, including EDTF
`1451-02-26`. It used the normal broad quotations; no turn was repeated to obtain
carry-eligible evidence. Future model output can differ. The unchanged A result
was not re-run. B is a new Thread, so its acceptance does not supersede the
separate old changed-entry A Thread automatically.

On the Ontology page, open **Release…**. Under **What**, keep the newest data model
version and select the participant-reviewed B result and unchanged A result.
**Explicitly uncheck the old changed A result** `01a1758e-bff4-74b9-90d3-6242e1c873bf#48`.
Check the two result references, not just their statement counts. Under **Metadata**, title
it **MVP 3 - RG demo 2026-10-26** (the first release creates the dataset); under **Where**,
keep **Publish to ResearchSpace**. Release the 2 results.
The video package had 3,119 quads / 13 graphs; future outputs can differ.

**Since D4 (2026-10-26), not rehearsed on this stack.** Creating the version now checks
both results as one release against the project's newest RG model version: each result's
terms, then the model's shapes and the consistency rules on the merged results. RG has no
reviewed shapes (C9), so the shapes part checks nothing; say so. The consistency part is the
"OWL 2 RL subset: 8 rules", which the version row's **Release checks** report names. If the
model moved since the saved A run, that result is checked again against the newest version,
and a failure refuses the release with the reasons; do not present a refused release as a
pass. A version made before D4 has no report and can no longer be exported; create a new one.
The video and its "PASS" predate this check.

Release with **Publish to ResearchSpace** checked; the dialog shows **In ResearchSpace**
once ResearchSpace answers again.

### 5. ResearchSpace pages, sign-in, backlink and Finder — PASS with data-specific search

Use DMW's **Open in ResearchSpace**. Keep Hanna in her separate context. Her
fresh ResearchSpace sign-in goes through DMW and restores the exact requested
target. Show the **Regest** class and the B result's regest individual. The class's
**Open in DMW** opens its exact pinned model-item HTML page.

Open **Search resources**, type **Bremen**, press Enter. In the video B run,
**Bremen. dioc.** appears and opens the published mention. Its `surfaceForm` is
one of the prepared label predicates. **Abeken returned no result in this run**:
the agent used FCO `nameMentioned` for those names, while the local Finder label
configuration includes `rdfs:label`, FCO `surfaceForm` and
`variantNameForThePerson`. Inspect the actual output before promising a particular
name search. Do not silently alter its facts or claim the missing search passed.

**Remaining fallback, C9:** RG has no reviewed shapes. A clearly labelled fixture
shape supplies the date field only to the external configuration generator and
is absent from dataset packages. This is not reviewed RG SHACL acceptance.

### 6. Hanna's EDTF save on the accepted B re-run — PASS

Open the B result's regest individual in ResearchSpace. Individuals use the
agent output's entity root. In the video it was
`http://localhost:5173/id/extractions/01a175c2-867b-7262-b664-cd6e6cf8525a/54/entities/regest_1`;
use the new run's actual root and individual in another presentation.

As Hanna, choose **Open form**. **Stated date (FIXTURE form)** loads `1451-02-26`.
Enter the fictional rehearsal value `1451-02-27`, then **Submit proposal** once.
The real video form response was HTTP 200, `state: delivered`, `delivered: true`.
The form returns to the old published value: this is a proposal, not an immediate
change of the release. The datatype remains EDTF without a handwritten workaround.

This current route corrects the new accepted B result, not carried r1. Its form
configuration must come from version 1, as installed after step 4.

### 7. Acceptance, corrected release and ordinary-page read-back — PASS before D4; release checks not rehearsed

As Cora, **Data → Proposed → Reviewed by a participant → Open in the Thread**.
The **Correct knowledge data** Thread records Hanna's real answer, human author
and generation time. Return to the proposed ABox and inspect `1451-02-27` with
the B evidence and the same individual IRIs. **Merge into the project's knowledge
data**, confirm once and wait for **Accepted**. This is the B lineage's new head.
No agent turn or human-edit SHACL re-check is claimed for the correction. Since D4 the
corrected release itself runs the release checks of step 4 on both results; this was not
rehearsed.

Open **Release…** again. **What** selects the corrected B head; the previous B
revision is unchecked automatically. **Explicitly uncheck the independent old
changed A result again**. Keep the unchanged A result and release the 2 results to
ResearchSpace; release 1 then shows **Replaced**. The video corrected package had 3,120
quads / 13 graphs.

Open the
**ordinary regest individual page** at its existing IRI. It must show **only
`1451-02-27`**, no `1451-02-26`, and its provenance line. In the video the line
links **a DMW user** to Hanna's user IRI and **Thread result** to her correction
answer, plus the readable generation date/time. The generator reports no missing
provenance graphs. No verification-table or query API fallback was used for this
read-back. Version 1's downloaded digest remained unchanged after version 2.

At the end, run **demo-reset**, verify A / 72,070 documents / exactly two accepted
results / no datasets, releases or corrections with `scripts/demo/verify_ready.py`
from the demo worktree, then **demo-down**. Keep the ready snapshot and scoped
device keys for the next presentation.

## Evidence and follow-up

[Rehearsal findings](rehearsal-findings.md) records the owner/proposal, consent
audit, complete reset verification and cleanup. The [first rehearsal](first-rehearsal.md)
retains C1–C17's original findings; [seed compatibility](seed-compatibility.md)
explains the need for the two live A runs. Fresh screenshots are under 110 KB each.
The harness was copied before changes; `.local/m39/clickpath/` remains read-only.
