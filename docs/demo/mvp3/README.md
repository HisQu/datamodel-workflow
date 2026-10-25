# MVP 3 local RG click-path rehearsal

Rehearsed on 2026-10-25 in `wt/m3-9`. This is an observed walkthrough, not a claim
that the unmodified UI passes every acceptance step. The real ResearchSpace form
save, DMW proposal, curator acceptance, release and export worked. Explicit
**FALLBACKS** below remain acceptance gaps. No product code was changed for the rehearsal.

All accounts are fictional. RG quotations are published source text. The change
`1451-02-26` → `1451-02-27` is a disposable rehearsal value, **not a historical
correction to RG**. The database is `dmw_m39_click` on the lane's MongoDB port 27067.

## Set-up and boundaries

- One DMW server on 8086 and one Vite server on 5173. ResearchSpace uses the lane's
  existing stack, whose actual Compose project name is `hisqu_datamodel`.
- Cora Curator, `cora.curator@example.invalid`, was created in the first-admin UI.
  Hanna Historian, `hanna.historian@example.invalid`, was invited, verified through
  the disposable server's in-memory mail outbox, approved and made a contributor.
- Playwright controlled one headless Chromium and two isolated contexts. Work was
  serial; connector concurrency was one. No completed model turn or form save was
  retried. Local tool-consent refusals occurred before execution; the displayed
  Run again action was used after approval. An early terminal Enter was delivered
  late, causing one extra consent refusal, with no converter execution.
- The shared RG repository was used only as the source of `git clone --local`.
  All conversion and Git activity used the scratch clone. A is
  `b5b325e810ce45c02a770bd26ef4c4d36f752cfa`; B is
  `915131829fbf23e5085795c224c562459624a712`.
- Only Hydra and QLever were recreated, with the specified origin/protected-prefix
  settings. Only ResearchSpace was restarted for `preferredLabels` changes.
- The gateway service token was hashed in memory; its value was never displayed.

The seed's corpus/library/model loaded, but its saved-run import stopped after
152.4 seconds: `POST /projects/.../threads/imports` returned **422 invalid_value**,
“A recorded document is mapped to a version with another key, text or corpus
version.” The seed was not rerun. Its loaded data was retained. The named saved
run on RG 6 `10600302` is also absent from the current seed.

## Steps 1–7

### 1. Workspace and second PC — PARTIAL / FALLBACK

Approve both pairing codes in the web UI, then inspect **Profile → Connectors**
([01](screens/01-connectors.png)). Two actual connector data folders were used.

**FALLBACK:** create the project workspace with
`PUT /api/projects/{project}/workspace`; mount the source with
`POST /api/workspaces/{workspace}/mounts`, selecting `rg_json`, policy `automatic`.
There is no workspace/mount creation UI in this path.

Both PCs were paired as Cora, following the runbook's Q-124 host requirement,
rather than as Hanna. PC 2 paired successfully, but PC 1's next connection was
rejected with `authentication_required`. Device identity is saved under the
server origin in the same Windows keychain, independently of the data directory.
Thus **two-PC note recovery was not demonstrated**. PC 2 remained the sole active
connector. Its fictional `notes.md` was autosaved at 16:56:19 UTC; the interval is
60 seconds. Its mounted source later held B, verified with `git rev-parse HEAD`.

### 2. Source connection and automatic update — UI + FALLBACK

**FALLBACK:** source creation, local mirror configuration/fetch and connection
creation used the documented APIs. The initial fetch exceeded the browser client's
30-second timeout but completed on the server at 16:53:16 UTC; its ref event named A.
No duplicate fetch was sent for that timeout. Advance the scratch clone to B and
fetch again. The API returned the real A → B movement.

The connection was created after B, so the UI honestly showed **upstream B,
imported none**, rather than imported A ([02](screens/02-source-connected.png)).
The seeded sample has no connection baseline that marks A as imported. Cora became
the host. The automatic sweep opened update Thread
`01a173fd-1581-727f-98c9-45de877866ce`.

Approve the pinned converter locally, then allow its first execution
([03](screens/03-update-thread.png)). It converted **72,696 documents**, producing
39,185,768 bytes, with zero error findings. The Python conversion took 2.622 seconds;
execution through proposal creation took about 17 seconds. This was a complete
replacement import, not merely the 361-document sample.

### 3. Reviews, regest diff, impact and merge — UI + FALLBACK

