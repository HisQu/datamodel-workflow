# The RG project: the DMW library's processes bound to the real RG

This seed sets up a project on the **Repertorium Germanicum** (RG): the real corpus, v1's
real artifacts, the RG process campaign's results, and the DMW library pinned for every
process item. The walkthrough is [docs/demo/rg/README.md](../../../docs/demo/rg/README.md).

The project's FCO provenance mapping is `provenance-mapping.toml`. Bind it to this
project's ID in the server configuration before recording new results; the platform
default is neutral. See [project loading](../../../docs/distribution.md#load-rg-separately).

**The project is its data and its bindings, nothing else** (ADR-0021,
[process-governance.md](../../../docs/components/process-governance.md) PG-5). The
Workflows, steps, prompts, tools and skills are the library's
(`seed/library`), pinned at its latest version and run unchanged; RG's bindings artifact
(`items/artifacts/rg-bindings.json`) gives each role the library's items read one of RG's
own items. No server, connector or web app code knows the RG.

| Role the library's items read | RG binds |
|---|---|
| `label_list` | **RG labels**: v1's nine core labels and the campaign's (`rg-derived/items/label-lists/rg-core-labels.json`) |
| `annotation_guideline` | **the guideline** rebuilt from them and the ontology's term cards by "Build the annotation guideline" (`rg-derived/items/artifacts/annotation-guideline.md`), last after the repin to `core@946e76d4` |
| `corpus_description` | **Corpus description**: what the entries are, their languages, how segment paths look (`rg-derived/items/artifacts/corpus-description.md`) |
| `term_properties` | **Term properties**: `skos:altLabel` as the trigger, as RGO keeps register forms, IAO's usage example and `skos:example`, `skos:scopeNote` and `skos:editorialNote` (`rg-derived/items/artifacts/term-properties.json`) |
| `abbreviation_table` | **v1's 561 RG abbreviations** from the Embedding package (`rg-derived/items/artifacts/rg-abbreviations.json`) |
| `reference_vocabularies` | **the historians' taxonomy** as a reference vocabulary for the term matcher (`rg-derived/items/artifacts/reference-vocabularies.json`) |
| `ontology_conventions` | **RG modelling conventions** for FCO, FCX and RGO after Daniel Motz's worked regests and extraction guide (`items/artifacts/modelling-conventions.md`) |
| `abox_view` | **RG view profile**: the evidence layer the conventions ask for (FCO's mentions, entity attestations and evidence sets, RGO's structural elements, FCX's extraction run and `fcx:hasStatus`), which the regest view folds under each statement (`items/artifacts/abox-view.json`, abox-view.md AB-5; on a loaded RG, `just seed-rg-view-profile`) |
| `upstream_modules` | **Upstream ontology modules**: Daniel's six files, all pinned by one commit `c73ab706`, and W3C OWL-Time, each by repository, path, the source file's SHA-256, the stored item's SHA-256 and licence, with the transformation between them named (`items/artifacts/upstream-ontology-modules.json`) |

Besides: the ontology, which builds on Daniel Motz's stack (FCO 0.8.0, FCX 0.3.0, RGO 0.6.0, branch
`core` at `c73ab706`, repinned from `rgo-0.5.0-rg-vi-02029@d084bada` on 2026-10-27 (OM-CS-8, to
`946e76d4`) and to `c73ab706` on 2026-11-03 (F158: four definitions and one English label
changed, no term added, removed or deprecated);
`rg-derived/items/ontology-modules/upstream-*.ttl`, his files' triples unchanged, CC BY 4.0;
their imports of PROV-O, Web Annotation and HiCO are not pinned and resolve online; W3C OWL-Time,
in which FCX writes its date records without importing it, is pinned beside them as
`upstream-owl-time.ttl`, 2026-11-03), and nothing else: the old core (`core@d9cb1be6` and the
campaign's classes), its bridge, "RG core shapes", the campaign's few-shot examples and their
starter set left `main` through reviewed change sets and stay in the history
([phase 3](../../../docs/demo/rg/ontology-move-phase-3.md)); the campaign's competency questions,
whose queries wait for examples on FCO and RGO, the reviewed annotation sets, the historians' taxonomy (`rg-derived/items/artifacts/historians-taxonomy.md`,
v1 `main@1390cd8`, reference only), the host's checked context sizes, and Daniel's mockup vitae
as few-shot examples for instance data (F158, `rg-derived/items/few-shot-examples/rg-*.json`, tag
`abox`). Each names its RG document as its source; `document-records.json` lets a load name the
loaded document by key and text digest, which a full load has and the sample does not; it also
records the documents the four retired annotation sets name, so a load retires the sets as an
earlier load wrote them. The corpus is RG
1 to RG 10 from `HisQu/RG_data`, one document per Petentenvita, `head` and `subentry`
segments (`corpus/segmentation.json`); a sample by default.

## Layout

```
seed.json             items/ and rg-derived/items/ as one layer, the history, the library, the saved runs
items/                RG's bindings, the conventions and the core modules without RG text,
                      and RG's own processes (F63): "Update the source" (M3-1) with its step
                      "Convert the source" and the reviewed tool convert_rg_source (body from
                      tools/rg/reviewed-tool.py), and "Render the regests" with its step and
                      the reviewed tool render_regests, which runs Daniel's regest viewer from
                      hosted-sources/ (F11 option A, F84 D-15; Documents shows the regest
                      itself, F94). Until 29 Oct 2026 they were a separate "RG library"; a
                      library holds only what several projects share
repin.py, ruff.toml   keep those processes canonical and pinned (`uv run --no-sync python
                      seed/rg/repin.py`); their tools are exported byte for byte, not reformatted
rg-derived/           everything with RG text, which needs DHI permission before publication
                      (rg-derived/README.md): the data the campaign made, its history, and
                      the saved example runs
corpus/               corpus.json (its name) and segmentation.json; the documents come from
                      RG_data at seed time (tools/rg) and are never committed
provenance.json       where each exported version came from
hosted-sources/       Daniel's regest viewer (HisQu/Ontology-Development at 4afd98e0,
                      src/viewer/regest_viewer.py), unchanged and pinned by SHA-256 in
                      seed.json; the loader makes it the project's hosted source
                      "Ontology-Development", which "Render the regests" reads. The repository
                      is private and a fresh installation cannot fetch it. Never edit it here.
```

The items are the campaign's final state, exported with `dmw-seed-export --with-history`
from its stack; `rg-derived/history/` holds every merged change set that made an earlier
version, with the revisions the saved runs read, and is replayed before the items.

## Loading it

`just seed-rg <email>` converts `RG_data` (the component clone `../components/RG_data` by
default, the reviewed update the saved runs were recorded on), takes the sample, loads the
DMW library, then this seed: its history, its items, the library pin and the saved runs.
`just seed-rg-full <email>` loads every entry. By hand, from `server/`:

```
uv run dmw-seed-processes --project RG --email <curator> --server <origin> \
    --seed-directory seed/rg --corpus-documents <sample.jsonl>
```

The corpus is imported in chunks of 2,000 documents; running it again changes nothing.
