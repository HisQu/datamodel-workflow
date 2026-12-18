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

## Live: the modelling step with v1's context and with the slice

`dmw_slice_eval.live` and `live/modelling_turns.mjs` run a few real agent turns through the
connector's ACP route, as `scripts/verify/live_acp_turn.mjs` (run by `just verify`) does: the agent logged in on
this PC, a fictional minimal connector configuration in a temporary folder (never the user's
DMW configuration), and a local MCP server. Each turn gets one planning prompt for one gold
entry and must name the ontology terms the entry's model needs, as a JSON list:

| Arm | Ontology context in the prompt | Tools |
|---|---|---|
| `v1` | haiu's own retrieved Turtle for the entry (its archived run 264), as OPA put it | none |
| `slice` | the slice (text + 3 similar examples) | `select_ontology_slice`, `read_ontology_slice`, `search_ontology_terms`, answered by `python -m dmw_slice_eval.live serve` over the same model |

Scored: exact-IRI recall of the gold classes and properties, terms named, invented terms (not
in the ontology), tool calls, and the model, tokens and cost each turn reports.

```
uv run --no-sync --project ../../server python -m dmw_slice_eval.live prompts <gold, workbook, ontology, abbreviations> --haiu-retrieval <haiu run 264's retrieval/default> --file prompts.json
node live/modelling_turns.mjs <built connector> codex prompts.json results.json -- uv run --no-sync --project ../../server python -m dmw_slice_eval.live serve <same arguments> --file x
uv run --no-sync --project ../../server python -m dmw_slice_eval.live score <same arguments> --file results.json
```

### Result (2026-10-27, Codex `gpt-6.1-sol`, three entries)

| Arm | Classes | Properties | Terms named | Invented | Tool calls | Uncached input tokens per turn |
|---|---:|---:|---:|---:|---:|---:|
| `v1` (haiu's Turtle, no tools) | 30/41 | 27/35 | 35–39 | 3 * | 0 | 72,571–78,047 |
| `slice` + tools | 28/41 | 27/35 | 31–35 | 0 | 2–14 | 15,246–27,124 |

\* Each is `:hat_Namen`, which haiu's own ontology snapshot has and the test ontology does
not: a version mismatch, not an invention. Every turn ended `agent_failed: exited` after
its answer (the Codex adapter exits when the turn ends in this harness); answers and usage
were complete. Cost: the subscription route reports none. Three entries cannot show a
difference in recall; the slice gives the same recall from about a third of the input.

### Result (2026-10-27, Codex `gpt-6.1-sol`, all ten entries, 20 turns)

| Arm | Classes | Properties | Terms named | Invented domain terms | Tool calls | Uncached input tokens | Output tokens | Median seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `v1` (haiu's Turtle, no tools) | 82/110 | 77/97 | 331 | 0 * | 0 | 729,393 | 15,462 | 48 |
| `slice` + tools | 86/110 | 83/97 | 299 | 0 | 95 | 250,012 | 12,903 | 40.5 |

\* The scorer counts 16 for `v1`: `:hat_Namen` (10) and `:Objekt` (1) are in haiu's own
ontology snapshot, which its Turtle came from, but not in the test ontology; `rdfs:label` (5)
is RDF's own label property. None is an invented domain term. Cached input (prompt caching
by the provider) was 1,704,064 tokens for `v1` and 1,082,240 for `slice`. The subscription
route reports no cost. Every turn ended `agent_failed: exited` after its answer; all twenty
answers carried a readable term list.

Per entry (classes and properties found together), the slice arm did better on 6 entries,
worse on 3 and the same on 1: a sign test gives p ≈ 0.5, so ten entries show no significant
difference in recall. What the slice arm does show is the same or slightly better recall
(+4 classes, +6 properties) from about a third of the uncached input, with the agent asking
for more through the tools (0 to 24 calls a turn) rather than reading everything.
