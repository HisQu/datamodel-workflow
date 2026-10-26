# MVP 3 · Build plan and acceptance scenario

Status: round 2, proposed 2026-10-20, revised to Johannes's decisions · Part of
[MVP 3](scope.md) · About 32 person-days, nine to ten working days with four lanes.

Milestone IDs from round 1 keep their meaning (M3-2 is being built); new milestones take
M3-10 onward. Spec changes below are **proposed**: each milestone applies its own and
records departures as "As built" in the spec it names. A milestone that builds ADR-0022 or
a default about who may push, merge or run something is "built provisionally, awaiting
acceptance" until Johannes accepts it (AGENTS.md, Decisions).

## Order and lanes

```mermaid
flowchart LR
  subgraph S[Lane S · sources and workspaces]
    M310[M3-10 Git host<br/>and source-control port] --> M311[M3-11 hosted<br/>workspaces]
    M310 --> M31[M3-1 source connection,<br/>automatic update]
    M32[M3-2 segment diff<br/>in progress] --> M33[M3-3 impact report,<br/>Q-115 b]
    M31 --> M33
  end
  subgraph X[Lane X · ontology, extraction, release]
    M312[M3-12 ontology base<br/>FCO 0.7.0, RGO 0.5.0] --> M34[M3-4 instance-data<br/>extraction]
    M34 --> M35[M3-5 release graphs,<br/>stable IRIs, guard]
  end
  subgraph R[Lane R · ResearchSpace, local]
    M36[M3-6 stack on QLever,<br/>token, pages, forms] --> M313[M3-13 search on<br/>QLever text search]
  end
  subgraph K[Lane K · ResearchSpace as a DMW process]
    M37a[M3-7a Correct knowledge data,<br/>revisions] --> M37b[M3-7b proposal adapter<br/>R5 returned 2026-10-21]
    M38a[M3-8a subjects toward<br/>connected apps] --> M38b[M3-8b real OIDC bridge<br/>R4 returned 2026-10-21]
    M37b --> M314[M3-14 model edits<br/>to modelling mode]
  end
  M35 --> M37a
  M36 --> M37b
  M38b --> M37b
  M311 & M33 & M313 & M314 --> M39[M3-9 round-trip test,<br/>click path, rehearsal]
```

M3-4's mechanics (output kind, MCP tool, evidence check) start on a fictional ontology
while M3-12 runs; only its RG Workflow waits for M3-12. M3-7a starts on annotation results
and fictional fixtures before M3-5 lands.

**2026-10-21 · M3-6/7/8 revision (Q-125, Q-127–Q-129).** R4 and R5 have returned;
[digest](../research/2026-10-21-r4-r5/README.md),
[ADR-0024](../adr/0024-identity-for-companion-apps.md) and
[ADR-0025](../adr/0025-write-back-from-companion-apps.md) propose the real identity and
proposal paths. No detection-only or manually attributed stand-in completes these
milestones. These ADRs await Johannes's acceptance. RG text may live on the server
(Q-125); local reproducibility remains useful, but an RG-text-on-PC restriction is no
longer a prerequisite. Server deployment still needs explicit origins, TLS, access and
memory configuration; this plan change does not deploy anything.

## Milestones

### Lane S · sources and workspaces

