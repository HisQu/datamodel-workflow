# RG-derived content: needs DHI permission before publication

Everything in this folder contains text taken from the **Repertorium Germanicum** (RG), or
derived from it. The RG is published by the Deutsches Historisches Institut in Rom (DHI
Rom). No open licence for the RG or for datasets derived from it has been found, and
permission to redistribute either is not established
([licensing research](../../../../docs/research/licensing.md), section "RG Online and
RG-derived datasets").

**Before this repository, or anything from this folder, is published, the DHI's permission
is needed.** Until then it stays in this one folder, so it can be left out or removed in
one step. Everything else in `server/seed/rg/` holds no RG text: the corpus is loaded from
`RG_data` at seed time and never committed.

| File | What RG text it holds | Source |
|---|---|---|
| `items/artifacts/annotation-guideline.md` | v1's annotation guideline; three short RG phrases in its "Unklare Fälle" section | HisQu/Ontology-Development `core@d9cb1be6`, `files/guidelines/rg_annotation_guidelines.md` |
| `items/artifacts/rg-abbreviations.json` | v1's table of 561 unambiguous RG abbreviations, built from the RG's abbreviation index | HisQu/Embedding `dev@581d7629`, `src/embedding/abbreviations/data/eindeutigeAbk.json` |
| `items/artifacts/historians-taxonomy.md` | the historians' taxonomy, with RG word forms (`rg:stringInRG`) | HisQu/Ontology-Development `main@1390cd8`, `files/raw/rg_ontology.ttl` |
| `items/label-lists/rg-core-labels.json` | v1's nine core labels and the campaign's, with RG word forms as triggers and quoted examples | the RG campaign, 2026-10-20, on HisQu/RG_data `335bd2dc` |
| `items/ontology-modules/upstream-*.ttl` | Daniel Motz's six modules (FCO, FCX, RGO), unchanged; their usage examples quote short RG phrases. Beside them W3C OWL-Time (`upstream-owl-time.ttl`), unchanged, in which FCX writes its date records | HisQu/Ontology-Development `core@7aeaad70`, CC BY 4.0; w3c/sdw-time `dfe369f0` `rdf/time.ttl`, CC BY 4.0 |
| `items/few-shot-examples/rg-*.json` | Daniel Motz's mockup vitae RG III 01482, RG VI 02029, RG IX 00109 and RG IV 06680 as instance-data examples (F158): RG text as input and in the Turtle's fragment texts. Each example's notes pin its file by commit, path and SHA-256 | HisQu/Ontology-Development `core@c73ab706`, `src/ontology/mockup/`, CC BY 4.0; the 3/1482 input from RG's corpus at the seed's recorded commit (`HisQu/RG_data@b5b325e8`, `corpus/source.json`) |
| `rg-demo-examples/items/artifacts/extraction-profile.md`, `items/skills/rg-extraction-profile.md` | the extraction profile for the RG, unchanged, and the skill that applies it; the profile's rules and case notes quote RG entries (RG VI 02029, RG V 01099 and others); the skill names the register's constructions ("m. conf.", "insimul"), and its example is an invented entry (Johannes, 1 Dec 08:14) | HisQu/Ontology-Development `core@5fbe063`, `src/guide/extraction.md`; that repository has no licence file, so its licence is still to be settled |
| `rg-extraction-skill/` | a targeted seed: adds the skill "rg-extraction-profile" with its reference and the Workflow "Extract a regest's instance data with the extraction profile" with its extract step, and moves "rg-worked-vitae" (point 5 keeps every mention) and the demo Extraction and step that pin it from the versions live RG holds, and nothing else ([its README](rg-extraction-skill/README.md)); spent since its live load on 1 Dec 06:42 | `rg-demo-examples/` items |
| `rg-extraction-draft/` | a targeted seed: moves RG's two extraction Workflows to the checked draft file (the skill "rg-extraction-profile", the profile's extract step with its own agent instructions, the demo Extraction and its step) over the versions `rg-extraction-skill/` left on live, and nothing else ([its README](rg-extraction-draft/README.md)) | `rg-demo-examples/` items |
| `rg-core-repin/` | a targeted seed: moves a server's RG project to these modules and their pins, over exactly the versions RG shipped before (origin/v2 `73c110e82`), and nothing else ([its README](rg-core-repin/README.md)) | this folder's items |
| `rg-stack-upgrade/` | a targeted seed: moves a project holding this seed's items to Daniel Motz's FCO 0.12.1, FCX 0.6.0 and RGO 0.17.1 and the RG items that use their terms, over exactly this seed's versions; folded into `items/` and `history/` once a curator has merged it on a server ([its README](rg-stack-upgrade/README.md)) | HisQu/Ontology-Development `core@d09c2c8a`, each module under the licence its file declares |
| `items/artifacts/`, `items/competency-questions/` (the rest) | the campaign's corpus description and questions, quoting entries | the RG campaign, 2026-10-20 |
| `rg-demo-examples/` | a seed of its own, loaded into RG by `just seed-rg-demo` (a demo shortcut, F163): Daniel Motz's three worked vitae (RG III 01482, VI 02029, IX 00185) as few-shot examples, with their entries' texts, and a demo Workflow that always shows them ([its README](rg-demo-examples/README.md)) | HisQu/Ontology-Development `core@c73ab706`, `src/ontology/mockup/`, CC BY 4.0; HisQu/RG_data `b5b325e8` |
| `history/*.json` | every merged change set that made an earlier version of the RG items, with their files (`dmw-change-set-history/1`), including the old core's modules, shapes and the campaign's examples and starter set, which left `main` on 2026-10-21 ([phase 3](../../../../docs/demo/rg/ontology-move-phase-3.md)) | exported from the campaign's stack with `dmw-seed-export --with-history`; `06-live-repins.json` holds live RG's five repins (3 Nov: `core@c73ab706` and OWL-Time; 26 and 27 Nov: RGO 0.7.0, FCO 0.8.1, RGO 0.10.1, RGO 0.11.0), each with the files `rg-core-repin` loaded, live's own merge comment and acknowledgement note, and, for the two merges that acknowledged conflicts (RGO 0.10.1 and 0.11.0), the findings at levels conflict and check of the conflict check each acknowledgement names, as live stored it (read from live on 30 Nov). A fresh load acknowledges a conflict only if it is among those, matched by kind, term and item, and stops at a new item or term. A replay never takes an item back: a project past a repin, or holding a newer version than its base, leaves it out and the load report names it; one with newer versions beside others at the base stops for a curator (history_versions.py). Known gap (provisional, 30 Nov): histories 01 to 05 name no conflicts, so their replays still acknowledge any with their recorded reason |

The recorded example runs and the campaign's four annotation sets left the seed on 2 Nov
(decision 4A): both example pools start empty. The history still holds the change sets that
made the sets, so `seed.json` retires them after its layers, and names the recordings it
retired (`retired_runs`), so a project's next load removes the Runs imported from them.
