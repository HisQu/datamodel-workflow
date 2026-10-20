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
| `items/few-shot-examples/rg1-377-voginelet.json` | one RG 1 entry (key 10100377) and v1's model of it | HisQu/Ontology-Development `core@d9cb1be6`, `docs/rg1-377.ttl`; the text from HisQu/RG_data |
| `items/label-lists/rg-core-labels.json` | v1's nine core labels and the campaign's, with RG word forms as triggers and quoted examples | the RG campaign, 2026-10-20, on HisQu/RG_data `335bd2dc` |
| `items/ontology-modules/rgo-core.ttl`, `rgo-assertions.ttl` | the core modules with the campaign's general classes, whose `skos:example`s quote the two entries backing each | the RG campaign, 2026-10-20 |
| `items/artifacts/`, `items/few-shot-examples/`, `items/competency-questions/`, `items/shapes/` (the rest) | the campaign's corpus description, annotation sets, starter set, modelling examples, questions and shapes, quoting entries | the RG campaign, 2026-10-20 |
| `history/*.json` | every merged change set that made an earlier version of the RG items, with their files (`dmw-change-set-history/1`) | exported from the campaign's stack with `dmw-seed-export --with-history` |
| `saved-runs/*.json` | the recorded example runs: the guideline run, and the campaign's modelling, extraction and competency-question runs on the updated source; the entries they ran on as the turns read them, the annotations' quotes, the agents' messages | recorded on local stacks, see [docs/demo/rg/README.md](../../../../docs/demo/rg/README.md) and the [campaign](../../../../docs/demo/rg/campaign.md) |

The saved runs keep only what a run needs: entries are named by key and version, and the
import checks the text against the corpus it is loaded with.
