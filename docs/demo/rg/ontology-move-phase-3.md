# RG ontology move, phase 3: the old core and the bridge leave through DMW (2026-10-21)

Phase 3 replaces the provisional OMQ-3 and OMQ-11 answers that
[phase 2](ontology-move-phase-2.md) ran on. The RG model builds on Daniel Motz's draft
only: FCO 0.7.0, FCX 0.1.4 and RGO 0.5.0 at `d084bada`, unchanged. There is no old core
0.1.0 and no bridge.

## 1. What Johannes decided

All quotes are from [johannes-intent-2026-10-21.md](../../sources/johannes-intent-2026-10-21.md).

- **No bridge (OMQ-11, revised).** "versioning should cover this rather than a bridge to
  explain things. All runs should stay fine then, as old data can then still be referenced
  from an older version … we will have to work up the contradictions through the processes
  in the DMW itself rather than hotfixing it from outside". The old `rg:` terms leave the
  model completely. Old saved runs and dataset versions stay readable because they name
  older versions, which the history keeps. The term mapping survives only as frozen
  reference data ([ontology-move-mapping.csv](ontology-move-mapping.csv)), never as
  ontology.
- **No carry-over of the campaign classes (OMQ-3, revised).** The build-out Workflow runs
  on the entries that motivated them, on Daniel's base. Whatever they really need is
  proposed fresh into `rgx:`. Saved run 09 (phase 2's open OM-CS-3) is input for that
  review, not its result.
- **The FCO provenance mapping is RG project data (OMQ-2, revised).** Another lane moves it;
  phase 3 does not touch it.
- **OMQ-7 stays:** follow RGO by default. Deviate only where a competency question needs
  the distinction, and then as an `rgx:` proposal.
- **Build strictly on 0.5.0 and 0.7.0 for now** ("we should strictly build on 0.5.0 and
  0.7.7 version for now and work on top of that afterwards, we can have the proposed
  changes though in the dmw itself for review"; 0.7.7 read as FCO 0.7.0). The merged RG
  model is Daniel's modules plus only what has passed review. Every deviation (si neutri
  as its own provision form, one provision-form value list, a marker for prospective
  vacancies) stays an **open** change set for review, citing the question that needs it.
  Nothing that deviates from Daniel's versions merges in this round.
- "Make sure we clean up after ourselves in the spec so no poisonous stains remain."

## 2. Principles

- **Inside DMW.** Every step is a change set in the RG project, proposed by the process
  engineer and reviewed by the curator: sent back where the checks surface a contradiction,
  revised, then merged with the reason recorded. Seeds change only through
  `dmw-seed-export --with-history` and `dmw-saved-run-export` from that stack.
- **`main` stays honest.** No item is left untargeted by the shapes meant for it, and no
  label, question or example names a term the model no longer declares. Where a decision is
  open, the item says less (a label without a term, a question without a query) rather than
  something false.
- **History, not a bridge.** Removing an item keeps every earlier version in the history, so
  the saved runs and the reviewed annotation sets keep resolving. Label keys stay.
- **Derived artifacts are rebuilt by their Workflow,** never edited by hand.

## 3. The change sets, in order

```mermaid
flowchart LR
  A[P3-CS-1 remove the bridge] --> B[P3-CS-2 labels on RGO's default]
  B --> C[P3-CS-3 retire the old core]
  C --> D[P3-CS-4 Daniel's reference examples + shapes on FCO/RGO]
  D --> E[P3-CS-5 build-out runs on the four entries]
  E --> F[P3-CS-6 guideline rebuild]
  C -. tool approval .-> F
  E --> G[P3-CS-7 open deviation proposals]
```

| ID | Change set | Content | How contradictions are handled | State |
|---|---|---|---|---|
| P3-CS-1 | Remove the bridge | Remove "Old RG core 0.1.0 to FCO and RGO". The conventions stop naming it | The conflict check reports the 59 old terms' annotations as changed; acknowledged: the terms themselves leave in P3-CS-3 | merged 2026-10-21 (section 6) |
| P3-CS-2 | Labels follow RGO where its default applies | `vacancy` and `prospective_vacancy` → `rgo:VacancyEvent` (RGO's vacancy reasons cover "will become vacant"); `petition` → `rgo:petitioner`; `death` → `rgo:vacancy-by-death`; `resignation` → `rgo:vacancy-by-resignation`; `provision_mandate` → `rgo:ProvisionEvent`. `provision_si_neutri` and `renewed_provision` stay on `rgo:ProvisionEvent`. The conventions say deviations stay open proposals this round | Two labels are broader than a competency question needs: `prospective_vacancy` (question "existing vacancy or prospect") and `provision_si_neutri` (question "conditional provision and letter expedition"). Both are acknowledged with that reason: the label follows RGO 0.5.0, the distinction is an open proposal (P3-CS-7) | merged 2026-10-21 (section 6) |
| P3-CS-3 | Retire the old core | First commit: remove the six old modules and "RG core shapes"; the trigger role loses `rg:stringInRG` and `rg:stringInRGX`. The curator sends it back on what the checks name. Revision: the five campaign examples and the starter set leave (the build-out runs replace them); the six questions keep their wording and lose their `rg:` query and expected result; the nine labels without an RGO term keep their key and lose their term; the conventions say the old core has left | Sent back once with the list of items still using removed terms; merged after the revision. The stale annotation guideline is acknowledged: its rebuild is a tool step (P3-CS-6) | merged 2026-10-21 (section 6) |
| P3-CS-4 | Daniel's reference examples and shapes on FCO and RGO | RG III 01482 (`10301482`) and RG VI 02029 (`10602029`) re-anchored onto DMW's documents as `reference` examples, pinned to `d084bada`; shapes on FCO and RGO, each with a recorded failing case | Shapes come only with data they target. RG VI 02029 waits for the head question (OMF-8, Daniel). Both entries must join the seeded sample | next; no tool step, Daniel's review before they serve as references (OMQ-9) |
| P3-CS-5 | Build-out runs | The modelling Workflow on `10300058`, `10500240`, `10700441`, `10905046` with Daniel's examples as few-shot examples: new examples, `rgx:` proposals for what they need, the questions' queries on FCO, RGO and reviewed `rgx:` terms, a new starter set, the nine labels' terms | Saved run 09 is review input. Its `rgx:DeceasedStatus` points to a term Daniel deprecated: the review checks it | waits for tool approval ("Find term candidates") |
| P3-CS-6 | Rebuild the annotation guideline | "Build the annotation guideline" from the labels and model at `main` | removes the last old IRIs from `main` | waits for tool approval |
| P3-CS-7 | Open deviation proposals | `rgx:` proposals, each citing its question: si neutri as its own provision form, one provision-form value list (simple, nova, si neutri, si nulli), a marker for prospective vacancies | Proposed in a Thread so the open change set is a saved run; **not merged** this round (Johannes) | with P3-CS-5 |

**Why this order.** The bridge goes first: it declares no term, so nothing depends on it.
P3-CS-2 changes no term, only what labels point at. P3-CS-3 removes the old modules and the
old shapes in the same change set as everything that uses them, so no example is left
untargeted and no label or question names a removed term. New shapes arrive only with
the data they target (P3-CS-4). The questions get their queries back only when examples
exist that can answer them (P3-CS-5).

**Why the campaign examples leave rather than being realigned by hand.** Their content is
mostly the campaign classes that OMQ-3 no longer carries over, and Johannes wants the
build-out Workflow, not a hand edit, to decide what those entries need. Their versions stay
in the history; saved runs 03 to 06 name them there.

**Labels without a term.** `benefice_acceptance`, `concession`, `letter_expedition`,
`academic_qualification`, `benefice_incompatibility`, `birth_impediment`, `deceased_status`,
`noble_origin`, `unlawful_benefice_holding`: RGO 0.5.0 has no term for them. They keep
key, name, guidelines and examples, so the four reviewed annotation sets stay valid.
An annotation with such a label carries the label alone, with no model term. P3-CS-5 gives
them reviewed terms or retires them.

## 4. What waits, and for whom

| What | Waits for |
|---|---|
| P3-CS-5, P3-CS-6 (tool steps "Find term candidates", "Build the annotation guideline"; the import Workflow's live run) | Johannes at this PC: `dmw-connector tools approve` at the terminal. Never bypassed |
| P3-CS-4 for RG VI 02029 | Daniel: the head/regest split (OMF-8) |
| P3-CS-4 as evaluation references | Daniel's review of his encodings (OMQ-9) |
| P3-CS-7 merges, if ever | Johannes and Daniel: deviations stay open this round |
| `provision_mandate` → `rgo:ProvisionEvent` | Daniel: is `m. prov.` a provision? No question needs the distinction, so RGO's default applies until he answers |

## 5. Effect on the seed

- `rg-derived/items/ontology-modules/` keeps Daniel's six files only. The old modules, the
  bridge, "RG core shapes", the five campaign examples and the starter set leave
  `items/`; the history gains the phase 3 change sets, so a fresh `just seed-rg` replays
  their removals after the versions the saved runs name.
- `tests/seed/test_rg_seed.py`: no module declares or uses the old namespace; every label's
  terms are declared by the modules (classes, or RGO's role and value individuals).
- Acceptance as in phase 2: `just seed-rg` on a fresh, empty MongoDB, every item at `main`
  byte-equal after re-export, and the seed tests pass.

## 6. What ran (2026-10-21)

On a disposable stack (MongoDB `dmw-h12-mongo`, server from a snapshot of `HEAD`, the
fictional curator `curator@example.org`), seeded with `just seed-rg`'s two steps. The
process engineer's edits were proposed over the API, as phase 2's OM-CS-1, -2 and -4 were;
no agent and no tool step ran.

| Change set | ID | Review | Result |
|---|---|---|---|
| P3-CS-1 remove the bridge | `01a15d49-16fd…` | all checks pass; the conflict check reports the 59 old terms (and the FCO and RGO terms the bridge declared equivalent) as changed. Acknowledged | **merged** |
| P3-CS-2 labels on RGO's default | `01a15d4b-64b2…` | all checks pass, no finding. `prospective_vacancy` and `provision_si_neutri` held on RGO's term, with the two questions named in the merge reason | **merged** |
| P3-CS-3 retire the old core | `01a15d4c-a771…` | first commit: 231 conflict findings (5 examples, 6 questions, 9 labels, guideline, conventions) and the question on qualifications, birth impediments and holdings failing. **Sent back** with that list. Revision as planned; resubmitted: all checks pass; the guideline and the conventions' mention of the old namespace acknowledged | **merged** |

Afterwards `main` holds Daniel's six modules as the whole model, no shapes, no few-shot
examples, six questions tagged `query-pending`, 21 labels on FCO and RGO terms and 9 with
none. Saved run 09's open proposal is still open, as review input.

**Seed.** `dmw-seed-export --items all --with-history` wrote the three change sets into
`rg-derived/history/9a6d58547487.json`, removals included. The exporter does not delete
the files of items removed at `main`; the 14 files and their `provenance.json` entries were
removed by hand, matching `main` (a finding for the seeding owner: `--items all` could prune
them). Saved runs did not change.

**Acceptance (2026-10-21).** From a snapshot of `HEAD` with these seeds, on an empty
MongoDB: `just seed-rg`'s two steps, 679 s, exit 0. The three history files replayed
28 + 4 + 3 change sets, the library was pinned, and the eight saved runs imported: runs 04
to 06 scrapped their proposals again, run 09 replayed its open proposal, and no saved run
merged anything. Exported again from that server, every item at `main` equals the seed
byte for byte, no removed item came back, and no change set was missing from the history
(only `provenance.json` names the new server's change sets). `tests/seed` passes (74
tests), with `test_rg_seed.py` now checking that every label's terms are declared by the
modules and that only the guideline and the conventions name the old namespace.

**Findings.**

- **A send-back leaves no trace in the seed.** The history keeps a change set's final items
  and merge reason, not the decisions or the commit that was sent back. The merge reason
  of P3-CS-3 names the send-back.
- **Open proposals need a Thread to reach a seed.** Only saved runs carry open change sets,
  so P3-CS-7's deviations are proposed in a Thread (the build-out run), not over the API.
- **RG III 01482 and RG VI 02029 join the sample only through a saved run's
  `corpus_keys`** (`tools/rg/dmw_rg/sample.py`); P3-CS-4 must come with its Thread.
- **`rgx:DeceasedStatus` in saved run 09 aligns to a term Daniel deprecated**
  (`rgo:VacancyByDeath`); the build-out review checks it.
