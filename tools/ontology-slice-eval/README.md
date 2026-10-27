# Ontology slice evaluator

A dev and benchmark tool, not product code. It scores DMW's ontology slice (content D-19,
`server/src/dmw/content/ontology/slice/`) on a gold set of register entries and the classes
and properties a modeller needs for each, and prints a Markdown table.

The gold set and the idea come from haiu (HisQu AI Utilities) by Martin Kuric, MIT licence:
its benchmark's positive control ("directly from RDF") is the `whole ontology` arm here, and
its `Retrieval_TestPairs-RG_Gesamtontologie-2_3.xlsx` columns `Klassen_BK` and
`Properties_BK` are `gold/haiu-rg-2_3.json` (carry-over row CO-13). The gold file
holds entry keys and expected labels only. The entries' text is Repertorium Germanicum text,
read at run time from the workbook and never written anywhere.

## Arms

| Arm | What the slice gets |
|---|---|
| whole ontology (control) | every term: is every gold label in the ontology? |
| text only | the entry's header and sub-entry, and their abbreviation-expanded reading |
| text + 3 similar examples | also the gold terms of the three other entries whose text anchors overlap most (a stand-in for the modelling Workflow's similar accepted examples; optimistic, since one annotator wrote all ten) |

Recall is exact-IRI recall of the gold classes and properties. Turtle tokens are characters /
2.5 of the slice's terms with their whole axioms, haiu's own estimate, so they compare with
haiu's recorded numbers; card tokens are what the slice's prompt text costs (characters / 4).

## Running it

From this folder, with the legacy checkouts beside the repository:

```
uv run --no-sync --project ../../server python -m dmw_slice_eval \
  --gold gold/haiu-rg-2_3.json \
  --workbook ../../../legacy/dmw/datamodel-workflow/.local/review/haiu-main/benchmarks/testpairs/Retrieval_TestPairs-RG_Gesamtontologie-2_3.xlsx \
  --ontology ../../../legacy/deps/Ontology-Development-guidelines/files/processed/rg_ontology.ttl \
  --abbreviations ../../../legacy/deps/Embedding/src/data/meta/eindeutigeAbk.json
```

The ontology is the RG main ontology at `Ontology-Development-guidelines` `f81074a`, not haiu's
exact snapshot (`hat Namensstatus` does not exist in it). The abbreviation expansion follows
v1's rule for matching only; the modelling Workflow uses the pinned Embedding package.

## Result (2026-10-27)

| Arm | Classes | Properties | Terms (mean) | Card tokens (median) | Turtle tokens (mean) |
|---|---:|---:|---:|---:|---:|
| whole ontology (control) | 110/110 | 97/97 | 950 | – | 242,172 |
| text only | 68/110 | 49/97 | 47 | 3,043 | 12,467 |
| text + 3 similar examples | 96/110 | 95/97 | 128 | 8,094 | 30,124 |
| haiu default hybrid, run 249 (archived) | 96/110 | 82/98 | 403 names | – | 69,130 |
| haiu default hybrid, run 264 (archived) | 99/110 | 90/98 | 431 names | – | 72,313 |
| haiu lexical only + closure, run 249 (archived) | 67/110 | 41/98 | 73 names | – | 11,091 |

haiu's rows are its archived workbooks (`docs/assets/example_benchmarks/249-*`, `264-*` in the
haiu review copy), on its own ontology snapshot, with 98 property occurrences.
