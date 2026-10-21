# RG ontology move, phase 2: what was built (2026-10-20/21)

Phase 2 carried out [the plan](ontology-move.md) on the orchestrator's provisional answers
(section 5 there: decided provisionally 2026-10-20, awaiting Johannes). Everything ran on a
disposable stack (MongoDB `dmw-fco-mongo`, server from a snapshot of `HEAD`, the fictional
curator `curator@example.org`) and reached the seeds only through `dmw-seed-export` and
`dmw-saved-run-export`. Daniel's repository was read only; nothing went upstream (OMQ-12).

**Superseded in part (2026-10-21).** Johannes replaced the provisional OMQ-2, OMQ-3 and
OMQ-11 answers: no bridge, no carry-over of the campaign classes, and the RG model built
strictly on Daniel's FCO 0.7.0 and RGO 0.5.0. [Phase 3](ontology-move-phase-3.md) removes
the bridge and the old core through DMW's own change sets. This file records what phase 2
built; its rows below say where phase 3 changes them.

## 1. Status

| Part | State | Where |
|---|---|---|
| Seed check (4.4) | **Not a bug.** The loader finds run 01's change set by its replay title; a fresh `just seed-rg` replays 0 change sets for it and keeps the rebuilt guideline (29,420 bytes) | `tests/seed/test_rg_seed.py` guards it |
| OM-P-1 `dmw-provenance@2` | built provisionally (OMQ-2 (b)); since 2026-10-21 the mapping becomes RG project data (OMQ-2 revised), moved by another lane | `provenance-mapping.toml`; [K-3](../../components/knowledge-data.md#k-3--graphs-web-annotation-the-core-ontology-and-prov-o) |
| OM-P-2 pinned modules | built provisionally (OMQ-8 (a)): artifact `dmw-upstream-modules/1`, role `upstream_modules` | `content/term_alignment/upstream_modules.py`; [checks.md TA-2](../../components/checks.md#ta-2--context-graphs-in-the-check-contract) |
| OM-P-3 import Workflow | merged in the library; **not yet run live** (section 3) | `seed/library/items/workflows/import-pinned-ontology-modules.json` |
| OM-CS-1 import | merged: 6 modules, triples equal Daniel's files (1,908), pins bound; every check passes, no AL finding | RG history `4ffb9bc2ed8a.json` |
| OM-CS-2 bridge | merged in phase 2 (59 old terms deprecated and mapped); **dropped 2026-10-21** (OMQ-11 revised), removed by P3-CS-1 | RG history `4ffb9bc2ed8a.json` |
| OM-CS-3 RG extension | **open proposal** by Codex (`gpt-6.1-sol`) through the connector: 11 classes in "RG extension: graces, impediments and register acts", `rgx:`, each aligned. Since 2026-10-21 (OMQ-3 revised) it is input for the build-out runs' review (P3-CS-5), not their result | saved run 09 |
| OM-CS-4 labels, triggers, conventions | merged, except the guideline rebuild (section 3) | term properties, label list, conventions |
| OM-CS-5 to OM-CS-7 | not started; replaced by phase 3 (P3-CS-3 to P3-CS-5) | [phase 3](ontology-move-phase-3.md) |

**Seed acceptance (2026-10-21).** `just seed-rg`'s two steps, from a snapshot of `HEAD` with
these seeds, on an empty MongoDB: 551 s, exit 0. The library loaded with its history (9 + 1
change sets), RG with its history (28 + 4), the library pin, and all eight saved runs; run 09
replayed its open change set, the scrapped proposals of runs 04 to 06 were scrapped again,
and no other saved run merged anything. Exported again from that server, every item at
`main` equals the seed byte for byte, except six whose seed file is a commented form of the
same triples (the process shapes, four old-core modules, RG 1 377), as before the move, and
no change set was missing from the histories. The open proposal gives the same checks there.

The OM-CS-3 Thread is `01a15b78…` (saved run 09); its change set `01a15b79…`. A first run
(`01a15b5a…`, change set `01a15b5f…`, scrapped) read the bindings and could not be saved
portably (section 5).

## 2. Decisions taken on the way (provisional, for Johannes)

- **The pin marker is a project artifact, not a field of the module item.** A module item
  stays Daniel's triples; the artifact "Upstream ontology modules" lists each module's
  repository, commit, path, SHA-256 (UTF-8, LF-normalised) and licence. No API change. The
  terms a pinned module declares are not `dmwt:NewTerm` only in the change set that adds or
  moves that module's pin; a local edit to a pinned module gets every AL rule.
- **The import Workflow ends in an agent step.** A tool step proposes one item at most, so
  the tool checks the clone's commit and computes the pins, and an agent proposes the files
  unchanged, the pins and the role binding as one change set. The curator's review is the
  triple diff. A multi-item tool proposal (the `threads` owner's code) would remove the
  agent's copy; proposed in section 5.
- **PS-13** (an ontology proposal takes term candidates) fires on the import Workflow, which
  aligns nothing by design. Acknowledged at merge with that reason; an exception for imports
  in PS-13 is for Johannes.
- **Labels: 15 of 30 repointed** onto FCO and RGO, keys kept. The 15 others keep their old
  term until the extension merges (9 + `BullReading`/`GraceExtension` have no label yet) or
  OMQ-7 is decided (`vacancy`, `prospective_vacancy`, `provision_mandate`, `petition`,
  `death`, `resignation`).
- **Triggers:** `skos:altLabel`, with `rg:stringInRG` and `rg:stringInRGX` kept until the old
  core left (P3-CS-3), because the old campaign terms still carried them. Examples and notes add RGO's
  `obo:IAO_0000112` and `skos:scopeNote`.
- **Conventions rewritten** for FCO, FCX and RGO and Daniel's extraction guide (rules
  1.1 to 4.4); a follow-up names the `dmwt:` namespace, which Codex had to ask for.
- **OM-CS-3 ran in a free Thread, not the modelling Workflow,** with the modelling step's
  DMW tools and `propose_change_set` limited to ontology modules. The Workflow's tool steps
  cannot run on this PC tonight (section 3). The taxonomy candidates came from a lexical
  shortlist the curator ran (four per class; definitions decided), in place of
  `match_term_candidates`. The first run read the bindings artifact and so could not be
  saved portably (section 5); it was scrapped and rerun with the conventions in the brief.

## 3. What waits for Johannes at the PC

The connector approves a tool version before its first run on a PC only at a terminal, by
design ("Approving a tool needs a terminal"). So on this stack no tool step ran: not
"Build the annotation guideline" (OM-CS-4's rebuild; Thread started, step refused), not
"Find term candidates", not the import Workflow's `read_pinned_ontology_files`. With
`dmw-connector tools approve`, these run as planned: the guideline rebuild becomes saved
run 10, and a live run of the import Workflow against the same pin should propose nothing
new (the six modules are unchanged).

## 4. What was left (2026-10-21 morning)

Phase 3 replaces this list; see [its plan](ontology-move-phase-3.md#3-the-change-sets-in-order).

- OM-CS-3 review and merge (curators, Johannes and Daniel); then the 11 extension labels.
- OM-CS-5: shapes on FCO and RGO and Daniel's two real regests as `reference` examples,
  re-anchored onto DMW's documents (OMQ-9 (a)); RG III 01482 (`10301482`) and RG VI 02029
  (`10602029`) must join the seeded sample.
- OM-CS-6: the four starter examples, RG 1 377 and the six questions realigned.
- OM-CS-7: retire the old core (after OM-CS-3 and OMQ-7). Replaced by P3-CS-3, without a bridge.
- OMQ-10: completing RG VI 02029 as a full vita, a content task for a Workflow run.
- The reruns of 4.4, and the guideline rebuild above.

## 5. Findings

- **Saved runs that read the bindings do not import elsewhere.** The bindings version holds
  a per-server library pin, so a Thread that reads it (here `read_process_item`) names a
  version no fresh server has. For the `threads` owner: map the recorded bindings version
  to the importing project's, as documents are mapped.
- **The taxonomy is out of an agent's reach outside the Workflow.** `search_ontology_terms`
  covers the model only, and `read_process_item` refuses the 624 KB taxonomy artifact (413).
  Only the term matcher's tool step reads it.
- **A tool step proposes one item.** Multi-item tool proposals would let the import Workflow
  run without an agent.
- **OM-CS-2's acknowledgement note misnames two findings.** It says the two
  `unused_term_changed` findings are `rg:hasVitaPart` and `rg:stringInRGX`; they are
  `dcterms:isReplacedBy` and the bridge's ontology IRI. Merged notes are immutable; recorded
  here.
- **Export fixes** (commit `49b16d63`): replays and the loader's own change sets are no
  longer re-exported into a history, a project seed's bindings lose the server's library
  pin, and a reply turn's proposal is part of its saved run.

## 6. Flags for Johannes and Daniel

- OMQ-7 cases held: `rg:Vacancy` (State against RGO's Event) and `rg:ProspectiveVacancy`,
  both needed by the question "Can a regest distinguish an existing vacancy from a
  prospect?"; `rg:ProvisionMandate` (is `m. prov.` a provision?); `rg:Petition` (role or
  event); `rg:Death`, `rg:Resignation` (vacancy reasons only).
- For Daniel: whether `rgx:UnlawfulBeneficeHolding` fits under any RGO class (RGO's holding
  is ius in re); whether the extension's states (`AcademicQualification`, `NobleOrigin`,
  `DeceasedStatus`) follow RGO's pattern; the RG VI 02029 head question (OMF-8); `rgo:statusHolder`
  (OMF-7); OMF-1 to OMF-10 of the plan.
- In OM-CS-3: `lic.` is a homonym (licentiate, not `Erlaubnis_licentia`), an AL-3 violation
  the merging curator acknowledges; register forms without an occurrence in the sample stay
  AL-5 warnings; `noReferenceMatch` reasons judge only the shortlist's four candidates.