| ID | What | Acceptance check | Effort | Spec it changes (proposed) | Folders | Needs |
|---|---|---|---|---|---|---|
| **M3-10** | DMW's Git host, per ADR-0022. A `RepositoryHost` port in module B beside `VersionStore`. Collections gain kinds `source` and `workspace` (same D-1 layout). Smart HTTP under `/git/<collection id>.git`, run by Git's own `git http-backend`; DMW authorizes each request through module A (`read_repository`, `push_repository`) with the connector's device token or a personal token. Push policy per kind: a workspace owner pushes any branch; a source accepts pushes to `main` from its maintainers only (when DMW is primary, Q-122); project content and corpora refuse pushes to `main`, and a pushed branch becomes a proposal (ADR-0003). Pushes land in a quarantine namespace and are moved by B, so B stays the only ref writer. `ref_updated(repository, ref, old, new, actor, at)` events, at least once, ordered per ref. A pull mirror (`mirror_in`: remote, refs, interval or webhook) through pygit2 fetch, public HTTPS, no credentials in MVP 3 | A fixture source repository is cloned and fetched by a fake connector with its token; a wrong token gets 401 and no pack; a push to a project's `main` is refused, a push to a branch becomes a proposal; a mirror fetch of a local "upstream" emits one `ref_updated`; limits refuse an oversized pack | 3 d | [content.md](../components/content.md) (D-1 kinds, ports, configuration), [accounts.md](../components/accounts.md) (two permissions, personal tokens), [architecture.md](../architecture.md) §2 and §4.1 (Git host, after acceptance) | `server/src/dmw/content/hosting/` (new), `content/versioning/`, `api/routes/git/` (new), `accounts/` | ADR-0022, Q-122, Q-125 |
| **M3-11** | Hosted workspaces. A workspace record per user and project (Q-123): repository, mounted sources (`source`, `path`, pinned commit, `automatic` or `on_demand`). Connector `WorkspaceSync` port with one Git adapter (a pure-JS client such as isomorphic-git, or the user's Git; chosen in the connector spec): clone on a new PC; mount sources read-only at their commits; autosave (commit and fast-forward push after a turn that wrote, and on a timer; a diverged PC pushes `devices/<device>` and the app asks); move a source checkout only between turns. Server-to-connector messages `workspace.changed` and `workspace.source_moved` over the existing WebSocket (ADR-0011); the connector reports what it holds. Guided connector setup lists hosted workspaces and creates the `[workspaces]` entries. A turn's record names the source commits its workspace held | Connector data folder 1 writes a note; data folder 2, freshly paired as the same user, gets the note and the source at its commit; an `automatic` mount moves after an upstream commit, an `on_demand` one shows "update available"; nothing moves during a running turn; two offline edits end in a device branch, not a lost write | 3.5 d | [connector.md](../components/connector.md) CN-3, CN-8, CN-12; [connector-protocol.md](../components/connector-protocol.md) (two messages, the hold report); content.md (workspace records) | `connector/src/workspaces/` (new), `server/src/dmw/content/hosting/`, `server/src/dmw/threads/connector_hub/` (messages only, proposed to the engine lane), `frontend/src/features/connectors/` | M3-10, Q-123 |
| **M3-1** | Source connection on the hosted source. An artifact `dmw-source-connection/1` in the project: source collection, branch, converter tool, segmentation, bound corpus, policy (`automatic` by default, or `on_demand`), host (Q-124). Module C subscribes to `ref_updated` and starts the library Workflow "Update the source" (convert, findings, propose) for each connection. A new value kind `source_version` (`<source>@<commit>`, the kernel's `CollectionVersionRef`): the connector materialises that exact commit into the run folder and checks the commit ID, so tools never resolve paths themselves (it covers Q-97 for sources). The RG converter as a reviewed Python tool. Provenance takes the old commit from the last merged import and the new one from the event | Two fixture commits: the Sources page says "upstream at B, imported A"; the event starts the Workflow on the host's connector; the change set's provenance names A and B as server facts; with `on_demand` nothing starts until someone asks; an offline host leaves the Thread waiting, and says so | 1.5 d | [processes.md](../components/processes.md) P-6 (value kind), [workflows.md](../components/workflows.md) (a ref-event trigger), content.md (artifact schema, provenance) | `server/src/dmw/content/corpus/`, `threads/` (trigger, proposed to the engine lane), `connector/src/tools/`, `tools/rg/`, `server/seed/library/`, `frontend/src/features/sources/` | M3-10, Q-124 |
| **M3-2** | Segment-level changes and a text diff in corpus change sets (round 1, unchanged; being built) | as round 1: one changed segment with its diff, the unchanged one unchanged; the full RG update within limits | 1 d | content.md, As built M3-2 | `server/src/dmw/content/services/`, `frontend/src/features/importProposals/` | — |
| **M3-3** | Impact report per Q-115 (b). Each module answers "what of mine rests on these document versions": B (annotation sets, few-shot `source`), C (Thread subjects), D (results). A pure kernel function classifies each anchor: text unchanged, moved (quote found once), changed, removed. Findings join the review; the merge needs an acknowledgement (R-3). After the merge: one bulk curator decision carries unchanged and moved anchors forward as proposed revisions (generation `carried_forward`, IRIs kept per Q-118); changed and removed ones are flagged for re-review, re-run or withdrawal (Q-78's `withdrawn` built here) | A result on the changed segment is `changed`; one on the unchanged segment of the same document `unchanged`; one on an untouched document absent; one bulk decision carries the easy ones; each changed one ends in a recorded decision; old dataset versions keep their digests | 2 d | [reviews.md](../components/reviews.md) R-5, [knowledge-data.md](../components/knowledge-data.md) K-1, [threads.md](../components/threads.md) | `server/src/dmw/kernel/` (pure), `content/services/`, `data/knowledge/services/` (a public read, owned by lane X), `frontend/src/features/reviews/` | M3-2, Q-78 |

### Lane X · ontology base, extraction and release

| ID | What | Acceptance check | Effort | Spec it changes (proposed) | Folders | Needs |
|---|---|---|---|---|---|---|
| **M3-12** | The ontology base, a prerequisite of M3-4. The pin is an input: Daniel's `rgo-0.5.0-rg-vi-02029` at `d084bada` (FCO 0.7.0, FCX 0.1.4, RGO 0.5.0, extraction rule 1.4), repinned when he tags. One reviewed ontology change set in the RG project: the modules, the namespace move (`rg:` to `fco:` and `rgo:`, including the three `dmw-provenance@1` terms), shapes and label list remapped, competency questions kept or mapped; Daniel's worked regests (`rgi_RG_III_01482.ttl`, `rgi_RG_VI_02029.ttl`, `rgi_instances.ttl`) as reference examples pinned to that version; the four starter examples replaced by build-out runs on their entries (no bridge, no carry-over of the old core's classes: [phase 3](../demo/rg/ontology-move-phase-3.md), 2026-10-21); the evidence pattern instance data uses (FCO's factoid and source pattern) written down for M3-4 | The change set passes the conflict check and term alignment; the competency questions and shapes run green on Daniel's regests; no seed or code still names `core2duo`'s namespace except history | 3 d | the RG seed README; [identifiers.md](../components/identifiers.md) (namespaces); roadmap row "Move the RG project to FCO" | `server/seed/rg/` (lane X owns it for this milestone) | Johannes's pin (decided 2026-10-20) |
| **M3-4** | Instance-data extraction (Q-113, in full). Output kind `instance_data` in a step's output contract (W-6). MCP `submit_instance_data`: Turtle plus one evidence span (`SegmentRef`, quote) per statement; refuses a quote it cannot find and a statement without evidence. Shapes of the pinned ontology gate it before recording. K-3 builds the instance graph in the pattern M3-12 wrote down, plus its provenance graph. Individuals' IRIs `{base}/extractions/{thread}/{entry}/entities/{local}`, kept by revisions (Q-118 (b)). The ABox view reviews it. Library step and Workflow "Extract instance data from the entry" | A fictional entry yields a result with individuals, every statement traced to a span; a statement without evidence is refused; a shapes violation shows before acceptance; the package is byte-stable | 3 d | knowledge-data.md K-1, K-3; workflows.md W-6; [mcp-endpoint.md](../components/mcp-endpoint.md); [abox-view.md](../components/abox-view.md); identifiers.md | `server/src/dmw/data/knowledge/graphs/`, `api/mcp/tools/`, `server/seed/library/` | M3-12 (RG Workflow only) |
| **M3-5** | Releases for a viewer: model graphs (ID-3's fixed name) and source graphs (document and segment versions; text per Q-126); stable IRIs through `prov:wasRevisionOf` lineages; no union copy (RS-2: QLever's default graph is the union); the export guard: before a `PUT`, read the graph and compare with the last receipt's digest, refusing `export_target_changed` until the change has been captured | The release loads into QLever and NRESE (exchange test extended); a changed target graph blocks the push; an unchanged one pushes | 1.5 d | knowledge-data.md K-5, K-7; identifiers.md ID-3 | `server/src/dmw/data/knowledge/` | M3-4, Q-126 |

### Lane R · ResearchSpace, local

| ID | What | Acceptance check | Effort | Spec it changes (proposed) | Folders | Needs |
|---|---|---|---|---|---|---|
| **M3-6** | **Revised 2026-10-21.** ResearchSpace v4.1.0 by digest, QLever only (Q-120), retain the token proxy (Q-128), bounded memory, reproducible loopback `rs-up` / `rs-down` outside `just check`. QLever remains a `graph_store` target. RG text is allowed on the server (Q-125); a server profile needs configured HTTPS origins and protected internal endpoints. Generate pages/labels for discovered classes and generic proposal forms from supported versioned shapes/patterns (Q-129, ADR-0025 §5), including real released FCO/RGO patterns; report unsupported paths and route them contextually to DMW. Model pages remain read-only with a modelling action. Forms use M3-7b's proposal persistence, not shared-graph CRUD. Data links to ResearchSpace and pages back to `/id` | Real pinned stack renders class/individual pages and labels, preserves configuration on restart, and submits a supported FCO/RGO correction through M3-7b. Coverage manifest identifies editable/read-only paths. Fictional integration data tests the deployed path; server text placement is not blocked by the old local-only rule. Teardown removes owned disposable resources | 2.5 d original; generator/adapter delta to re-estimate | knowledge-data.md K-7; identifiers.md; ADR-0025 §5 | `compose.researchspace.yml`, `tools/researchspace-config/`, `frontend/src/features/data/`, `justfile` (proposed to its owner) | M3-7b persistence contract, M3-8b identity, Q-129 recommendation |
| **M3-13** | Search on QLever. A spike first: does QLever's text index cover literals added by SPARQL Update? Then the 38 `bds:search` template queries rewritten to QLever's text search, as files the M3-6 tool ships; if updates are not covered, the local stack rebuilds QLever's index after a DMW push | Keyword search and the Finder find a fictional person's label and the dataset title | 2 d | none in DMW (ResearchSpace configuration) | `tools/researchspace-config/`, `compose.researchspace.yml` | M3-6 |

### Lane K · ResearchSpace as a DMW process

| ID | What | Acceptance check | Effort | Spec it changes (proposed) | Folders | Needs |
|---|---|---|---|---|---|---|
| **M3-7a** | **Revised 2026-10-21; proposed ADR-0025.** Library Workflow "Correct knowledge data": a human `review_output` answer against an identified published result revision, durable proposal envelope, checks and curator inbox (Q-124). Module D creates `corrected` revisions with editor, evidence, surface, `prov:wasRevisionOf` and stable IRIs. Show base/proposed/current, send-back/comments and attributable curator fixes; decisions name the candidate head. Dataset versions contain one accepted revision per lineage. Retain full provenance behind a compact expandable summary; retain ADR-0003 merge semantics | A real correction names historian, Workflow and base publication; send-back/fix/review records every actor. A stale decision fails. Version k stays byte-identical; k+1 contains the accepted revision. Compact provenance expands to the same complete change graph | 2 d original; inbox/envelope delta to re-estimate | knowledge-data.md K-1, K-5, K-8; workflows.md W-11; inbox contract; ADR-0025 | `server/src/dmw/data/knowledge/services/`, `server/seed/library/`, `frontend/src/features/data/` | ADR-0025 contract; M3-5 for release integration |
| **M3-7b** | **Revised 2026-10-21; R5 returned, Q-127 stand-in dropped.** Implement real ResearchSpace save-time proposal capture (ADR-0025): old/new quads, immutable base/publication, authenticated human binding (M3-8b), evidence, form/rule versions and times. Durably record before acknowledging save, deliver one Workflow answer with retry/crash recovery. Protect release graphs from direct writes; keep pending records outside export scope. Resolve stale bases explicitly, preserve proposals through republication and acknowledge the resulting accepted publication. Store diffs are drift alarms only | On real ResearchSpace/QLever: distinct users, deletion and A→B→A remain attributable; retry gives one answer; actor spoofing and raw release-graph writes fail. Republish with a pending proposal; its record survives. Conflicting and disjoint changes get explicit resolution/rebase and renewed review; failed export stays "accepted, not published" | Re-estimate after real persistence/security spike; old 1 d estimate withdrawn | knowledge-data.md K-8; proposed amendment to ADR-0014; ADR-0025 | `server/src/dmw/data/knowledge/connected_apps/` (new); ResearchSpace persistence/configuration contract coordinated with lane R | M3-7a, core M3-6 stack, M3-8b; ADR-0025 |
| **M3-14** | Q-121. Model graphs are read-only in ResearchSpace (no forms, M3-6). A captured statement whose subject or predicate is a term of the project's model graphs, or which types something as a class or property, is not applied as data: it starts modelling mode's "Propose the model change" with the statement and its page as evidence and the editor as a participant; term alignment, shapes, competency questions and change-set review apply. A correction with no fitting term is recorded as a model gap (Q-112) | A fixture label change on an RGO class opens a modelling Thread, and its change set fails AL checks until aligned; no data result changes | 1 d | workflows.md (a Thread started from a captured edit), reviews.md | `server/src/dmw/data/knowledge/connected_apps/`, `server/seed/library/` | M3-7b |
| **M3-8a** | **Revised 2026-10-21.** Stable random pairwise app subjects and exact issuer/subject bindings in A, plus companion actor links, recorded linking and tombstones (ADR-0024). ResearchSpace gets an opaque `preferred_username`; it is not the OIDC identity key. These are pseudonymous identifiers, not anonymous/non-personal data | Stable across rename/restart; distinct app sectors differ; no email/name-derived key; duplicate/unproved links fail and historical actors remain resolvable | 0.5 d original; linking delta to re-estimate | accounts.md (outward subject registry); ADR-0024 | `server/src/dmw/accounts/` | ADR-0024 contract |
| **M3-8b** | **Revised 2026-10-21; R4 returned.** Proposed ADR-0024: pinned Hydra OIDC engine with DMW login/consent and existing A accounts/sessions, no Kratos or additional Java service. Real ResearchSpace OIDC client, pairwise claims, private admin/storage, Code/PKCE validation, current-account checks, disable/logout/recovery and actor binding to M3-7b. Disable ordinary local human credentials as well as hiding the form. Measure full-stack RAM including persistence. No manually supplied editor stand-in | Two fictional approved users sign in to real ResearchSpace and edits map to their DMW accounts; disabled/nonmember users cannot submit from cached tabs. Test link/rename/restart, wrong issuer/audience, replay, callbacks and key rotation/restore; prove proposed five-minute companion revocation bound and memory fit | Re-estimate after interoperability/RAM spike; old 1–3 d estimate unverified | accounts.md (outward OIDC bridge, distinct from incoming `IdentityProvider`); ADR-0024 | `server/src/dmw/accounts/`, `compose.researchspace.yml` | M3-8a; ADR-0024 |

### Lane-free

| ID | What | Acceptance check | Effort | Spec it changes | Folders | Needs |
|---|---|---|---|---|---|---|
| **M3-9** | Acceptance: the opt-in round-trip test below; the click path on a local RG sample; a rehearsal; sanitized screenshots; `docs/demo/mvp3/` walkthrough | The test passes twice from a fresh stack; the click path runs without a fallback | 2 d | none (records facts in As built) | `server/tests/mvp3/`, `docs/demo/mvp3/` | everything |

**Total (original estimate; M3-6/7/8 delta pending re-estimate, 2026-10-21):** about 31.5 person-days (M3-8b at 2 d): lane S 11, lane X 7.5, lane R 4.5, lane K
6.5, M3-9 2.

**Critical path, revised 2026-10-21 for M3-6/7/8:** the original release path is
M3-12 → M3-4 → M3-5 → M3-7a → M3-9; lane S remains as planned. The real M3-6/7/8
persistence, identity and resource-fit spikes now determine the remaining duration;
the old research-return contingency and one-to-three-day tail estimate no longer apply.

**2026-10-21 · work after research return:** R4/R5 are available.
M3-6's core stack, M3-7a's proposal/Workflow contract and M3-8's identity integration
can proceed together against the proposed ADRs; generated editable forms wait for the
M3-7b persistence contract, not another research report. Core stack startup does not
depend on the finished forms. End-to-end acceptance requires the actual OIDC login,
ResearchSpace save and publication acknowledgement. Fixtures test these paths; a
detection-only correction or manually asserted actor does not complete them (Q-127).

**Lanes and ownership:**

| Lane | Milestones | Owns | Coordination |
|---|---|---|---|
| S | M3-10, M3-11, M3-1, M3-2, M3-3 | `server/src/dmw/content/hosting/`, `content/corpus/`, `api/routes/git/`, `connector/src/workspaces/`, `tools/rg/`, `frontend/src/features/importProposals/`, `reviews/`, `connectors/`, `sources/` | protocol messages and the ref-event trigger are proposed to the engine lane, which owns `threads/**` and the connector hub; M3-2 has its own helper now |
| X | M3-12, M3-4, M3-5 | `server/seed/rg/`, `server/seed/library/`, `server/src/dmw/data/knowledge/graphs/`, `services/`, `api/mcp/tools/` | lanes S and K hand their library Workflows to lane X |
| R | M3-6, M3-13 | `compose.researchspace.yml`, `tools/researchspace-config/` | `justfile` recipes proposed to whoever owns it |
| K | M3-7a, M3-7b, M3-14, M3-8a, M3-8b | `server/src/dmw/data/knowledge/connected_apps/`, `server/src/dmw/accounts/`, `frontend/src/features/data/` | M3-7a's service changes in `data/knowledge/services/` are proposed to lane X |

## Acceptance scenario

### The round-trip test (opt-in, fictional data)

`server/tests/mvp3/test_round_trip.py`, run like the exchange test
([exchange.md](../demo/2026-10-21/exchange.md)): environment flags for MongoDB, QLever and
ResearchSpace; skipped with a message without them; Docker started by `just rs-up`, never
by the test. Fixture: a local "upstream" Git repository with three fictional register
entries (`Fabelbach`, invented names), commit A, and commit B that changes one regest of
entry 1, adds entry 3 and leaves entry 2 alone. Two fake connectors with separate data
folders stand for two PCs of the same user.

| # | Step | Checks |
|---|---|---|
| 1 | Mirror the upstream into DMW's Git host at A; connect the corpus; first import | corpus version c1; provenance names A from the host's record |
| 2 | Connector 1 opens its hosted workspace and writes a note; connector 2 pairs | connector 2 has the note and the source at A |
| 3 | Extract entries 1 and 2 against the fixture ontology; accept; dataset version 1; export to QLever | model, source and release graphs in QLever; version 1's digest recorded |
| 4 | Commit B upstream; the mirror fetches | one `ref_updated`; connector 1 (`automatic`) moves to B between turns; connector 2 (`on_demand`) reports "update available" |
| 5 | "Update the source" starts by itself on the host | one corpus change set: entry 3 added, entry 1 changed (one segment, with diff), entry 2 unchanged with the same `ID @ version` |
| 6 | Impact report; acknowledge; merge; bulk carry-forward; re-run entry 1 | entry 1's result on the changed segment is `changed`; the rest carried forward with their IRIs; dataset version 2 exported; version 1 unchanged |
| 7 | ResearchSpace | class and individual pages answer with label and DMW IRI; a keyword search finds the individual |
| 8 | Correct a statement through "Correct knowledge data" from DMW's own surface | one revision authored by the fictional historian; version 3; version 2 unchanged |
| 9 | **Revised 2026-10-21:** edit a statement in real ResearchSpace as the historian signed in through DMW; no detection stand-in (Q-127) | one durable proposal/step answer naming account, base publication, old/new quads and evidence; retry adds nothing; republishing preserves the pending record; unexpected graph drift still blocks a push |
| 10 | Edit an RGO class label in ResearchSpace | a modelling Thread opens with the edit as evidence; no data result changes |
| 11 | Curator accepts the correction; dataset version 4; export | ResearchSpace shows the corrected value; a new read finds nothing; versions 1 to 3 byte-identical |
| 12 | Clean up | the test's graphs and repositories removed; containers stopped by `just rs-down` |

### The click path (local RG sample)

A fresh local stack; RG_data mirrored into DMW's Git host at an older commit; the RG
project on FCO 0.7.0 and RGO 0.5.0; two browser profiles (historian and curator); two
paired connector data folders; `just rs-up`. Screenshots are sanitized or fictional.
**Revised 2026-10-21 for M3-6/7/8 (Q-125):** RG text may also live on the server;
the old PC-only restriction is superseded. This local click path remains a reproducible
demo. The identity/proposal path uses its actual configured origins, including HTTPS
when deployed on the server.

1. Workspace: the historian's notes and RG_data on PC 1; pair PC 2; the same workspace.
2. Sources: "Repertorium Germanicum, connected to RG_data `main`"; the mirror fetches the
   newer commit; the workspace moves; "Update the source" runs by itself and proposes.
3. Reviews: the change set, the diff of one regest, the impact report (the saved run on RG 6
   `10600302`, its few-shot example and annotation set); bulk carry-forward; merge.
4. Extract instance data on two entries; review in the ABox view; accept; release; export.
5. Open in ResearchSpace: class page, individual page, search, the link back to DMW.
6. As the historian, signed in through DMW: correct a date in ResearchSpace.
7. DMW: the correction waits as a step answer in "Correct knowledge data", with who and
   when; the checks pass; the curator accepts; release; export; ResearchSpace shows it.

## ADRs to propose

- **[ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md)** (drafted):
  hosted workspaces, DMW's own Git host, source control as a port.
- **Instance data as knowledge data** (Q-113, Q-118): a second output kind in module D and
  how individuals are named; it amends Q-43's second kind. Written with M3-4.
- **2026-10-21 · [ADR-0025](../adr/0025-write-back-from-companion-apps.md)** (proposed,
  Q-116/Q-121/Q-129): R5-based proposal capture; amends ADR-0014's backward direction.
- **2026-10-21 · [ADR-0024](../adr/0024-identity-for-companion-apps.md)** (proposed,
  Q-117): R4-based outward OIDC with DMW account authority.

## Risks to the plan

| Risk | Effect | Fallback |
|---|---|---|
| `git http-backend` on Windows behaves differently from Linux | M3-10's local development is slower | run the host in the local Linux container stack; Windows runs the client side only |
| A pure-JS Git client misses a feature on Windows (case-insensitive paths, long paths) | M3-11 slips | the user's own Git behind the same `WorkspaceSync` port |
| The ontology move uncovers modelling gaps in RGO 0.5.0 for the starter regests | M3-12 runs long; M3-4's RG Workflow waits | M3-4 is accepted on the fictional ontology; gaps go to Daniel as issues |
| QLever's text index ignores updates | M3-13 needs index rebuilds | rebuild after each DMW push on the local stack |
| **2026-10-21 · M3-7b:** pinned ResearchSpace form persistence cannot call the proposal service safely | Real capture needs a persistence extension | Build/test that extension; contextual DMW editing serves unsupported operations but does not complete the required ResearchSpace round trip |
| **2026-10-21 · M3-8b:** Hydra/client compatibility or complete-stack RAM does not fit | Recommended composition cannot be accepted as working | Record measurements and revise ADR-0024; no shared editor identity or unsupported "lightest provider" claim |


## As built: lane R, M3-6 and M3-13 (2026-10-20)

**2026-10-21 note:** the following records historical work, not completion of revised
M3-6/7/8. Q-125 permits server RG text; Q-128 retains the proxy. Q-127 drops stand-ins;
the fictional fixture forms below are not the real ADR-0025 capture path. Q-129's
generic-form recommendation is now in proposed ADR-0025 §5; no universal form coverage
or live OIDC result is implied by the older acceptance evidence.

Built provisionally, awaiting acceptance for Q-128 and Q-129. Q-119, Q-120 and Q-121
are followed: local loopback endpoints, QLever as the only store, no forms on model
term pages. No exporter, API, connector, library seed or upstream repository changed.

- `compose.researchspace.yml` starts the trial's v4.1.0 image by digest, the pinned
  QLever and nginx token proxy. ResearchSpace has a 1 GiB JVM heap; QLever has a 1 GiB
  query budget and a 256 MiB index build budget. Container limits total 4 GiB plus
  64 MiB. `just rs-up` prepares local template overrides; `just rs-down` removes the
  stack and both volumes. Both stay outside `just check`.
- `tools/researchspace-config` is a versioned Python package and has a `dmw-tool/1`
  entrypoint, with pinned dependencies. It reads explicitly named release model
  graphs and a configurable type/label list, generates resource configurations,
  Finder entries, read-only model pages, datatype fields and forms for configured
  instance types only, and writes `preferredLabels`. Model-declared subproperties of
  `rdfs:label` also become label paths. The tool's generated files are host derived
  data; its manifest alone enters a Thread. See the package README for local install
  commands and the reviewed-tool entrypoint, ready for import into a project.
- The Data view links extraction IRIs and individual dataset version IRIs through
  `VITE_DMW_RESEARCHSPACE_URL_PATTERN` (URL-encoded `{iri}`). Generated pages link back
  to the DMW `/id` IRI. External ontology terms link to their containing release
  model graph (the module item version, ID-3), rather than the ontology website. The German key deliberately holds the English
  placeholder and remains flagged by `npm run i18n:stale`.

**M3-13 spike.** On the pinned QLever image, a SPARQL Update inserted one fictional
`Moonquillfictional` label. Ordinary SPARQL found 1 row immediately. Both
`ql:contains-word`/`ql:contains-entity` and `ql:has-word` found 0. The built-in
`cmd=rebuild-index` returned success but text search still found 0. Rebuilding the
RDF and text indexes with `qlever-index -W` made the updated acceptance label
`Moonquill fictional person` searchable (1 matching person). This follows the separation described in QLever's
[text search documentation](https://docs.qlever.dev/text-search/).

The local gateway therefore waits five seconds after successful writes settle,
blocks requests while exporting all named graphs and rebuilding RDF plus text, and
then resumes them. It stops only its own QLever child process, has no Docker socket,
keeps the persisted old index on a failed build, and recovers a partial directory
swap on restart. DMW continues to push with its unchanged Bearer `graph_store`
exporter to port 10216. Nothing needs a ResearchSpace Basic-auth exporter.

The pinned release WAR contains **30** `bds:search` occurrences in **22 files**
(26 HTML occurrences and four LDP configuration queries), rather than the trial's
38. All 30 are inventoried in the package's `search/manifest.json` and rewritten,
including help/tutorial examples. Runtime preparation extracts the pinned AGPL WAR,
checks the original SHA-256 of each entry, and applies the repository's small rewrite
rules. No upstream templates are stored in the repository. Prefix/all-word matching
works; constant scores provisionally replace Blazegraph's relevance ranking and cutoff.
Large or long-lived datasets and concurrent
editing remain unmeasured; this is the local MVP stack, not a production index service.

**Acceptance evidence.** In a clean `git archive HEAD` snapshot plus lane R files,
using only fictional fixtures and `dmw-lane-r-mongo` on loopback port 27101:

- The opt-in `test_real_researchspace.py` pushed a genuine DMW release plus fixture
  model/entity graphs through `GraphStoreExporter`: **5 graphs, 134 quads**, every
  graph count checked at the target. It installed **7 configuration graphs**.
- Class and individual templates contained their DMW IRIs and backlinks; ResearchSpace's
  own label resolver returned `Fictional person` and `Moonquill fictional person`.
  Keyword queries through ResearchSpace found **1 row each** for the person, the
  fictional dataset and the release title `Fictional register persons`. The Finder's
  navigation/configuration/type join also found **1 row each**.
- A QLever restart preserved **96 resource configurations**, including the generated
  three. The test's `finally` stopped the stack and asserted **0 owned containers and
  0 owned volumes** afterwards. It refuses occupied ports or an existing stack.
- A browser pass selected the generated Finder entries. `neverfoundfictional` gave
  **0** results; `moonquill` gave **1** person; `register` gave **1** released dataset.
  The class page linked to its DMW IRI and exposed **0 forms**.
- Memory after browser use: ResearchSpace **1.122 GiB**, QLever **127 MiB**, proxy
  **12.83 MiB**, about **1.26 GiB** total. After the final acceptance restart: **1.137 GiB**,
  **26.08 MiB**, **12.64 MiB** respectively. These are samples, not peak measurements.
- The five generator/entrypoint tests pass, including deterministic configuration,
  removing stale forms, explicit model graph selection and every search override.
  Both live ACP turns used the real connector setup: Claude Code and Codex completed,
  each called `doc-1` once and answered with Sonstwo. `just check` passed on the clean
  snapshot: **1,041 server tests**, **413 web tests**, **247 connector tests**, and all
  tool gates passed (four server opt-in skips and one connector opt-in skip).

**Provisional decisions.** Q-128 uses the local nginx proxy now. No upstream issue or
pull request was opened. Proposed upstream fix: set the Bearer repository's writable
flag in `SPARQLBearerTokenAuthRepositoryFactory` (`result.setWritable(...);`, using
its configured writable value). Johannes decides whether and under whose name to
submit it. Q-129 uses only the two fictional editable fixture types, `Person` and
`Dataset`, supplied as configuration. Their forms write to an isolated local fixture
edit graph; this is not the R5 correction adapter and cannot modify model/release
graphs. Johannes still chooses the real RG edit types after M3-12 and accepts or
replaces the provisional settings. Search relevance ranking is a further reversible
local default, recorded above.

Images retained for reuse (`docker image ls` sizes): ResearchSpace **646 MB**, QLever
**759 MB**, nginx **73.6 MB**, and test MongoDB 8.0 **1.27 GB**. No image pruning.

Cleanup removed the owned stack and its volumes, the test MongoDB and its anonymous
volumes (213 MB of fixture data), and 2.14 GB of snapshot/source scratch (logical file
sizes). The reusable wheel and tool dependency caches remain. Local gate, live-turn and
acceptance logs remain under `../.local/lane-r-*.log`.

**Lane R no-copies rework (2026-10-20).** Removed the 22 copied HTML/TriG files
and their copied licence. Only the source inventory, original file digests and small
rewrite rules remain. `rs-up` extracts from the image digest in compose into a
short-lived stopped container and temporary WAR; it checks every raw digest before
writing overrides under `.local/researchspace`. Both extraction resources are cleaned
on failure as well as success. The reviewed model generator stays offline and emits
only DMW configuration. Tests use small fictional HTML/SPARQL/JSON/TriG snippets and
check rejection of changed upstream bytes. Q-128/Q-129 remain provisional as above.

The reworked real opt-in acceptance passed in **114.91 seconds** in a clean snapshot:
**22 original SHA-256 checks**, **30 rewrites**, **5 graphs / 134 quads**, **7 installed
configuration graphs**, and **1 row each** for all three keyword searches and their
Finder joins. Class/individual pages and labels passed again. Restart preserved
**96 resource configurations**. Teardown left **0 ResearchSpace containers / volumes**.
The final memory sample was ResearchSpace **1.205 GiB**, QLever **26.04 MiB**, proxy
**14.62 MiB** (about **1.245 GiB** total). Both real-configuration live ACP turns
completed and called `doc-1` once. The rebuilt wheel has **13 entries / 13,580 bytes**
and no HTML/TriG source assets; the **10 fictional package tests** pass.

The rework gate used another clean `git archive HEAD` snapshot with only lane R
changes and independently installed dependencies. Core/server checks passed:
**1,050 server tests, 4 opt-in skips** (1,285.52 seconds). The first frontend run
hit the existing live-validator generation test's 5-second timeout (6.277 seconds);
the unchanged full frontend check passed on retry: **422 tests**, lint, types,
maintainability, translations and build. The real connector ACP turns above used
the required external connector configuration and data directory.

The remaining gate recipes passed in the same snapshot: **253 connector tests,
1 opt-in skip**, and all four tool gates (**10 ResearchSpace, 37 RG, 36 annual-report,
23 text-corpus tests**). No source/test settings were changed for the frontend retry.
The split gate was `just check` through core/server, then
`just check-web check-connector check-tools` after that timeout; both live ACP turns
also passed, as required by the verify skill. No API/schema regeneration was needed.

Rework cleanup removed the owned MongoDB (including anonymous volumes), the
**2,016,653,452-byte** snapshot and the **107,238,738-byte** extraction WAR
(**2.12 GB** logical scratch total). There are no owned containers or named volumes
left. The rebuilt small wheel, dependency caches and the four images listed above
remain for reuse; image sizes are unchanged. Rework logs remain alongside the earlier
logs under `../.local/lane-r-rework-*.log`. No push or upstream submission was made.

## As built: lane S, M3-10 DMW's Git host (2026-10-21)

Built provisionally, awaiting acceptance of [ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md)
(accepted 2026-10-21 in principle; the push and maintainer rules below decide who may push
or merge, so they wait for Johannes). The ADR wins where this plan's row predates its
revision (Q-122 to Q-125). The full description is in
[content.md](../components/content.md#as-built-dmws-git-host-m3-10-2026-10-21).

**What works** (all with fictional data, the real `git` as client against a live server):
clone, fetch, partial clone and push over smart HTTP at `/git/<collection id>.git`; a wrong
token gets `401` and no bytes; a reader clones but cannot push; a removed member loses
access; `main` of a corpus or project content is refused with Git's own `ng` report and a
pushed branch becomes a proposal ref; a source's maintainers push `main` fast-forward only;
a workspace member pushes only `users/<own id>/...`; an oversized push is refused and leaves
no ref; one `ref_updated` per ref movement (push, mirror, merge), ordered per ref, replayable
by cursor, and rebuilt from the refs if the server stopped between a move and its event; a
pull mirror of a local "upstream" moves a source forward with one event per moved branch and
refuses an upstream that rewrote history. The shared port-level conformance checks
(`server/tests/source_control/contract.py`, eight checks) are the SC acceptance a future
NRESE adapter runs with its own `HostHarness`.

**Departures from the plan row.**

- The quarantine is a Git namespace (`refs/namespaces/q/`) in the same repository, not a
  second intake repository; B moves the refs after checking policy and objects.
- A refused push is refused before Git receives a byte (the command list is read first), so
  the client sees `ng <ref> <reason>`; a CAS race after Git accepted the pack is logged only.
- A pushed branch becomes a proposal ref `refs/heads/proposals/<user>/<branch>` plus its
  event; creating a change set record for it in the Reviews inbox is not built.
- The "connector's device token" is a scoped token of kind `git_access` (project and user),
  issued to a connector by the server (M3-11); personal tokens come from
  `POST /api/projects/{id}/git-tokens`.
- Events live in `<repository>/dmw-ref-events.jsonl`, not MongoDB.

**Left, for Johannes or later:** private areas (owner-only storage), the GitHub backup
mirror (nothing created, nothing configured), HTTP rate limits on failed authentication,
SC-24 operational checkpoints, a size cap on a mirror fetch, forged-author tests (the pusher
is the token's user, so commit text decides nothing).

**Gate:** in a clean snapshot of HEAD plus these changes: ruff, format, mypy, import-linter and
`pytest` with a disposable MongoDB (1352 passed, 4 opt-in skips), core boundary, distribution
and the web check.

## As built: lane R, M3-8 sign-in (2026-10-21)

Built provisionally, awaiting acceptance (who may sign in to a companion app), on the
accepted ADR-0024. The detail, the departure from pairwise subjects, the findings on
ResearchSpace 4.1.0 and the memory figures are in
[accounts.md](../components/accounts.md#as-built-sign-in-for-companion-apps-m3-8-2026-10-21).
Done: links and pseudonymous subjects in module A, Hydra login/consent/logout bridge,
disable with recorded and retried revocation, the real login from DMW through Hydra to
ResearchSpace (one authenticated ResearchSpace session per historian; the principal is the
pseudonym), no local human credential in ResearchSpace. The signed-in historian reads through
ResearchSpace's SPARQL endpoint as `…/user/<pseudonym>` and cannot run raw updates (the
401/403 was an upstream ini defect, see accounts.md). Open: the edit-to-account proof
belongs to M3-7; the five-minute session bound, key rotation and restore are untested.


## As built: lane X, M3-4 and M3-5 (2026-10-21)

Built provisionally where it decides who may accept a result (the curators of the producing
step, Q-75 stays open). Facts and departures are in
[knowledge-data.md K-9, K-10 and "As built"](../components/knowledge-data.md) and
[workflows.md](../components/workflows.md#as-built-instance-data-extraction-m3-4-lane-x-2026-10-21).

- **M3-4.** Output kind `instance_data`, tool `submit_instance_data` (Turtle statements, each with
  evidence spans found by quote), a gate of model terms and shapes before anything is recorded,
  `entity:<local>` individuals with stable IRIs under their lineage's first result (Q-118 (b), no
  matching), the graph builder and provenance, the review body and extraction page, the library
  Workflow "Extraction: extract instance data". The acceptance rows pass on the fictional
  ontology (`test_instance_data_check`, `test_instance_data_graphs`, `test_instance_data_routes`):
  a result with individuals, every statement traced to a span; a statement without evidence, a
  quote not in the text, a model term that is not there and a shapes violation are each refused
  with every problem listed; the package is byte-stable. The RG Workflow on Daniel's RGO 0.5.0
  and FCO 0.7.0 was not run against a model (no paid agent turn was made).
- **M3-5.** A release carries model graphs (one per ontology module version, blank nodes
  skolemised) and source graphs (full document text with every part, Q-126), rebuilt from the
  versions it records; the export guard refuses `export_target_changed` after a read-back
  compared by value. Checked against the Graph Store stand-in. The opt-in exchange test is
  extended for QLever and NRESE; see the report for whether it was run against the real engines.
- **Extraction Workflow (W-14).** The planner and the assembler are pure and tested; the unit
  executor, resume, built-in tool steps and the ABox batch items are not built.

## As built: lane S, M3-11 hosted workspaces (2026-10-21)

Built provisionally, awaiting acceptance of ADR-0022 and of who may change a workspace's
mounts (contributors). The ADR's revision wins over this plan's row: one shared cloud
workspace **per project** (not per user), personal branches, selective checkout, no full
source checkout on any PC. Details: [content.md](../components/content.md#as-built-hosted-workspaces-m3-11-2026-10-21).

**What works.** The server describes a project's workspace to each connected connector
(`workspace.changed`, `workspace.source_moved`, feature `workspaces/1`) with a Git token
for that connector and project. The connector keeps `work/` on the user's branch, autosaves
with a fast-forward push when no turn runs, moves a diverged PC to its device branch and
merges back (a real conflict is left to the user), holds the selected paths of each mount at
its pinned commit (a treeless one-commit fetch and a sparse checkout; nothing for a mount with
no selection), moves nothing while a turn runs, never saves secrets or caches, and keeps the
token out of its state file. `automatic` mounts follow the source's `main`; `on_demand`
mounts announce the news once and move when asked. Checks: the connector's two-PC tests with
real Git against a local bare "server" (8), the server's workspace service tests (3), and a
live-server test with a fake connector channel and real Git (token clone, save to the user's
branch, `main` refused, a second PC gets the note, device branch, source movement).

**Transfer budgets** (SC-7, SC-8, scaled fixture of 3,000 entries; see content.md): cold
open 1,242 bytes of 512 KiB, warm 800 of 256 KiB, first materialisation of one entry 77 KB,
update 78 KB. The proposed 1 GiB fixture F is not built.

**Departures.**

- The connector reaches Git through the user's own `git` (the plan's fallback), behind one
  class (`GitCli`); no pure-JS client was added.
- No connector-to-server message: the Git token travels in `workspace.changed`. The
  connector's report of what it holds, and the turn record naming the source commits its
  workspace held, are not built.
- Mounts and their pins are a state file beside the workspace repository, not a MongoDB
  record.
- The guided setup does not list hosted workspaces; no `workspaces` command and no web page
  for mounts or "update available" yet (the state is in `GET /api/projects/{id}/workspace`).
- Private areas are not built (owner-only storage is a separate repository per user, later).

**Checks run** in a clean snapshot of HEAD plus this change: server ruff, format, mypy,
import-linter, pytest with a disposable MongoDB; connector typecheck, lint, tests, size
checks, build; web check; core boundary; distribution. Not run: the tools checks
(untouched), the live Claude Code and Codex turns, `/simplify` and `/code-review` as skills.

## As built: lane S, M3-1 and M3-3, module B's part (2026-10-21)

Built provisionally, awaiting acceptance of ADR-0022. Full description:
[content.md](../components/content.md#as-built-source-connections-and-the-impact-report-m3-1-and-m3-3-2026-10-21).
The acceptance checks of both rows need other lanes' parts and **do not pass yet**:

- M3-1: the event, the request per commit, `automatic`/`on_demand`, the old and new commits as
  server facts and the "upstream at B, imported A" state work and are tested (4 tests). That
  the event "starts the Workflow on the host's connector", the change set's provenance naming
  A and B, and the offline-host message need module C's runner and the RG converter.
- M3-3: the classification and the report for a corpus change set work and are tested
  (9 rule tests, 2 service tests): a result on the changed segment is `changed`, one on the
  unchanged segment `unchanged`, one on an untouched document absent, a quote found once
  `moved`. The acknowledgement, the bulk carry-forward and `withdrawn` are not built.

**Departures.** Connections are a state file beside the source repository, not a project
artifact. The report reads dependents through a port; only few-shot examples are wired.

## As built: lane S, M3-1 complete on the server and connector (2026-10-21)

Built provisionally, awaiting acceptance of ADR-0022 and of Q-124's host rule (the person who
connects a source hosts its update Threads). The engine lane's parts moved to lane S.

**Acceptance (server, `tests/threads/test_source_updates.py`, fictional data, real Git for the
upstream).** Two fixture commits A and B: the first sweep starts the Workflow on the host's
connector; the connector reads exactly A through the turn's source reads; the change set is
proposed and merged, so the connection shows "imported A"; after B is mirrored it shows
"upstream at B, imported A"; one sweep starts the second Thread and a second sweep starts
nothing more; the second change set's provenance names A (old) and B (new) as server facts and
the tool turn records `<source>@B`; an `on_demand` connection starts nothing until
`request_update`; with the host offline the Thread stays saved and the request says "Waiting for
the host's connector to come online", and the next sweep after the connector returns attaches
it. The connector's staging of `source_version` inputs is tested against real Git repositories
(tree and commit IDs rebuilt from the listing, tampering refused, cache reuse). The RG converter's
entrypoint is tested in `tools/rg`.

**Departures from the row.**

- The source reaches the tool through the turn-scoped source-input path (listing plus selected
  blobs, verified against the commit ID), not a Git checkout on the PC.
- A connection names its Workflow version and host; there is no separate converter field (the
  Workflow pins the converter). Connections stay a state file beside the source repository.
- Movements recorded late (`reconcile`) start updates like any other movement (SC-29).
- The Sources page in the web app is not built; the state is in
  `GET /api/sources/{id}/connections`.

**Left.** The library items "Update the source", its step and the converter tool (specs handed
to the library's writer); the web Sources page; server-side preparation without any PC (Q-124's
decision points there; ADR-0022 leaves the runtime seam to a spec change). The ten RG volume
files a step selects are about 45 MB, within the default 2 GiB source-version bound; whether one
replacement import of all 72,070 entries fits `content.maximum_import_bytes` (64 MiB) is not
measured yet.

## As built: lane S, M3-3 module B's decisions (2026-10-21)

The merge acknowledgement, the recorded decisions and the one bulk carry-forward decision are
built in module B, and B's own dependents (few-shot examples) are carried forward by a proposed
change set ([content.md](../components/content.md#as-built-impact-acknowledgement-and-decisions-m3-3-module-b-2026-10-21)).
The acceptance check is **not passed yet**: it names results, so module D must report its
results as dependents and apply `carry_forward` (proposed `carried_forward` revisions, IRIs
kept) and `withdraw` (Q-78 (b), provisional). The port is `DependentSource` in `dmw.content`;
the handoff is with the orchestrator for module D's owner.

## As built: lane R, M3-7, M3-14 and M3-6 forms (2026-10-21)

Built provisionally, awaiting acceptance (who may submit from a companion app). Design and
facts: [companion-proposals.md](../components/companion-proposals.md) (CP-1 to CP-12 and As
built). ResearchSpace saves pass through a DMW-owned gateway and become durable, attributable
proposals against the publication the editor saw. Instance corrections become the historian's
answer in "Correct knowledge data" (lane X). Model edits become a historian-authored module B
change set with a modelling Thread. Published graphs are write-protected at the store. Forms
come only from reviewed SHACL shapes, with a coverage manifest. Open:
- reviewed RG shapes for FCO/RGO forms (RG modellers, lane X);
- (module B idempotency for change sets: done in c13f2462, used by CP-12);
- the live ResearchSpace round trip, and the rework of the opt-in ResearchSpace test.

## As built: M3-9, the round trip (2026-10-25)

Built in the worktree `wt/m3-9`. Fictional data only. Commits: `e5bf9014` (the
ResearchSpace test reworked), `7d5b1c6d` and `7b7e74dc` (two features fixed, below),
`7b630721` (the round-trip test).

**Acceptance check "the test passes twice from a fresh stack": passed.** Each run followed
`just rs-down` and `just rs-up` (new volumes), then
`DMW_TEST_MONGO_URL=… DMW_TEST_QLEVER_URL=http://127.0.0.1:10216
DMW_TEST_RESEARCHSPACE_URL=http://localhost:10217 uv run pytest tests/mvp3 -s`.

| Run | Steps passed | Time | Stack memory after the run |
|---|---|---|---|
| 1 | 12 of 12 | 122.91 s | ResearchSpace 1.221 GiB, QLever 86 MiB, Hydra 23 MiB, its PostgreSQL 37 MiB, gateway 13.5 MiB |
| 2 | 12 of 12 | 146.54 s | ResearchSpace 1.204 GiB, QLever 89 MiB, Hydra 22 MiB, its PostgreSQL 37 MiB, gateway 13.5 MiB |

Logs: `../.local/m39/acceptance-1.log` and `acceptance-2.log`. The memory figures are
samples after each run, not peaks.

**How each step is checked** (`server/tests/mvp3/`; one DMW server on port 8086, which
Hydra and rs-gateway call):

| # | Check as built | Result |
|---|---|---|
| 1 | A real Git upstream, `Fabelbach` (entries 1 and 2 at A), is mirrored into DMW's Git host. The project's owner connects the corpus (Q-124's host) with the library Workflow "Update the source". The background sweep starts it on connector 1. Over HTTP, the corpus change set's provenance names A | pass |
| 2 | Connector 1 gets `workspace.changed`, clones with its token and pushes a note to its branch. Connector 2 pairs as the same user and clones: it has the note and the mounted source at A | pass |
| 3 | The library Workflow "Extract instance data" runs; the fake connector answers the agent turns over MCP. Result (a) is on entry 1's changed regest, (b) on entry 1's head, (c) on entry 2. All are accepted, and version 1 is exported. Model, source and release graphs are in QLever; version 1's package bytes and digest are kept | pass |
| 4 | Commit B changes one regest of entry 1, adds entry 3 and leaves entry 2 byte-identical. One `ref_updated` A→B is recorded, and the `automatic` mount moves to B. A second hosted source of the same upstream, mounted `on_demand`, shows "update available" at A | pass |
| 5 | "Update the source" starts by itself. It makes one corpus change set: entry 3 added; entry 1 changed in one segment, with its text diff; entry 2 unchanged, with the same `ID @ version` | pass |
| 6 | The impact report marks (a) `changed` and (b) `unchanged`; (c) is absent. Then acknowledgement, merge, and the bulk carry-forward of (b) with its IRIs. (a) is re-run as (a'). Version 2 is exported; version 1 stays byte-identical | pass |
| 7 | The historian, signed in through DMW (Hydra), reads through rs-gateway. Class and individual pages carry the DMW IRI and "Open in DMW". The label service gives the class label; the individual's label comes along the generated label paths. Keyword search finds the individual | pass |
| 8 | The historian forks (c)'s Thread with "Correct knowledge data" and answers the step with a corrected name. This gives one `human_review` result by the historian, IRIs kept. The curator accepts it; version 3 follows, and version 2 stays byte-identical | pass |
| 9 | A real ResearchSpace save: the historian's session posts what a generated form posts (`/form-persistence/sparql`) through rs-gateway. It becomes one proposal: the historian's account, publication version 3, one deleted and one added quad, evidence kept, delivered as the step answer. A capture sent twice to DMW, as the gateway retries, gives one admission. Exporting version 3 again leaves the proposal unchanged. A foreign triple in a published graph makes the next export fail with `export_target_changed` | pass |
| 10 | A class-label save through rs-gateway is routed to modelling: the historian opens a change set, with its origin Thread. The extraction list is unchanged | pass |
| 11 | The curator accepts the ResearchSpace correction, and version 4 is exported. Through ResearchSpace, version 4's release graphs hold exactly the corrected date. Exporting version 4 again succeeds, so there is no drift. Versions 1 to 3 stay byte-identical | pass |
| 12 | Every version's graphs are deleted and checked empty, and the test's repositories are removed. `just rs-down` stops the stack afterwards | pass |

**Features fixed at their owner level.**
- `7d5b1c6d`, API (`corpus_change_set_bodies.py`): a corpus change set's provenance body
  dropped `source_version`. It now names `{source_id, old, new}` (step 1).
- `7b7e74dc`, module D (`companion_admissions/`): since M3-3 a version may hold a result
  revision (`…#7/r1`). Admission parsed every member as a Thread entry, so every save on
  such a publication failed with `invalid_version_reference` (steps 9 and 10). Members are
  now result keys, and a proposal's base may be a revision. Regression test:
  `test_revision_members.py`.

**Departures from the table.**
- Steps 2 and 4: M3-11 as built has one workspace per project and a policy per mount, so
  "connector 1 `automatic`, connector 2 `on_demand`" became two mounts. Both PCs belong to
  the project's owner, who may connect the source and so hosts its updates (Q-124).
  "Moves only between turns" is the connector's logic, tested in
  `connector/test/workspaces/hostedWorkspace.test.ts`; the fake connectors do not run it.
- The fake connector answers the converter turn itself. The real RG converter is tested in
  `tools/rg`.
- Step 9's retry is sent by the test, as the gateway would send it: the gateway mints the
  capture ID, so a browser cannot repeat one.
- Step 11's "a new read finds nothing" is checked as a second export of version 4 that
  finds no drift.

**Gaps, each with a proposal.**
- **M3-9-G1 · Superseded values stay visible in ResearchSpace.** Exports never remove a
  graph (K-7), and QLever's default graph is the union of all graphs (RS-2). After step 11,
  an unfiltered read of the petition's date gives both `1431-03-07` and `1431-03-08`.
  **Resolved by Q-137 (a), built in `3a1508a5` (2026-10-25).** Generated pages, form
  reads and suggestions, label paths and Finder read only the named graphs listed in
  the configured release's metadata graph (`dcterms:hasPart`). Ontology module labels
  remain available. Form saves retain the publication target. Generating for an older
  release reads that release; neither DMW nor the exporter removes history. Individual
  pages show associated agents, the Thread result and recorded time from release-listed
  PROV-O graphs. The exporter already includes each result's provenance graph; the
  manifest reports missing provenance membership without changing the exporter.
  Lane R's 222 package tests pass, including generated queries executed against two
  fictional releases in a union-enabled store. No rehearsal stack was started; live
  rendering and QLever text search remain for verification after merge. Ontology model
  graphs must be listed. Shapes are generator configuration and may be supplied separately
  by item-version IRI or a clearly labelled fixture IRI until M3-9-G2 lands with lane X.
  The manifest and coverage report list their IRIs in `separately_supplied_shapes_graphs`;
  their data never widens the release-scoped reads. The round-trip helper stays unchanged.
- **M3-9-G2 · A release carries no shapes.** Forms need reviewed shapes, but K-10 releases
  carry ontology modules only. The test adds the project's shapes item, named by its
  item-version IRI, to the generator's input. Proposal: K-10 adds the reviewed shapes graphs
  to the release. Owner: lane X.
- **M3-9-G3 · New label predicates need a ResearchSpace restart.** The generator writes
  `preferredLabels` into `ui.prop`, which ResearchSpace reads at start only. Proposal:
  generate before `rs-up`, or add a recipe that restarts only the `researchspace` service.
  Owner: lane R.
- **M3-9-G4 · No public read of a lineage's companion proposals.** The test reads module
  D's admission records to find the proposal a real save made. Proposal: a read route that
  lists a result lineage's proposals with their state, for the Data view and for tests.
  Owner: module D (the companion adapter).
- **M3-9-G5 · A flaky teardown.** The injected-crash test in
  `test_companion_captures.py` errored once at teardown under load and passed 4 of 4 when
  run again. Owner: lane R.
- Known before, unchanged: real FCO/RGO forms need reviewed RG shapes (CP-11), and the
  live Claude ACP login on this PC had expired. Re-checked the same evening: the
  connector's dedicated Claude profile is signed in, and a live Claude Code turn through
  `AcpTurnRoute` completed (`live_acp_turn.mjs`, tool call `doc-1`).

**Other checks run.** The reworked `test_real_researchspace.py` passed (47 s): sign-in
through DMW, pages, labels, keyword and Finder search (1 row each), and a raw update
refused. `test_companion_sign_in_live.py` passed (2 tests). Before each commit: ruff,
format, mypy, `lint-imports --no-cache`, `check-python-size`, `check-code-map`, and the
tests touched.
`just check` passed in the worktree at `d5967a58`: 1,773 server tests (7 opt-in skips,
the round trip among them), 562 web tests, 389 connector tests (1 skip), and every tool gate.

### M3-9 click path rehearsal (2026-10-25)

**Acceptance check "the click path runs without a fallback": not met.** The click path ran
once through the real web UI and the real ResearchSpace on a local RG sample (RG_data A
`b5b325e8`, B `91513182`). The real date correction worked, but several steps needed a
fallback. The walkthrough, 16 screenshots and 17 findings (M3-9-C1 to C17, each with owner
and proposal) are in [docs/demo/mvp3/README.md](../demo/mvp3/README.md).

| Click-path step | Result |
|---|---|
| 1 Workspace, second PC | Fallback: workspace and mount by API (no UI). PC 1 lost its device key to PC 2, which shares the same Windows keychain entry (C2), so the two-PC note was not shown |
| 2 Sources, automatic update | Connection by API (no UI). The update ran by itself on the host's connector: 72,696 documents, 39 MB, conversion 2.6 s, proposal in about 17 s |
| 3 Reviews | Regest diff in the UI. Fallback: impact, acknowledgement and merge by API (no UI); the full-RG impact read and merge took longer than the client's time limits but completed. Carry-forward found nothing to carry: the saved run on `10600302` is absent and the seed's saved-run import failed with 422 (C4) |
| 4 Extraction, release | Real Codex turns (288.6 s and 80.6 s); ABox review, acceptance, versions and exports in the UI. Fallback: the Thread's entry selection by API, because the entry search did not answer within 15 s (C7) |
| 5 ResearchSpace | Class and individual pages in the UI. Fallback: keyword search by SPARQL, because the search page did not find the individual (C13). The first sign-in lost its target page (C11); "Open in DMW" showed the resolver's JSON (C12) |
| 6 Correct a date in ResearchSpace | **Real save from the real form** as Hanna, signed in through DMW: proposal `01a17411-7867-7492-a941-ad16d5b64a74`, delivered as the "Correct knowledge data" answer `…#50`. Fallbacks: a fixture shapes graph for `rgo:Regesta`/`fcx:statedDate`, given to the generator only (no reviewed RG shapes, C9); a fixture form configuration, because the generated EDTF field disabled Submit (C10) |
| 7 Curator accepts, release, export | In the UI: Cora accepted at 17:18:43 UTC; version 3 exported (14 graphs). Read through ResearchSpace, the graphs version 3 lists hold only `1451-02-27`; ordinary pages show both dates (C15, same as M3-9-G1). Versions 1 and 2 kept their digests |

Owners of the main fallbacks: web app (workspace, connection and impact screens), connector
(device keys per data folder), RG modellers and lane X (reviewed shapes), lane R (EDTF
fields, sign-in target, search entry point, publication-scoped pages).
