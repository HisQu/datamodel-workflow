# MVP 3 · Scope and acceptance

Status: round 2, proposed 2026-10-20, revised to Johannes's decisions on Q-113 to Q-121 ·
Source: Johannes's definition
([johannes-intent-2026-10-20.md, "MVP 3"](../sources/johannes-intent-2026-10-20.md#mvp-3-reference-branches-and-the-full-app-same-day-verbatim)):
"MVP 3 means the Research space and soruce connections so it works all the way en to end".
His decisions: ["MVP 3 decisions Q-113 to Q-121"](../sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim),
["The ontology as the output"](../sources/johannes-intent-2026-10-20.md#the-ontology-as-the-output-and-daniels-stack-same-day-verbatim)
and ["The ontology base for the RG path"](../sources/johannes-intent-2026-10-20.md#the-ontology-base-for-the-rg-path-same-day-verbatim).
Build plan: [build-plan.md](build-plan.md). Trial evidence:
[researchspace-trial.md](../research/researchspace-trial.md). Proposed ADR for the source
lane: [ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md).

## In one paragraph

MVP 3 closes the loop on one real corpus, the Repertorium Germanicum (RG). Sources and
people's workspaces live on DMW's own Git host. A user's workspace is saved there, so a new
PC finds it after pairing. When a source moves, the workspaces that mount it update by
themselves (or on demand), and a reviewed Workflow proposes the new corpus version, with
every result on changed text flagged. Extraction produces instance data in full, against
Daniel Motz's ontology stack, with evidence per statement and stable IRIs. A release goes
to QLever, which ResearchSpace uses as its store, locally. A historian, signed in through
DMW, corrects something there. That correction is a step in a DMW Workflow: it is recorded
with the editor's DMW account, checked and reviewed like any other output, and the next
release carries it. Nothing in the server, connector or web app becomes specific to RG or
to ResearchSpace (FR-CORPUS-1).

## The round trip

```mermaid
flowchart LR
  UP[RG_data upstream] -->|S3-10 mirror or push| H[(DMW Git host<br/>source repository)]
  H -->|S3-11 sync| W[Workspaces on users' PCs]
  H -->|S3-1 ref moved| U[Workflow: Update the source]
  U --> C[Corpus change set<br/>S3-2 diff, S3-3 impact]
  C -->|curator merges| V[Corpus version n+1]
  ON[S3-12 ontology base<br/>FCO 0.7.0 + RGO 0.5.0] --> X
  V --> X[Workflow: extract instance data<br/>S3-4]
  X -->|accept| R[Dataset version k<br/>S3-5]
  R -->|export| Q[(QLever)]
  Q --> RS[ResearchSpace, local<br/>S3-6, S3-13]
  RS -->|edit by a DMW account<br/>S3-8| P[Workflow step: correction<br/>S3-7, S3-14]
  P -->|checks, curator review| R2[Dataset version k+1]
  R2 -->|export| Q
```

## What changed since round 1

| Round 1 assumed | Johannes decided | Effect on the plan |
|---|---|---|
| A person pulls a clone; the server only checks the remote's head (Q-114 (b)) | No manual pulling; DMW hosts its own Git; workspaces in DMW's cloud; source control is a swappable component | New milestones M3-10 (Git host and port) and M3-11 (hosted workspaces); M3-1 rebuilt on them; ADR-0022 |
| Instance data if chosen (Q-113) | Instance data in full; QLever now, NRESE later | M3-4 is in scope; it needs the ontology base first (M3-12) |
| RG on the old core `core2duo` | The RG path builds on Daniel's branch `rgo-0.5.0-rg-vi-02029` (`d084bada`), pinned by commit | New prerequisite milestone M3-12 |
| Shape A: a store diff becomes a proposed revision (Q-116) | Provenance is not optional; ResearchSpace integrates like every other tool, as part of a Workflow | M3-7 becomes "ResearchSpace as a DMW process"; the capture pattern waits for R5 |
| An account link (Q-117 (b)) | ResearchSpace users sign in through DMW | M3-8 becomes sign-in through DMW; the mechanism waits for R4 |
| Store chosen after the trial (Q-120) | QLever as ResearchSpace's store | M3-6 on QLever with the token fix; new M3-13 for search |
| Model statements listed only (Q-121) | Every change, data or model, enters through DMW's processes and checks | New M3-14: model edits go to modelling mode |

## The lanes: what exists, what is new

### S · Sources and workspaces (S3-10, S3-11, S3-1, S3-2, S3-3)

**Exists.** Every project's content and every corpus is a bare Git repository on the
server, written through pygit2 behind the `VersionStore` port
([content.md D-1](../components/content.md#d-1--one-bare-repository-per-collection),
[ADR-0003](../adr/0003-built-in-versioning-and-collaboration.md)). Collections have records
in `content_collections`. Commit authors are user IDs, so a mirror holds no personal data.
The connector has named local workspaces (`[workspaces.<name>] path = …`) that permission
profiles open to agents and tools; the server knows them by name and access level only
([connector.md CN-3](../components/connector.md#cn-3--local-configuration)). Tools run on the host's connector
([ADR-0015](../adr/0015-tools-run-on-the-hosts-connector.md)); a `workspace_file` input is
copied and hashed. Tools that read a corpus get frozen source scopes streamed from the
server into a content-addressed PC cache (engine lane, in progress,
[processes.md As built](../components/processes.md)). The RG converter `tools/rg` records
the RG_data `source_commit` it read. Corpus change sets merge only onto the version they
were planned on; M3-2's segment diff is being built
([content.md As built M3-2](../components/content.md#as-built-segment-changes-and-bounded-review-m3-2-2026-10-20)).
FR-VERSION-8 asks for repositories locally and on the server, mirrored to an external host,
with pushes returning as proposals. Q-5 (deployment) is open.

**Not there.** DMW serves no repository over the network. Nothing in DMW knows an upstream
source, a user's workspace on the server, or that a source moved.

**What "your workspace in DMW's cloud" means** (proposed in ADR-0022; tools still run on the
user's PC):

| | On DMW's server (the cloud) | On the user's PC |
|---|---|---|
| Sources | A source repository per upstream (RG_data), kept current by a pull mirror or by pushes to DMW (Q-122) | A read-only checkout per mounted source, at the commit the workspace pins |
| The user's own work | A workspace repository per user and project (Q-123): notes, drafts, files agents write | A working copy the connector autosaves: a commit and push after each turn that wrote to it, and on a timer |
| What a workspace mounts | The workspace record: sources and their update policy (`automatic` by default, or `on_demand`) | The connector's `[workspaces]` entries, created from that record |
| Reviewed work | Project content and corpora, as today | Nothing new |
| Caches and derived data | Manifests only (ADR-0018) | Indexes, tool environments, source-input cache, as today; never synced |
| Keys | Never | As today (ADR-0010) |

- **A new PC.** The user pairs the connector (ADR-0009). The guided connector setup lists the
  user's hosted workspaces; the connector clones each, checks out its sources at their
  pinned commits, and writes the `[workspaces]` entries. Losing a PC loses only caches and
  unsaved edits since the last autosave.
- **A source update reaching a PC.** The source repository's `main` moves (a mirror fetch or
  a push). The host emits `ref_updated`. The server tells every online connector that
  mounts that source, over the existing WebSocket (ADR-0011; the server still never calls a
  PC). With `automatic`, the connector fetches from DMW's host and moves the checkout,
  between turns only, and reports the new commit. With `on_demand`, the app shows "update
  available". An offline connector catches up when it reconnects. No PC contacts GitHub.
- **A source update reaching the corpus.** Separately, a corpus *connected* to that source
  (S3-1) starts the library Workflow "Update the source" on the same event (automatic by
  default, or on demand). The converter reads the source as a `CollectionVersionRef`
  (`<source>@<commit>`) that the server recorded, so provenance names old and new commits as
  facts DMW holds, not as text a tool wrote. A curator still merges (FR-VERSION-3).
- **The ownership boundary** of source control (ADR-0022): module B owns every repository
  and is the only writer of refs, behind two ports: `VersionStore` (as built) and a new
  `RepositoryHost` (serve fetch and push, mirrors, ref events). Module A answers who may
  read or push. Module C reacts to ref events by starting Workflows. The connector reaches
  repositories only through its own `WorkspaceSync` port. A replacement built on NRESE
  implements those ports and keeps every recorded `VersionRef` resolvable to the same bytes.

### X · Ontology base, extraction and release (S3-12, S3-4, S3-5)

<a id="3--extraction-and-release"></a>

**Exists.** The RG project builds on Daniel Motz's FCO 0.7.0, FCX 0.1.4 and RGO 0.5.0 at
`d084bada`, unchanged. The older core `hisqu.de/ontology/0.1.0` (`core2duo` at `d9cb1be`),
its shapes and the campaign's examples left `main` without a bridge on 2026-10-21
([phase 3](../demo/rg/ontology-move-phase-3.md)); the competency questions wait for
examples on the new base. The
extraction step produces Web Annotations (output kind `annotations`). Releases are immutable
dataset versions with byte-stable packages, exported by named graph to QLever and NRESE
(`a76640c9`, `e5f50823`). IRIs resolve at `/id`.

**New.**
- **S3-12, the ontology base, first.** The RG project moves to Daniel Motz's stack at branch
  `rgo-0.5.0-rg-vi-02029`, commit `d084bada` (FCO 0.7.0, FCX 0.1.4, RGO 0.5.0, extraction
  rule 1.4, worked regests), pinned by commit and repinned when Daniel tags
  ([roadmap row](../roadmap-inputs.md#7-knowledge-data-and-rdf)). It enters as a
  reviewed ontology change set, so the pin is an input of the plan, not a constant in code.
  Daniel's worked regests become reference examples pinned to that version.
- **S3-4, instance data in full** (Q-113): individuals and statements in the pinned
  ontology, each statement with its evidence span, using the evidence pattern the pinned
  ontology defines (FCO's factoid and source pattern, as mapped in S3-12), gated by shapes.
- **S3-5, releases a viewer can use:** model graphs (the ontology modules the extraction
  used) and source graphs (document and segment versions; text per Q-126); stable IRIs for
  the same extracted entity along a result's lineage (Q-118 (b)); no entity matching; an
  export guard that refuses to overwrite a target graph changed since the last receipt.

### R · ResearchSpace, local (S3-6, S3-13)

**Exists.** The trial: ResearchSpace v4.1.0 runs on QLever behind a 15 MiB token proxy,
about 1.3 GiB at 1 GB heaps; DMW's unchanged exporter pushes into QLever with its Bearer
token; ResearchSpace reads the union default graph, so no graph copy is needed; DMW's types
have no resource configurations or forms and no labels; keyword search and the Finder
return nothing on QLever (38 templates use Blazegraph's `bds:search`).

**New.** `compose.researchspace.yml` with ResearchSpace pinned by digest, QLever as its only
store, the token by proxy or upstream fix (Q-128), loopback only, outside `just check`.
Resource configurations, forms and labels for the types people edit (Q-129), generated from
the release's model graphs by a reviewed tool, never hand-written per class. Links from the
Data view to the entity page and back to `/id`. **S3-13:** search through QLever's text
search instead of `bds:search`.

### K · ResearchSpace as a DMW process (S3-7, S3-14, S3-8)

<a id="candidate-shapes"></a>
Round 1 compared two store-based shapes (A, the store as meeting point; B, change records).
Q-116's decision replaces both with the process below.

Johannes: ResearchSpace "needs to integrate the same way with the DMW as all other tools and
processes do … It shoudl go right into the workflow part and connect to user data where
provenence calls for responsibilities." So a correction is not a store diff that DMW
imports. It is the answer to a step.

```mermaid
sequenceDiagram
  participant H as Historian (DMW account)
  participant RS as ResearchSpace (local)
  participant DMW as DMW, Workflow Correct knowledge data
  participant Cur as Curator
  H->>RS: sign in through DMW (R4)
  H->>RS: edit a statement about a DMW-issued IRI
  RS-->>DMW: the edit, captured per R5's pattern
  DMW->>DMW: step 1, human review_output: answer = revised result,<br/>author = H's account, via = ResearchSpace
  DMW->>DMW: step 2, checks: shapes, competency questions
  DMW->>Cur: step 3, review: accept or reject
  Cur->>DMW: accept
  DMW->>DMW: revision recorded: wasRevisionOf, wasAttributedTo H,<br/>wasAssociatedWith ResearchSpace; next dataset version
```

- **The Workflow exists first inside DMW.** "Correct knowledge data" is a library Workflow:
  a human step whose response is `review_output` on an accepted result (W-11; the edited
  result is validated like an agent's submission), the checks, and a curator review. A
  historian can run it from the ABox view with no ResearchSpace at all. ResearchSpace then
  becomes one more surface that answers the same step. This is buildable now.
- **Revisions in module D** (buildable now): a result revision with `prov:wasRevisionOf`,
  the step's author as `prov:wasAttributedTo`, the surface as a software agent, the IRIs of
  what it revises (Q-118 (b)); a dataset version takes the latest accepted revision per
  lineage; earlier versions stay byte-identical.
- **Model edits (S3-14, Q-121).** Model graphs are read-only in ResearchSpace: no forms for
  DMW's terms. A captured statement about a model term (a class, property or label in the
  model graphs) is not applied as data; it starts modelling mode's "Propose the model
  change" with the statement as evidence and the editor as a participant, so term alignment
  (AL-1 to AL-5), shapes, competency questions and change-set review apply. A correction
  that finds no fitting term becomes a model gap (Q-112).
- **Pending R5** ([task](../research/tasks/2026-10-20-R5-provenance-first-write-back-from-editing-layers.md)):
  how an edit is captured (forms writing into a DMW-owned graph via `targetGraphIri`,
  change records, a patch posted to DMW, or editing only inside DMW), how its context is
  described, and the conflict rule. **Pending R4**
  ([task](../research/tasks/2026-10-20-R4-sso-for-a-self-hosted-research-platform.md)): how
  ResearchSpace users sign in through DMW (DMW as OIDC provider, a separate identity
  provider, or an authenticating proxy). What each option needs anyway, and so can be built
  now: a stable, non-personal subject per DMW user toward a connected app, and its link in
  module A.

## In scope

| ID | Item | Milestone |
|---|---|---|
| S3-10 | DMW's Git host behind the `RepositoryHost` port: authenticated fetch and push, ref events, a pull mirror of an external remote | M3-10 |
| S3-11 | Hosted workspaces: a workspace repository per user and project, mounted sources with an update policy; the connector's `WorkspaceSync` clones, autosaves and updates; a second PC finds the work | M3-11 |
| S3-1 | A corpus connected to a hosted source; "Update the source" starts on a ref event (automatic or on demand); the converter reads `<source>@<commit>`; provenance names both commits | M3-1 |
| S3-2 | Corpus change sets list changed segments with a text diff | M3-2 |
| S3-3 | The impact report and Q-115 (b): unchanged and moved anchors carried forward by one bulk curator decision; changed and removed ones flagged for re-review, re-run or withdrawal | M3-3 |
| S3-12 | The RG project on FCO 0.7.0 and RGO 0.5.0 at `d084bada`, as a reviewed change set; Daniel's worked regests as reference examples | M3-12 |
| S3-4 | Instance-data extraction with evidence per statement, checked by shapes | M3-4 |
| S3-5 | Releases with model and source graphs; stable IRIs along a lineage; the export guard | M3-5 |
| S3-6 | A local ResearchSpace on QLever; token; resource configurations, forms and labels generated from the model; links both ways | M3-6 |
| S3-13 | ResearchSpace search through QLever's text search | M3-13 |
| S3-7 | "Correct knowledge data" as a library Workflow; ResearchSpace edits answer its step with provenance; revisions and the next release | M3-7 |
| S3-14 | Model statements from ResearchSpace start modelling mode's change Workflow | M3-14 |
| S3-8 | ResearchSpace users signed in through DMW; every edit names a DMW account | M3-8 |
| S3-9 | An opt-in round-trip acceptance test on fictional data; a click path on a local RG sample | M3-9 |

## Out of scope

- Entity matching and unifying people across entries (Q-118): a later layer of rules,
  axioms and reasoning, built as Workflows in DMW.
- NRESE as source control or as ResearchSpace's store; the ports leave room for both.
- ResearchSpace or RG text anywhere but the local PC (Q-119); FactGrid (FR-DATA-6).
- Push mirrors of project content to GitHub (FR-VERSION-8's outward half): the port defines
  the operation, MVP 3 builds only the inward pull mirror for sources.
- Better workflows for frequent source changes (NRESE baselines), per Q-115.
- The orchestrated corpus-wide extraction (FR-DATA-2): MVP 3 extracts a handful of entries.
- Migrating v1 data (Q-10: fresh start).

## Acceptance

MVP 3 is accepted when, on a local stack:

| ID | Criterion |
|---|---|
| A3-1 | A source repository lives on DMW's Git host. A connector fetches it with its device token and no GitHub access. A refused token gets no data. |
| A3-2 | A user's workspace, written on connector data folder 1 (the first "PC"), appears complete on connector data folder 2 after pairing, with its sources at their pinned commits. |
| A3-3 | After an upstream commit, an `automatic` workspace's checkout moves to it between turns, and an `on_demand` one shows "update available". "Update the source" starts and proposes a corpus change set whose provenance names the old and new commit as facts the server recorded. |
| A3-4 | The change set lists documents and segments with a text diff; unchanged documents keep their `ID @ version`. For each changed document the impact report lists all its results, those anchored to unchanged segments too, so the bulk decision can carry them forward; a document the change leaves untouched lists none. Each changed or removed one ends in a recorded decision. (Amended 29 Oct, [his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`.) |
| A3-5 | The RG project's ontology is FCO 0.7.0 and RGO 0.5.0 at `d084bada`, merged through review; the competency questions and shapes run against Daniel's worked regests. |
| A3-6 | An extraction on the new corpus version yields individuals with evidence per statement; a statement without evidence is refused; shapes violations show before acceptance; the release loads into QLever with model and source graphs. |
| A3-7 | ResearchSpace shows the entity page of an RG class and an extracted individual with a readable label, a link to its DMW IRI, and its provenance; a keyword search finds it. |
| A3-8 | A historian signed in through DMW corrects a statement in ResearchSpace. DMW records it as the answer to a step of "Correct knowledge data", authored by that DMW account, checked, and accepted by a curator. The next dataset version holds the revision with stable IRIs; after export ResearchSpace shows the corrected value; earlier versions are byte-identical. A push that would overwrite an uncaptured edit is refused. |
| A3-9 | A statement about a model term edited in ResearchSpace is not applied as data; it opens a "Propose the model change" Thread whose change set runs the alignment checks. |
| A3-10 | Nothing in the server, connector or web app names RG; it lives in seeds and configuration. ResearchSpace is an optional integration behind module D's one adapter, switched on per project in its settings (F5). (Amended 29 Oct, [his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`.) |

## Risks

| Risk | Mitigation |
|---|---|
| DMW becomes a Git host: authentication, large pushes, repacking and backups are now DMW's job | ADR-0022: Git's own `git http-backend` for the protocol, DMW for authorization; size limits per repository kind; repack and backup as scheduled jobs |
| Workspaces hold personal notes on the server | Owner-only by default (Q-123); deleted with the account; inventories show counts, never content |
| Two PCs edit one workspace offline | Autosave pushes fast-forward only; a diverged PC saves to a device branch and the app asks |
| Git object IDs are inside DMW's references, which makes a source-control swap harder | ADR-0022: a replacement keeps every recorded reference resolvable, by import or by keeping the Git archive readable |
| The ontology move renames namespaces (`rg:` to `fco:`, `rgo:`) under existing seeds and the three `dmw-provenance@1` terms | M3-12 runs as reviewed change sets with the conflict check, without a bridge ([phase 3](../demo/rg/ontology-move-phase-3.md)); old versions stay as they were, in the history |
| QLever's text index may not cover triples added by SPARQL Update | A spike opens M3-13; if not covered, DMW's export triggers an index rebuild for the local stack |
| On QLever a ResearchSpace delete without `GRAPH` leaves the old value beside the new one (RS-4) | Model and data graphs stay DMW's; the capture pattern from R5 decides where edits go; the export guard stops overwrites |
| R4 or R5 come back late | Everything DMW-side is built first (see the build plan); the ResearchSpace adapters come last |
| RG text in a store or screenshot outside the PC | Local stack only; fictional data in the automated test; sanitized screenshots |

## Decisions for Johannes

- **Accept, amend or reject [ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md)**
  (DMW's own Git host on its pygit2 repositories, Forgejo as an optional mirror only).
- [Q-122](../open-questions.md#q-122--where-a-sources-primary-copy-lives): where a source's
  primary copy lives (pull mirror of GitHub, or DMW primary).
- [Q-123](../open-questions.md#q-123--what-a-hosted-workspace-is-and-who-sees-it): what a
  hosted workspace is, and who sees it.
- [Q-124](../open-questions.md#q-124--whose-connector-runs-an-automatic-source-update): whose
  connector runs an automatic source update.
- [Q-125](../open-questions.md#q-125--where-dmws-git-host-runs-for-mvp-3): where DMW's Git host
  runs for MVP 3.
- [Q-126](../open-questions.md#q-126--segment-text-in-exported-source-graphs): segment text in
  exported source graphs.
- [Q-127](../open-questions.md#q-127--building-the-researchspace-side-before-r4-and-r5-return):
  building before R4 and R5 return.
- [Q-128](../open-questions.md#q-128--the-researchspace-write-token-proxy-or-upstream-fix):
  the write token, proxy or upstream fix.
- [Q-129](../open-questions.md#q-129--which-types-people-edit-in-researchspace-in-mvp-3):
  which types people edit in ResearchSpace.