Open **Reviews → Update the corpus from the source**. Inspect the segments of
`10100193`, then expand `head` to see its text diff ([04](screens/04-regest-diff.png)).
Proposal `01a173fe-7b11-75f1-a0d7-556d3e52ef6b` contained 72,335 additions,
265 changes and 96 unchanged documents; none were removed.

**FALLBACK:** impact read, impact acknowledgement and merge used the API because
the page does not expose the impact controls. The impact GET timed out at 30.462
seconds. One merge request, with acknowledgement, exceeded its 240-second client
bound. A later state read established that it **did merge**, at 17:03:32 UTC,
commit `40decd085311fede4aad4acb95fc6288da23d76b`. It was not submitted again.

The bulk carry-forward API returned HTTP 200 with `[]` after 163.264 seconds.
There is no demonstrated changed/unchanged saved-run impact decision here: the
required saved run is absent and seeding recorded runs failed. Do not present
the empty result as a successful carry-forward example.

### 4. Live extraction, ABox, acceptance, release and export — UI + FALLBACK

Open **Workflows → Extraction: extract instance data**. Start from a source to
enable entry selection. The two-entry search was still searching after a bounded
15-second wait. **FALLBACK:** create the Thread with API `bindings.selection` for
`10100001` and `10100097`. In the UI, select PC 2, Codex / `gpt-6.1-sol`, and
**Put live** ([05](screens/05-live-codex.png)). Approve the abbreviation tool locally.

The real Codex turn completed in **288.581 seconds**, producing 23 evidenced
statements. Confirm the human review, open its **Data / ABox** result, inspect it
and merge it as Cora ([06](screens/06-abox-review.png)). Accepted result:
`01a17403-edbc-77e8-8cee-2419d02b082f#48`.

Create **RG local clickpath rehearsal**, then version 1 and export it through the
UI: 3,345 quads, 11 graphs ([07](screens/07-release-export.png)).

Neither selected entry has a stated date. A supplementary real RG entry,
`10600001`, was therefore started through the source UI. Its published passage is
“rem. plen. 26. febr. 1451 L 462 286v.” The second, distinct Codex turn completed in
**80.559 seconds**, producing ten statements, including `fcx:statedDate` as EDTF.
This was not a retry of the first turn. Its human-reviewed result is
`01a17408-f575-758f-89da-46b6f85b09dc#47`.

Accept it in ABox, create version 2 with both results and export: **3,898 quads,
14 graphs**. During UI automation, one early Export click selected version 1
before the refreshed list arrived; its harmless repeated export is retained in
the receipts. Version 2's own successful export was separately verified.

### 5. ResearchSpace pages, search and return link — UI + FALLBACK

Generate/install configuration from release 2 and its six actual ontology-module
graphs. Verify the terms in `server/seed/rg/`: `rgo:Regesta` and `fcx:statedDate`.
**FALLBACK:** supply a clearly labelled `urn:dmw:m39:FIXTURE:shapes` graph only to
the generator. It is not an RG constraint item and is absent from released packages.
The final configuration was regenerated for release 3; label paths use `rdfs:label`
and the model's `fco:surfaceForm`. Restart ResearchSpace for preferred labels.

Click DMW's **Open in ResearchSpace** link. On initial sign-in its target was lost
to ThinkingFrames; reopen the target once authenticated. View the real class page
([08](screens/08-rs-class.png)), then the regest individual
([09](screens/09-rs-individual.png)). Its original date is `1451-02-26`.

The class page's **Open in DMW** link was clicked; it returned resolver JSON,
not the expected DMW HTML view. The Start page's **Search resource** field did not
show the requested `Abeken` resource ([15](screens/15-rs-search.png)).
**FALLBACK:** an authenticated ResearchSpace `/sparql` QLever keyword query for
`abeken*` returned the real `abeken_mention` individual, HTTP 200, one row, 6 ms.
Do not count that as a successful Finder UI result.

### 6. Hanna's real form save — UI, with FIXTURE configuration fallback

Sign in to real ResearchSpace through DMW as Hanna. On the regest, click **Open
form**. The generated EDTF field rejected input with **“Unknown XSD datatype
http://id.loc.gov/datatypes/edtf/EDTF”** and disabled Submit
([10](screens/10-rs-form.png)). No save request was sent. The observer's pending
response timeout also exposed an unhandled-promise bug in the scratch browser
harness; Chromium was restarted with two fresh isolated contexts and both users
signed in again. No model turn or successful save was replayed.

