# C-B5 · Vector search, few-shot selection and abbreviation expansion

Status: proposed, 2026-10-20 · Owners: module B (source scopes as selectors), the connector
(embedding, indexes), seed tool items (the search code itself) · Part of
[processes.md](processes.md)

Johannes ([2026-10-20](../sources/johannes-intent-2026-10-20.md#verbatim)): v1's few-shot
example selection should be "a tool call where it also runs the vector embedding thing and
we have control over it", with "a more unified approach to have vector searches be
something that can be coded up and the source reference be also flexibly choosebale from
document to any combination of hierarchical subsets of documents based on the source for
equivalence checks". v1's abbreviation expansion before embedding is "a process step we
can mirror", as the example of what a tool step looks like.

## Responsibility

Make every vector search a recorded tool step over an exact, typed source scope: the
scope resolves to frozen units, a preprocessing chain (such as abbreviation expansion)
turns them into text, an embedding model turns the text into vectors on the host's PC,
and a query returns exact references with scores that later steps use.

## Satisfies

FR-THREAD-9 (context condensed to what is relevant), FR-WF-1 (few-shot selection as a
step configuration), FR-CONN-3 (embedding calls leave from the PC), NFR-4 and NFR-16
(every hit names an exact version), NFR-8 (cheap: incremental, memoised), NFR-10 (bounded
indexes); Q-69.

## Evidence from v1

| v1 | What it did | Kept as |
|---|---|---|
| `legacy/deps/Embedding/src/embedding/resolve_abbreviations.py` | built `eindeutigeAbk.json` from `RGAbkVerz.xls` and `Dioc-Abkuerzungen.txt`, longest abbreviation first, dropped ambiguous (`?`) solutions, replaced whole words case-insensitively, re-inserted full stops | V-3, as a table artifact and a tool |
| `legacy/deps/Embedding/src/embedding/lemma_embedding.py` | SentenceTransformer per sub-entry (header + sub-entry), FAISS store named `<model>_<resolved>` | V-4, V-5: the name becomes a manifest |
| `legacy/pipelines/NER/src/ner/scripts/example_retrieval.py` | mean of a regest's sub-entry vectors; a mini index of only the annotated examples; top N, skipping the query itself | V-6, V-7 |
| `legacy/deps/Embedding-query-index/src/embedding/{index_builder,index_provenance,document_index}.py` | whole-document vectors, a manifest with model ID, checkpoint version, preprocessing identity, dimension and per-vector source mapping with text hashes; eligibility by exact text hash; ties by score then ID; atomic writes | V-5, V-6, nearly as is in spirit |
| `legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_merge_review.py` | candidate matches between generated and existing ontology terms with a composite (Jaro–Winkler) similarity | V-8 |

## Decisions

### V-1 · Source scopes are typed, composable and resolve to frozen units

A **unit** is one thing that gets one vector: a document, a segment, an item or an
ontology term, each with a reference and the SHA-256 of its text. A **source scope** says
which units, as one value of a closed, versioned grammar (selector `source_scope@1`):

| Form | Units | Example |
|---|---|---|
| `{corpus: "bound"}` | every document of the bound corpus version | the whole corpus |
| `{documents: [VersionRef or key]}` | those documents | one regest |
| `{metadata: {field: value}}` | documents whose metadata matches | one volume |
| `{segments: {type, within: scope}}` | segments of that type inside the scope's documents | all sub-entries of one volume |
| `{segment_refs: [SegmentRef]}` | those segments | hand-picked passages |
| `{items: {kind, filter}}` | items of a kind at the bound content version; `filter` by tags, or `accepted: true` for annotation sets | few-shot examples tagged `people` |
| `{terms: {term_kinds, modules}}` | ontology terms of the bound content version, as term-card text | all classes |
| `{union: [scope]}`, `{intersection: [scope]}`, `{except: [scope, scope]}` | set algebra on unit references | sub-entries of volume 3 except those already annotated |

- **Resolution** is module B, pure and deterministic: the units in reference order, the
  digest of that list, and the exact versions read. It is a selector, so it runs at
  preparation and is recorded like every selector (T-4). Hierarchy comes from the
  segmentation stored in each document (content D-4, D-6), so "segments of type X within
  Y" needs no index.
- **Bodies stay lazy:** the frozen input holds unit references and text hashes; the
  connector fetches only text it does not have (P-15 E-8). A scope larger than
  `maximum_scope_units` is refused before any run (`content_limit_exceeded`).
- **Unit text:** a document's text, a segment's span, an item's text field (a few-shot
  example's `input_text`, an annotation set's document text), or a term card rendered as
  `label · definition · parents` by the term-card text rendering version.

### V-2 · The search code is item tools

Johannes wants vector searches that "can be coded up", so the search logic is ordinary
tool items ([processes.md P-2](processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface)),
reviewed and versioned. The connector supplies only primitives through the tool SDK:
read units, `embed(texts)` over the loopback endpoint, write and read derived vectors, and
exact top-k by cosine. Seed tools (JavaScript, Node built-ins only):

| Tool | Inputs → outputs | Model use |
|---|---|---|
| `expand_abbreviations` | `text_units`, abbreviation table (`item`) → `text_units` with source maps | none |
| `embed_units` | `text_units`, parameters (batch size) → `derived` vector set | embedding |
| `vector_query` | query `text_units` (one or more), candidate vector set (`derived`), parameters (`k`, `minimum_score`, `exclude_same_unit`, `aggregate`: `mean` or `max` over query units) → `item_refs` with scores | none |
| `lexical_match` | query `text_units`, candidate `text_units`, `k` → `item_refs` (normalised Jaro–Winkler) | none |
| `merge_rankings` | several `item_refs`, weights → `item_refs` | none |

New kinds of search are new tools or new Workflows of these, never DMW code.

### V-3 · Abbreviation expansion is a preceding tool step

- **The table** is an artifact item with schema `dmw-abbreviation-table/1`: a list of
  `{abbreviation, expansion}` in canonical JSON, plus `case_sensitive` and `source`
  notes. v1's rules become data and tool code: longest abbreviation first, whole-word
  matches, entries with ambiguous solutions left out of the table.
- **Building the table** from source lists (v1's XLS and text file) is its own input
  process. For the MVP the table is seeded from v1's already built `eindeutigeAbk.json`
  (a carry-over row, Q-80); a `build_abbreviation_table` tool from tabular sources follows.
- **Expanding** writes the expanded text plus a `source_map` from expanded spans to
  original code-point spans, so a hit, an annotation or a quote can always be traced to
  the original document version (FR-CORPUS-4). The corpus itself never changes.
- **Preprocessing identity:** the chain of tool versions and table version before
  embedding is part of every vector's identity (V-5), as v1's `<model>_<resolved>` name
  was, but exact.
- The same tool can be bundled in a skill, so an agent may expand a passage on request
  ([processes.md P-10](processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp)).

### V-4 · Embedding runs through the connector's routes

- `embed_units` declares `model_use = "embedding"`; its step names the requirement
  `embedding = true` ([capabilities.md](capabilities.md)); the host picks the route like a
  model for an agent step. Routes: an API-key route with an OpenAI-compatible
  `/embeddings` (OpenAI, KISSKI where offered, a local Ollama), discovered, not listed in
  code.
- The tool calls `embed(texts)`; the connector's loopback endpoint batches, forwards with
  the PC's key, records usage, and returns vectors. The tool never sees the key.
- **Model identity** = route kind, base URL host, the model ID the provider returned in
  its response, and the vector dimension. A provider that changes a model behind the same
  ID changes the vectors; the recorded hits stay what they were (V-6), and a rebuilt
  index gets a new digest only if the reported identity changed. This is the honest limit
  of API embeddings.
- **Per-unit cache** on the PC: key = SHA-256 of (model identity, preprocessing identity,
  unit text hash). A new corpus version re-embeds only changed units (the spirit of
  FR-CORPUS-3); a second Thread on the same PC embeds nothing.

### V-5 · Indexes are derived data on the host's PC

- **Manifest** (`dmw-vector-set/1`): model identity, preprocessing identity, dimension,
  the scope digest, and per unit its reference, text hash and vector position. This is
  v1's query-index schema 2 in DMW terms. The manifest digest is the index identity; it is
  recorded in the `turn_finished` of the `embed_units` run.
- **Bytes:** `derived/<digest>/vectors.f32` (little-endian float32, L2-normalised) and
  `manifest.json`, written atomically. Exact cosine search over `Float32Array` chunks.
- **Bounds:** `maximum_index_units` (default 50000, about 150 MB at 768 dimensions). Few-shot
  and term scopes are far below it. Corpus-wide similarity over RG's 160,000 regests needs
  an approximate index (for example usearch or sqlite-vec) behind a `VectorIndex` port in
  the SDK; it comes when a Workflow needs it (Q-84).
- **Where they live:** the host's PC (local-first, ADR-0018). The server keeps only the
  manifest in the log. Another host rebuilds from the manifest's inputs on a cache miss,
  cheaply thanks to the per-unit cache on their PC. A shared server store is Q-83.

| What | Where | Versioned by | Rebuildable |
|---|---|---|---|
| Abbreviation table | project content (Git) | item version | from its sources, by its input process |
| Expanded text | PC cache | digest of tool, table and unit versions | yes |
| Unit vectors | PC cache | model identity, preprocessing, text hash | yes, at the cost of embedding calls |
| Index (vector set) | PC cache; manifest in the log | manifest digest | yes |
| Query result | Thread log (`item_refs`) | the entry | not needed: it is the record |

### V-6 · Queries are recorded, so results are reproducible

- `vector_query` returns `item_refs` sorted by score, then reference (v1's tie rule).
  `exclude_same_unit` drops the query's own document, as v1 did.
- The result is the step's output in the log. A later step reads exactly those references,
  so a rerun of the later step uses the same examples even if an index is rebuilt
  differently (NFR-4). Rerunning the query is a new run with its own record.

### V-7 · Few-shot example selection (Q-69)

Answer proposed for Q-69: both a deterministic selector and a similarity tool, joined by
recorded references.

```mermaid
flowchart LR
  S[subject document] --> E1[expand_abbreviations]
  X[examples scope:<br/>accepted annotation sets<br/>or few_shot_example items] --> E2[expand_abbreviations]
  E1 --> Q[embed_units<br/>query]
  E2 --> V[embed_units<br/>candidates]
  Q & V --> VQ[vector_query k=5] --> R[item_refs] --> A[agent step:<br/>few_shot_examples@1 placeholder]
```

- The sub-workflow `select_few_shot_examples` (role `input`) exports `examples`
  (`item_refs`). The main step binds a placeholder with the new selector
  `few_shot_examples@1`, whose source is either an input of kind `item_refs`, or tags, or
  pinned items. It renders input and output of each example, with a reduction ladder for
  compaction (drop notes, then examples from the end).
- **Eligible examples** are those valid at the Thread's bound content version: accepted
  annotation sets of the bound label list (for annotation) or `few_shot_example` items
  (for modelling). v1's "closest guideline version" matching
  (`legacy/pipelines/NER/src/ner/scripts/data_loading.py`) is replaced by exact versions
  (Q-43: examples are bound to the ontology version).
- **Unit:** whole documents by default (v1's query-index chose whole-document vectors);
  `segments` with `aggregate = mean` reproduces v1 NER's sub-entry averaging if wanted.

### V-8 · Equivalence checks

- **Terms:** before proposing a new class or property, the agent (or a tool step) queries
  the bound ontology's terms with the proposed term's card text. `vector_query` and
  `lexical_match` over `{terms: …}`, merged by `merge_rankings`, give candidate
  equivalents with scores, as v1's merge review did with Jaro–Winkler alone. The report
  is an input of the proposing step or of the human review; a check kind in review comes
  later.
- **Documents:** the same tools over `{documents}` or `{segments}` scopes find
  near-duplicate regests across volumes; scope algebra limits the comparison to the
  documents in question.

## Interfaces

- Module B: selector `source_scope@1` (resolution), `few_shot_examples@1`,
  `ontology_terms@2` with term-card text rendering; artifact schema
  `dmw-abbreviation-table/1`.
- Connector: tool SDK primitives (`readUnits`, `embed`, `writeVectorSet`,
  `readVectorSet`, `topK`), the loopback embedding endpoint, the per-unit vector cache.
- Seed items: the five tools of V-2, the Workflow `select_few_shot_examples`, the
  abbreviation table artifact ([v1-workflow-as-processes.md](v1-workflow-as-processes.md)).

## Configuration

`[content] maximum_scope_units` (200000). Connector `[vector] maximum_index_units`
(50000), `embedding_batch_size` (64), `[cache] maximum_megabytes` (shared with P-15).

## Testing

Offline: scope resolution (each form, set algebra, ordering, digest stability, limits);
abbreviation expansion with source maps (longest first, whole words, maps back exactly);
the per-unit cache key; vector set write and read; top-k ties; an end-to-end few-shot
selection with a fake embedding route returning fixed vectors. Fictional texts only.

## Open points

Q-69 (proposed answer above), Q-80 (seed data), Q-83 (shared derived store), Q-84
(approximate index).
