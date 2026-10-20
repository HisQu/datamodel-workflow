# The RG project: the generic v1 processes bound to the real RG

This seed sets up a project on the **Repertorium Germanicum** (RG): the real corpus, v1's
real artifacts, and the v1 workflow as processes from MVP 1, ready to run. The walkthrough
is [docs/demo/rg/README.md](../../../docs/demo/rg/README.md).

**The project is the generic processes plus bindings, nothing else.** No server, connector
or web app code knows the RG. The Workflows, steps, prompts, tools and skills are MVP 1's
(`seed/processes/items`), copied with their own item IDs (an item ID is unique on a
server) and otherwise unchanged; what makes them RG is which items they bind.

| Generic (MVP 1's items, unchanged) | RG binding |
|---|---|
| Workflows: build the guideline, prepare the entry, annotate and model, extraction mode, draft competency questions, improve this process | — |
| Steps, prompts, the assistant | — |
| Tools: `render_annotation_guideline`, `expand_abbreviations`, `check_trigger_coverage` | — |
| Skills: `ontology-lookup`, `dmw-authoring`; the process formats reference | — |
| The label list a step names | **v1's 9 core labels** (`items/label-lists/rg-core-labels.json`) |
| The guideline the annotate and extract steps read | **v1's guideline** (`rg-derived/items/artifacts/annotation-guideline.md`), until "Build the annotation guideline" proposes its successor |
| The few-shot pool | **v1's worked example** RG 1 10100377 (`rg-derived/items/few-shot-examples/`), plus what modelling runs add |
| The abbreviation table `expand_abbreviations` reads | **v1's 561 RG abbreviations** from the Embedding package (`rg-derived/items/artifacts/rg-abbreviations.json`) |
| The ontology | **the core ontology** `core@d9cb1be6`, six modules (`items/ontology-modules/rgo-*.ttl`) |
| The modelling conventions `ontology-lookup` bundles | **RG conventions** after v1's `docs/rg1-377.ttl` (`items/artifacts/modelling-conventions.md`) |
| Shapes | **none yet**: the core ontology has no SHACL shapes at the pinned commit; checks run consistency and competency questions only |
| The embedding model for few-shot selection | not bound yet: the generic selection items are authored in the app ([campaign](../../../docs/demo/rg/campaign.md)); RG will bind `paraphrase-multilingual-mpnet-base-v2` (v1's index `paraphrase-multilingual-mpnet_resolved`) |
| The corpus and its segmentation | **RG 1 to RG 10** from `HisQu/RG_data`, one document per Petentenvita, `head` and `subentry` segments (`corpus/segmentation.json`); a sample by default |
| — | Reference only, bound by nothing: the **historians' taxonomy** (`rg-derived/items/artifacts/historians-taxonomy.md`, v1 `main@1390cd8`), for agents to consult when a new class comes up |

## Layout

```
seed.json             the loader reads items/ and rg-derived/items/ as one layer
derivation.toml       which MVP 1 files are copied, and the RG ID of every item ID they name
derive.py             copies them, remaps IDs, repins; --check in the tests
derived-items.json    written by derive.py: each copy and the MVP 1 version it comes from
items/                the copies, the ontology modules, the label list, the conventions
rg-derived/           everything with RG text, which needs DHI permission before publication
                      (rg-derived/README.md): the guideline, the abbreviations, the taxonomy,
                      the few-shot example, and the saved example runs
corpus/               corpus.json (its name) and segmentation.json; the documents come from
                      RG_data at seed time (tools/rg) and are never committed
```

After MVP 1's items change, run from `server/`:

```
uv run python seed/rg/derive.py
```

## Loading it

`just seed-rg <email>` converts `RG_data`, takes the sample and loads the seed; `just
seed-rg-full <email>` loads every entry. By hand, from `server/`:

```
uv run dmw-seed-processes --project RG --email <curator> --server <origin> \
    --seed-directory seed/rg --corpus-documents <sample.jsonl>
```

The corpus is imported in chunks of 2,000 documents; running it again changes nothing.
