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
| `items/ontology-modules/upstream-*.ttl` | Daniel Motz's six modules (FCO, FCX, RGO), unchanged; their usage examples quote short RG phrases. Beside them W3C OWL-Time (`upstream-owl-time.ttl`), unchanged, in which FCX writes its date records | HisQu/Ontology-Development `core@c73ab706`, CC BY 4.0; w3c/sdw-time `dfe369f0` `rdf/time.ttl`, CC BY 4.0 |
| `items/few-shot-examples/rg-*.json` | Daniel Motz's mockup vitae RG III 01482, RG VI 02029, RG IX 00109 and RG IV 06680 as instance-data examples (F158): RG text as input and in the Turtle's fragment texts. Each example's notes pin its file by commit, path and SHA-256 | HisQu/Ontology-Development `core@c73ab706`, `src/ontology/mockup/`, CC BY 4.0; the 3/1482 input from RG's corpus at the seed's recorded commit (`HisQu/RG_data@b5b325e8`, `corpus/source.json`) |
| `rg-demo-update/` | a targeted seed: moves a server's demo step and demo Workflow from F163's versions to these, whose extraction reads RG's modelling conventions, and nothing else ([its README](rg-demo-update/README.md)) | `rg-demo-examples/` items |
| `rg-demo-workflows/` | a targeted seed: adds the TBox demo Workflow and moves the demo Extraction from the version live RG holds to the one that ends in acceptance, and nothing else ([its README](rg-demo-workflows/README.md)) | `rg-demo-examples/` and `../items/` items |
| `rg-demo-examples/items/skills/rg-extraction-profile.md` | Daniel Motz's extraction profile for the RG, unchanged, after a DMW part on applying it; its rules and case notes quote RG entries (RG VI 02029, RG V 01099 and others) | HisQu/Ontology-Development `core@5fbe063`, `src/guide/extraction.md`, by Daniel Motz; that repository has no licence file, so its licence is still to be settled |
| `rg-extraction-skill/` | a targeted seed: adds the skill "rg-extraction-profile" and moves "rg-worked-vitae" from the version live RG holds to the one whose point 5 keeps every mention, and nothing else ([its README](rg-extraction-skill/README.md)) | `rg-demo-examples/` items |
| `rg-core-repin/` | a targeted seed: moves a server's RG project to these modules and their pins, over exactly the versions RG shipped before (origin/v2 `73c110e82`), and nothing else ([its README](rg-core-repin/README.md)) | this folder's items |
| `items/artifacts/`, `items/competency-questions/` (the rest) | the campaign's corpus description and questions, quoting entries | the RG campaign, 2026-10-20 |
| `rg-demo-examples/` | a seed of its own, loaded into RG by `just seed-rg-demo` (a demo shortcut, F163): Daniel Motz's three worked vitae (RG III 01482, VI 02029, IX 00185) as few-shot examples, with their entries' texts, and a demo Workflow that always shows them ([its README](rg-demo-examples/README.md)) | HisQu/Ontology-Development `core@c73ab706`, `src/ontology/mockup/`, CC BY 4.0; HisQu/RG_data `b5b325e8` |
| `history/*.json` | every merged change set that made an earlier version of the RG items, with their files (`dmw-change-set-history/1`), including the old core's modules, shapes and the campaign's examples and starter set, which left `main` on 2026-10-21 ([phase 3](../../../../docs/demo/rg/ontology-move-phase-3.md)) | exported from the campaign's stack with `dmw-seed-export --with-history` |

The recorded example runs and the campaign's four annotation sets left the seed on 2 Nov
(decision 4A): both example pools start empty. The history still holds the change sets that
made the sets, so `seed.json` retires them after its layers, and names the recordings it
retired (`retired_runs`), so a project's next load removes the Runs imported from them.