**FALLBACK:** an explicitly labelled fixture form configuration uses a text control
and SPARQL `STRDT` patterns to preserve EDTF on both deletion and insertion
([11](screens/11-rs-fixture-form.png)). This changes generated local configuration,
not product code. The original generated form and fixture are retained in scratch.

Enter the rehearsal value `1451-02-27` and click the real **Submit proposal** button.
ResearchSpace itself sent the JSON list of SPARQL updates to:

```text
POST /form-persistence/sparql?repository=default&graph=<release-2-IRI>
200 in 0.456 seconds
proposal_id: 01a17411-7867-7492-a941-ad16d5b64a74
state: delivered
route: instance_correction
delivered: true
```

This was not a manually posted capture or a supplied editor identity.

### 7. DMW correction, curator acceptance, release and read-back — UI + FALLBACK

In **Data → Proposed**, open Hanna's ten-statement proposal, then **Open in the
Thread**. The actual workflow is **Correct knowledge data**, with answer
`01a17411-7895-751d-a900-02512214fbe0#50`, answering step request 49
([12](screens/12-dmw-step-answer.png)). It is authored by Hanna's actual fictional
DMW account at **17:17:44.560 UTC**. Its proposed state and provenance were read back.

Evidence/capture/recording validation succeeded. There are **no reviewed RG shapes**,
so this does not demonstrate a green reviewed-RG SHACL check panel.

Cora accepted in the ABox UI at **17:18:43.494 UTC**, decision
`01a17412-5f26-72f1-b1bb-c2cddf5bbfaa`; the state became `accepted`. The version
form initially selected both old and corrected date results. Uncheck old result
`...09dc#47`; retain the correction and the initial two-entry result.

Create **version 3** and export it in the UI ([13](screens/13-corrected-release.png)):
14 graphs, export `01a17413-2782-72d3-b93b-ba8eb66b4cbe`, `succeeded` at
17:19:35.130 UTC. Its package digest is
`sha256:323c22c0b59a6abdb3381a0f47a4fce7111f5f8a41ba4e38dd24fc08849ab1b9`.

The ordinary ResearchSpace page shows **both dates**, from result graphs 47 and 50
([14](screens/14-rs-union-after.png)). **FALLBACK:** a labelled, native ResearchSpace
verification table follows version 3's `dcterms:hasPart` graphs and displays only
`1451-02-27` ([16](screens/16-rs-release-scoped.png)). Its authenticated `/sparql`
read returns exactly that one EDTF literal, HTTP 200, 5 ms. Versions 1 and 2 were
downloaded again: both original SHA-256 digests remain unchanged.

## Gaps, owners and proposals

