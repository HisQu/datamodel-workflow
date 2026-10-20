# MVP 3 · Build plan and acceptance scenario

Status: proposed, 2026-10-20, for Johannes's sign-off · Part of [MVP 3](scope.md) · About
16 person-days, six to seven working days with four lanes · Nothing is built before the
decisions in [scope.md](scope.md#decisions-for-johannes) and the trial's open sections.

Spec changes below are **proposed**. Each milestone applies its own once Johannes agrees,
and records departures as "As built" in the spec it names.

## Order and lanes

```mermaid
flowchart LR
  T[Trial RS-2 to RS-7<br/>other helper] -.-> M36 & M37 & M38
  subgraph S[Lane S · sources]
    M31[M3-1 source connection<br/>and Update Workflow] --> M32[M3-2 segment changes<br/>and text diff]
    M32 --> M33[M3-3 impact report<br/>and decisions]
  end
  subgraph X[Lane X · extraction and release]
    M34[M3-4 instance-data<br/>extraction] --> M35[M3-5 model and source<br/>graphs, IRIs, guard]
  end
  subgraph R[Lane R · ResearchSpace]
    M36[M3-6 stack, target,<br/>entity pages, links]
    M38[M3-8 editor identity]
  end
  subgraph K[Lane K · backward]
    M37[M3-7 importer, reconcile,<br/>imported revisions]
  end
  M35 --> M37
  M36 --> M37
  M38 --> M37
  M33 & M37 --> M39[M3-9 round-trip test,<br/>click path, rehearsal]
```

M3-7 starts on annotation graphs and fictional fixtures before M3-4 lands; the reconcile is
generic over named graphs. Under Q-113 (a), M3-4 drops and M3-5 shrinks.

## Milestones

| ID | What | Acceptance check | Effort | Spec it changes (proposed) | Folders (lane) | Needs |
|---|---|---|---|---|---|---|
| **M3-1** | Source connection: an artifact `dmw-source-connection/1` (remote, branch, converter tool, segmentation, bound corpus) in the project; the connector reports a workspace folder's Git facts (commit, branch, clean or dirty, remote URL without credentials) as a value kind, building on Q-97's `workspace_folder`; the last merged import's commit read from `corpus_import` provenance; upstream movement shown on the Sources page per Q-114; RG converter as a reviewed Python tool; the library Workflow "Update the source" (choose or pull the checkout, convert, check findings, propose) | A fictional two-commit Git fixture: the page says "upstream at B, imported A"; the Workflow proposes a change set whose provenance names A and B from the connector's facts; a dirty checkout is refused | 1.5 d | [processes.md](../components/processes.md) P-6 (value kind), [connector.md](../components/connector.md) (Git facts), [content.md](../components/content.md) (artifact schema, provenance fields) | `connector/src/tools/`, `server/src/dmw/content/corpus/`, `tools/rg/`, `server/seed/library/` (S) | Q-114, Q-97 |
| **M3-2** | Segment-level changes in corpus change sets: per changed document, segments added, removed, changed (by path and text digest), and a text diff per changed segment; paginated, bounded, counts complete | The fixture's changed regest shows one changed segment with its diff, the unchanged one as unchanged; the full RG update lists within the existing limits | 1 d | content.md, As built: corpus change sets | `server/src/dmw/content/services/`, `frontend/src/features/importProposals/` (S) | — |
| **M3-3** | Impact report on corpus change sets. Each module answers "what of mine is anchored to these document versions": B (annotation sets, few-shot examples' `source`), C (Thread subjects), D (extraction results). A pure kernel function classifies each anchor against the new segment: text unchanged, moved (quote found once), changed, removed. Findings join the review like conflict findings; the merge needs an acknowledgement (R-3). After merge, decisions per Q-115: carry forward as a proposed revision, re-run, keep as historical, or withdraw (Q-78) | Fixture: a result on the changed segment is listed as `changed`; one on the unchanged segment of the same document as `unchanged`; one on an untouched document is absent; every listed item ends with a recorded decision; old dataset versions keep their digests | 2 d | [reviews.md](../components/reviews.md) R-5 (a source-text input beside term changes), [knowledge-data.md](../components/knowledge-data.md) K-1 (generation `carried_forward`), [threads.md](../components/threads.md) (subject read) | `server/src/dmw/kernel/` (pure), `content/services/`, `data/knowledge/services/`, `frontend/src/features/reviews/` (S) | Q-115, Q-78 |
| **M3-4** | Instance-data extraction: output kind `instance_data` in a step's output contract (workflows W-6); MCP `submit_instance_data` takes Turtle plus one evidence span (`SegmentRef`, quote) per statement, refuses a quote it cannot find; checked against shapes before recording; K-3 builds an instance graph in which each statement is an `rg:Assertion` with `rg:hasSource` to its fragment, and its provenance graph; the ABox view (abox-view.md) reviews it; library step and Workflow "Extract instance data from the entry" | A fictional entry yields a result with individuals, every statement traced to a span; a statement without evidence is refused; shapes violations show before acceptance; the package is byte-stable | 3 d | knowledge-data.md K-1, K-3; [workflows.md](../components/workflows.md) W-6; [mcp-endpoint.md](../components/mcp-endpoint.md); [abox-view.md](../components/abox-view.md) | `server/src/dmw/data/knowledge/graphs/`, `api/mcp/tools/`, `server/seed/library/` (X) | Q-113, Q-118 |
| **M3-5** | Releases for a viewer: a dataset version's package adds the model graphs it was extracted with (ID-3's fixed name) and source graphs (document and segment versions: key, path, version; text per Q-119); individuals' IRIs per Q-118; a graph policy per target (named graphs, or a configured copy into a union graph, per RS-3); the export guard: before a `PUT`, `GET` the graph and compare with the last receipt's digest, refusing `export_target_changed` until a read-back covers it | The release loads into QLever and NRESE as before (exchange test extended); a changed target graph blocks the push with the new error; an unchanged one pushes | 1.5 d | knowledge-data.md K-5, K-7; [identifiers.md](../components/identifiers.md) ID-3 | `server/src/dmw/data/knowledge/` (X) | Q-118, Q-119, RS-3 |
| **M3-6** | ResearchSpace: `compose.researchspace.yml` with the release build pinned by digest, the store per Q-120, `just rs-up` / `rs-down`, outside `just check`; the store as an export target in configuration; entity page templates generated from the release's model graphs by a reviewed tool (output: files for ResearchSpace's app folder), so no class is hand-written; a "Open in ResearchSpace" link in the Data view built from a configured URL pattern (v1's `entity-link`); pages link back to `/id` | An opt-in test pushes a release, then `GET`s the entity page of one class and one individual and finds its label and the DMW IRI; the stack stops and its volumes are removed | 2 d | knowledge-data.md K-7 (target kind stays `graph_store`), [identifiers.md](../components/identifiers.md) (link back) | `compose.researchspace.yml`, `justfile`, `tools/researchspace-templates/`, `frontend/src/features/data/` (R) | RS-2, RS-3, RS-7, Q-120 |
| **M3-7** | Backward direction: `DatasetImporter` port with the Graph Store adapter (`GET ?graph=` for each graph a receipt names) and a bounded SELECT over the target's configured `edit_graphs` for statements whose subject a release issued; a pure reconcile (exported quads, read quads, edit-graph quads → per result: removed, added, unchanged; foreign statements listed); each affected result gets one revision, `generation: imported` (target, export record, interval, importing user, editor per M3-8), state `proposed`, `prov:wasRevisionOf`; the Data view shows the diff; curators accept or reject; `datasets.create_version` offers the latest accepted revision per lineage and refuses a version that holds a result and its revision | The fixture edit (one deleted triple in a DMW graph, one inserted in `g/data`) gives one proposal with both sides; a second read-back of the same state is a no-op; a foreign statement is listed only; after acceptance, version k+1 holds the revision and version k's digest is unchanged | 2.5 d | knowledge-data.md K-8 (rewritten), K-1 (generation), K-5 (lineage), ADR-0014 consequence note (fact) | `server/src/dmw/data/knowledge/importers/` (new), `services/`, `frontend/src/features/data/` (K) | Q-116, Q-121, RS-4 |
| **M3-8** | Editor identity per Q-117: (b) an account link, a curator links a ResearchSpace user IRI to a DMW user ID; unlinked editors become an opaque `prov:Agent` keyed by a digest of the IRI; or (c) OIDC through the `IdentityProvider` port | An edit by a linked fictional historian names the DMW user ID; an unlinked one names the opaque agent; no name or e-mail in any graph | 0.5 d (b) · 3 d (c) | [accounts.md](../components/accounts.md) | `server/src/dmw/accounts/`, `frontend/src/features/profile/` (R) | Q-117, RS-5 |
| **M3-9** | Acceptance: the opt-in round-trip test below; the click path on a local RG sample; a rehearsal; sanitized screenshots; `docs/demo/mvp3/` walkthrough | The test passes twice from a fresh stack; the click path runs without a fallback | 1.5 d | — (records facts in the specs' As built) | `server/tests/mvp3/`, `docs/demo/mvp3/` (all) | everything |

**Total:** about 16 person-days with (b) in M3-8; 13 under Q-113 (a); 18.5 with OIDC.

**Critical path:** M3-4 → M3-5 → M3-7's last step → M3-9, about 6.5 working days, if the trial
settles RS-2 to RS-4 by the time M3-6 starts.

**Parallel lanes, separate folders:**

| Lane | Milestones | Owns | Coordination |
|---|---|---|---|
| S · sources | M3-1, M3-2, M3-3 | `server/src/dmw/content/`, `connector/src/tools/`, `tools/rg/`, `frontend/src/features/importProposals/` and `reviews/` | M3-3's D side is a public read in `data/knowledge/services/`; lane X owns that file, lane S proposes the function |
| X · extraction and release | M3-4, M3-5 | `server/src/dmw/data/knowledge/graphs/`, `services/`, `api/mcp/tools/`, `server/seed/library/` | the library seed is shared with M3-1's Workflow: lane X owns `server/seed/library/`, lane S hands its Workflow over |
| R · ResearchSpace | M3-6, M3-8 | `compose.researchspace.yml`, `tools/researchspace-templates/`, `server/src/dmw/accounts/` | `justfile` recipes proposed to whoever owns it at the time |
| K · backward | M3-7 | `server/src/dmw/data/knowledge/importers/`, `frontend/src/features/data/` | starts on annotation graphs; rebases onto M3-5's graphs |

## Acceptance scenario

### The round-trip test (opt-in, fictional data)

`server/tests/mvp3/test_round_trip.py`, run like the exchange test
([exchange.md](../demo/2026-10-21/exchange.md)): environment flags for MongoDB, the store and
ResearchSpace; skipped with a message without them; Docker started by `just rs-up`, never by
the test. Fixture: a local Git repository built by the test with three fictional register
entries (`Fabelbach`, invented names), commit A, and commit B that changes one regest of
entry 1, adds entry 3 and leaves entry 2 alone. A fake connector runs the Workflows, as the
M6 end-to-end run did.

| # | Step | Checks |
|---|---|---|
| 1 | Connect the fixture at A; first import (direct, empty corpus) | corpus version c1; provenance names commit A from the connector's facts |
| 2 | Extract entries 1 and 2; accept; dataset version 1; export | three named graph kinds in the store (release, model, source); version 1's digest recorded |
| 3 | Commit B upstream | Sources shows "upstream at B, imported A" |
| 4 | Run "Update the source" | one corpus change set: entry 3 added, entry 1 changed (one segment, with diff), entry 2 unchanged with the same `ID @ version` |
| 5 | Read the impact report | entry 1's result on the changed segment is `changed`; its other statements `unchanged`; entry 2's result absent; merge refused without acknowledgement |
| 6 | Acknowledge, merge, decide: re-run entry 1, carry forward the rest | each decision recorded; the new result accepted; dataset version 2 exported; version 1's digest unchanged |
| 7 | ResearchSpace | the entity pages of one class and one individual answer with their label and DMW IRI |
| 8 | Edit in ResearchSpace (a form submission through its HTTP API as a linked fictional historian, *pending RS-4 runtime*; a SPARQL Update reproducing the form's two statements as fallback) | one triple gone from a DMW graph, one added in `g/data` |
| 9 | Push version 2 again | refused: `export_target_changed` |
| 10 | Read back | one proposed revision with both sides, the editor's DMW user ID, the interval, the export record; a foreign statement listed, not merged; a second read-back adds nothing |
| 11 | Accept; dataset version 3; export | version 3 holds the revision, not the original; the store and the page show the corrected value; read-back finds no change; versions 1 and 2 byte-identical |
| 12 | Clean up | the test's graphs removed; containers stopped by `just rs-down` |

### The click path (local RG sample)

A fresh local stack, `just seed-rg` on the RG_data clone at an older commit, the RG sample,
two browser profiles (author and curator), a paired connector, `just rs-up`. RG text stays on
the PC (Q-119); screenshots are sanitized or fictional.

1. Sources: "Repertorium Germanicum, connected to HisQu/RG_data `main`, upstream ahead".
2. Run "Update the source": pull to the newer commit, convert, read the findings, propose.
3. Reviews: the corpus change set, segments changed per entry, the diff of one regest; the
   impact report lists the saved modelling run on RG 6 `10600302` (its text changed,
   [rg-source-update.md](../research/rg-source-update.md#saved-runs)), its few-shot example
   and its annotation set. Decide; merge.
4. Run extraction on two entries; review in the ABox view; accept; release; export.
5. Open in ResearchSpace: the class page, the individual's page, the link back to DMW.
6. As the historian in ResearchSpace: correct a date.
7. Data: "Read back from the store": the proposal with the old and new value, who and when;
   accept as curator; release; export; ResearchSpace shows the corrected date.

## ADRs to propose

Written after sign-off, as *Proposed*, for Johannes to accept:

- **Source connections** (Q-114): where a corpus's upstream is recorded and who fetches it.
- **Instance data as knowledge data** (Q-113, Q-118): a second output kind in module D and
  how its individuals are named; it amends the Q-43 decision's second kind of annotation.
- **The backward reconcile** (Q-116): an amendment to ADR-0014 if Shape A (edit graphs are
  read, not only DMW's graphs), a new ADR if Shape B.

## Risks to the plan

| Risk | Effect | Fallback |
|---|---|---|
| The trial finds QLever unusable as ResearchSpace's store | M3-6 uses Blazegraph or NRESE per Q-120; DMW still exports to QLever and NRESE | the store choice is configuration |
| ResearchSpace cannot render DMW's named graphs without a union graph (RS-3) | M3-5's graph policy copies into one configured graph per release | the policy is per target |
| Form edits behave unlike the source reading (RS-4) | M3-7 changes its reconcile rule | Shape B |
| Generated templates do not cover RG's patterns | entity pages show a generic property list | hand-tuned templates as reviewed tool output, never in code |
| M3-4 runs long | M3-5 to M3-7 proceed on annotation graphs; A3-5 accepts an annotated segment page | Q-113 (a) |