| ID | Finding and owner folder | Proposal |
|---|---|---|
| M3-9-C1 | Workspace/mount and connection creation lack UI. `frontend/src/features/sources/`, `server/src/dmw/content/git_host/` | Add reviewed workspace, mirror and connection setup screens. |
| M3-9-C2 | Two data folders on one Windows account share an origin-keyed device key. `connector/src/identity/`, `connector/src/secrets/` | Namespace device credentials by installation/connector as well as origin; test two data folders. |
| M3-9-C3 | Connecting requires manager rights and makes Cora host; historian-owned two-PC path was not achieved. `server/src/dmw/api/routes/content/git_host/`, `connector/src/workspaces/` | Resolve the Q-124 host/workspace scenario; rehearse on genuinely isolated PC credentials. |
| M3-9-C4 | Seed at A fails saved-run mapping with 422; `10600302` run absent. `server/seed/rg/`, `server/src/dmw/seeding/` | Ship a sample-compatible recorded run or deliberately omit incompatible runs with an explicit report. |
| M3-9-C5 | Seed import A is not a connection baseline; UI says imported none. `server/src/dmw/content/git_host/`, seeding | Define a verified way to bind an existing import to its source commit. |
| M3-9-C6 | Impact/ack/carry-forward UI absent; full-RG impact and merge exceed short client bounds. `frontend/src/features/importProposals/`, `server/src/dmw/content/services/` | Add impact controls and durable progress/completion reporting; measure/index the full-RG scan. |
| M3-9-C7 | Entry search remained pending after 15 seconds. `frontend/src/features/threads/start/searchEntries.ts` | Resolve exact keys directly and return bounded/paged matches without scanning every document's metadata. |
| M3-9-C8 | Guideline terminology still differs from the pinned model; live turns spent many calls resolving it. `server/seed/rg/` | Rebuild/review the annotation guideline on FCO/RGO. |
| M3-9-C9 | No reviewed RG shapes; fixture cannot establish reviewed SHACL acceptance. `server/seed/rg/` | Review real regest shapes and their failing/passing examples. |
| M3-9-C10 | Generated EDTF field disables Submit. `tools/researchspace-config/dmw_researchspace/forms.py` | Support custom RDF literal datatypes or report them read-only; preserve EDTF through a reviewed control/pattern. |
| M3-9-C11 | Initial ResearchSpace login loses the requested resource. `tools/researchspace-config/stack/`, identity integration | Preserve and restore the original target through OIDC. |
| M3-9-C12 | Backlink opens `/id` JSON. `frontend/src/features/knowledgeData/`, `server/src/dmw/api/routes/data/identifiers.py` | Resolve browser navigation to the contextual HTML item/data view. |
| M3-9-C13 | Resource search UI did not surface Abeken, while QLever keyword API found it. `tools/researchspace-config/` | Provide an obvious Finder entry point and search the configured model label paths, including mention surface forms. |
| M3-9-C14 | Version form initially selects both accepted lineage revisions. `frontend/src/features/knowledgeData/datasets/NewVersionForm.tsx` | Default to one current accepted head per lineage and explain replacement. |
| M3-9-C15 | Ordinary pages show superseded dates. `tools/researchspace-config/` | Resolved by Q-137 (a), built in `3a1508a5`: generated pages, form reads, label paths and Finder use only the configured release's `dcterms:hasPart` graphs; saves keep their publication target and older releases remain readable by generating for them. |
| M3-9-C16 | Seeded converter/tool approval says “nobody reviewed it”; consent starts as a failed step. `server/src/dmw/seeding/`, `connector/src/tools/` | Preserve reviewed-tool provenance and offer local consent preflight before queuing execution. |
| M3-9-C17 | The lane reported an expired Claude ACP login. Local agent setup / `connector/src/routes/acp/` | Codex was used for both real model turns. Re-checked the same evening: the connector's dedicated Claude profile is signed in, and a live Claude Code turn completed; nothing to renew. |

**As built, 2026-10-25 (C15/G1).** The generator also shows a short provenance line
(who, which Thread result, when) on individual pages beside "Open in DMW", using only
release-listed PROV-O graphs. The exporter already lists each result's provenance graph;
the generated manifest reports omitted membership. All 222 package tests pass, including
current versus older release reads, ontology labels, Finder, form reads and save targets,
and listed versus unlisted provenance. The rehearsal stack was left untouched; verify
rendering and the QLever text match after merge. Ontology model graphs must be release
members. Shapes may be separate generator configuration, named by their item-version IRI
or a clearly labelled fixture IRI, while G2 remains with lane X. The manifest and coverage
report record their IRIs in `separately_supplied_shapes_graphs`; value reads still exclude
those graphs. The round-trip helper and the demo's labelled fixture input remain supported.

Unresolved rows are findings and proposals. The companion/hosting
authorization defaults remain built provisionally, awaiting acceptance under the
project's ADR rules.

## Evidence and cleanup

All 16 PNGs are linked above, numbered in rehearsal order; each is under 110 KB.
Scratch evidence and reusable scripts remain at
`C:/Users/Johannes/Documents/DMW/.local/m39/clickpath/`. Key receipts:
`seed.log`, `source-a.json`, `source-b.json`, `merge-state.json`,
`carry-forward.json`, `turn-timings.json`, `researchspace-save.json`,
`correction-thread-answer.json`, `correction-proposed.json`,
`correction-accepted.json`, `version-3-exports.json`,
`researchspace-release-read.json`, `researchspace-search.json`, `final-integrity.json`.
The retained sample is `rg-import/sample.jsonl`. The rehearsal's scripts, release files
and fixture files remain beside the receipts (4.3 MB in all).

Cleanup. The DMW server, the Vite server, the connectors and Chromium were stopped by
their recorded PIDs. Afterwards the lane did the rest:
- removed the scratch RG_data clone, the server's repositories, both connector data
  folders, the browser's `node_modules` and the finished conversion cache (1.46 GB,
  logical size);
- deleted the rehearsal's connector key for `http://localhost:8086` from the keychain
  (`dmw-connector forget`);
- stopped the stack with `just rs-down`;
- dropped the test MongoDB with its container.

No shared checkout, image or other owner's resource was touched.
