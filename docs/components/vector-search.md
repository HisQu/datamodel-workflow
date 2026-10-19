# C-B5 · Vector search, few-shot selection and abbreviation expansion

Status: proposed, 2026-10-20; V-2 to V-5 revised 2026-10-20, awaiting Johannes · Owners:
module B (source scopes as selectors), the `embedding` package (`HisQu/Embedding`:
expansion, embedding, indexes), seed tool items (the search code that adapts it), the
connector (Python tool runtime, PC cache) · Part of [processes.md](processes.md)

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

Since the revision of 2026-10-20 the `embedding` package is used, not just cited
([carry-over CO-3](../carry-over/carry-over-matrix.md)). Its files below are on branch
`refactor/query-index`, commit `d283d9b`.

| v1 | What it did | Kept as |
|---|---|---|
| `legacy/deps/Embedding/src/embedding/resolve_abbreviations.py` | built `eindeutigeAbk.json` from `RGAbkVerz.xls` and `Dioc-Abkuerzungen.txt`, longest abbreviation first, dropped ambiguous (`?`) solutions, replaced whole words case-insensitively, re-inserted full stops | V-3: the package's table and function, called by a tool |
| `legacy/deps/Embedding/src/embedding/lemma_embedding.py` | SentenceTransformer per sub-entry (header + sub-entry), FAISS store named `<model>_<resolved>` | V-4: the same model, through the package's `LocalSentenceTransformer` |
| `legacy/pipelines/NER/src/ner/scripts/example_retrieval.py` | mean of a regest's sub-entry vectors; a mini index of only the annotated examples; top N, skipping the query itself | V-6, V-7 |
| `legacy/deps/Embedding-query-index/src/embedding/{index_builder,index_provenance,document_index}.py` | whole-document vectors, a manifest with model ID, checkpoint version, preprocessing identity, dimension and per-vector source mapping with text hashes; eligibility by exact text hash; ties by score then ID; atomic writes | V-5, V-6: the package's index, used as is |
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

*Revised 2026-10-20, awaiting Johannes.* The first version specified Node-only tools and
API or Ollama embeddings. That went against Q-80 (a) "just use the embedding flow from
before" and (f) "why we don't reuse what we have?", and against NFR-17 (draft) and V1-NG4.

Johannes wants vector searches that "can be coded up", so the search logic stays ordinary
tool items ([processes.md P-2](processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface)),
reviewed and versioned. The work itself is done by HisQu's own package, not rewritten:

- **The package:** `embedding` (`HisQu/Embedding`, version 0.3.0), pinned by commit. The
  pin is branch `refactor/query-index`, commit `d283d9b`, which contains `main` and adds
  the query index (read-only in `legacy/deps/Embedding-query-index`). Only the `encode`
  extra is installed; the `build` extra pulls MongoDBAPI, pandas and FAISS for v1's
  RG-in-Mongo flows, which DMW does not need.
- **The tools** are Python tools (`runtime = "python"`), run by the connector's Python tool
  runtime ([connector.md, As built](connector.md#as-built-the-python-tool-runtime-workspace-files-and-uploads)).
  Each declares the pinned package as its dependency and only adapts DMW's tool interface
  (frozen units in, `derived` or `item_refs` out) to the package's functions.
- **The connector** supplies only what every tool gets: read units, the run folder,
  derived data by digest and the PC cache. It has no embedding endpoint and no search code.

| Tool | Package function | Inputs → outputs | Model use |
|---|---|---|---|
| `expand_abbreviations` | `embedding.resolve_abbreviations.resolve_text_with_abbreviations` | `text_units` → `text_units` with source maps (V-3) | none |
| `embed_units` | `embedding.index_builder.build_index` with `embedding.local_encoder.LocalSentenceTransformer` | `text_units`, parameters (batch size) → `derived` document index (V-5) | embedding, local |
| `vector_query` | `embedding.document_index.DocumentIndex` (`load`, `similar` over eligible text hashes) | query `text_units` (one or more), candidate index (`derived`), parameters (`k`, `minimum_score`, `exclude_same_unit`, `aggregate`: `mean` or `max` over query units) → `item_refs` with scores | none |
| `lexical_match` | none in the package; a small tool | query `text_units`, candidate `text_units`, `k` → `item_refs` (normalised Jaro–Winkler) | none |
| `merge_rankings` | none in the package; a small tool | several `item_refs`, weights → `item_refs` | none |

What the package lacks is added by pull request to `HisQu/Embedding`, not inside DMW
(V-3 lists the first three). New kinds of search are new tools or new Workflows of these,
never DMW code. The tools written earlier in `server/seed/processes/upcoming/tools/`
(`embed_units.py`, `vector_query.py`, calling FAISS and sentence-transformers directly) and
`expand_abbreviations.mjs` are replaced ([carry-over CO-3](../carry-over/carry-over-matrix.md)).

### V-3 · Abbreviation expansion is a preceding tool step

*Revised 2026-10-20, awaiting Johannes.*

- **The table** is v1's real one: `eindeutigeAbk.json` in the `embedding` package
  (`src/data/meta/`), built by the package's `abk_finden` from `RGAbkVerz.xls` and
  `Dioc-Abkuerzungen.txt`, ambiguous (`?`) solutions left out. It enters DMW as an artifact
  item with schema `dmw-abbreviation-table/1` whose `source` names the package and pinned
  commit, so a Thread records exactly which table it used. The fictional register table
  of the seed project is a test fixture only; the RG demo uses the real table.
- **Building the table** stays the package's job (`abk_finden`). A new table version is a
  new package commit, imported as a new item version; DMW has no table builder of its own.
- **Expanding** calls the package's `resolve_text_with_abbreviations(text, table)`, which
  takes the table as an argument (so tests pass a fictional one). v1's rules stay the
  package's: whole-word, case-insensitive matches, full stops put back.
- **Pull requests to `HisQu/Embedding` needed first:**
  1. move the pure expansion into a module with no import-time MongoDBAPI or pandas
     (`resolve_abbreviations.py` imports both at the top today);
  2. ship `eindeutigeAbk.json` as package data (it sits outside the `embedding` package,
     so a normal install does not contain it);
  3. return a source map with the expanded text (below); the function returns text only.
  Until they are merged, the slice keeps `expand_abbreviations.mjs` with the same
  interface; it is then replaced.
- **The source map:** the tool writes the expanded text plus a `source_map` from expanded spans to
  original code-point spans, so a hit, an annotation or a quote can always be traced to
  the original document version (FR-CORPUS-4). The corpus itself never changes.
- **Preprocessing identity:** the chain of tool versions and table version before
  embedding is part of every vector's identity (V-5), as v1's `<model>_<resolved>` name
  was, but exact.
- The same tool can be bundled in a skill, so an agent may expand a passage on request
  ([processes.md P-10](processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp)).

<a id="v-4--embedding-runs-through-the-connectors-routes"></a>

### V-4 · Embedding runs locally with v1's model, through the package

*Revised 2026-10-20, awaiting Johannes.* Replaces API or Ollama embeddings through a
connector endpoint.

- **Model:** the same as v1, sentence-transformers `all-mpnet-base-v2` (768 dimensions,
  L2-normalised), as `lemma_embedding.py` used it. It runs on the host's CPU through the
  package's `LocalSentenceTransformer`, which loads a local checkpoint only
  (`local_files_only`, no remote code, never downloads). The checkpoint is provisioned
  once per PC; the tool itself needs no network, which suits the Python tool runtime's
  socket ban.
- `embed_units` declares `model_use = "embedding"`, but needs no route and no key: no
  embedding call leaves the PC, and nothing is paid. If a Workflow ever wants API
  embeddings, they go through the GTA component (ADR-0020), not a connector endpoint.
- **Model identity** = the package's `model_id` and `model_version` (the checkpoint's
  exact revision) plus the dimension. The identity is fixed by the checkpoint, so a
  rebuilt index has the same vectors.
- **Existing vectors carry over.** Same model and same preprocessing (abbreviations
  expanded with the same table) give v1's vectors for the same text. v1's stores built by
  `lemma_embedding.py` (FAISS, per sub-entry, named `all-mpnet-base-v2_resolved`) stay
  readable through the package's legacy entry points. The package's new document index
  (V-5) refuses older index files and asks for a rebuild from exact sources, by design
  (package README, "Neutral whole-document indexes"); that rebuild is one CPU pass.
- **Per-unit cache** on the PC: key = SHA-256 of (model identity, preprocessing identity,
  unit text hash). A new corpus version re-embeds only changed units (the spirit of
  FR-CORPUS-3); a second Thread on the same PC embeds nothing. `build_index` encodes every
  document it is given, so incremental building is a pull request to the package.

### V-5 · Indexes are derived data on the host's PC

*Revised 2026-10-20, awaiting Johannes.* Replaces DMW's own `dmw-vector-set/1` format.

- **Manifest and bytes:** the package's schema-2 document index
  (`embedding.document_index.write_index`): one canonical JSON file with model ID, model
  version, preprocessing version, dimension, the text hash per vector and an explicit
  mapping from each vector to its document key, revision and source spans. It is written
  atomically. Its `index_revision`, a digest of the exact contents, is the index
  identity, recorded in the `turn_finished` of the `embed_units` run. The DMW unit
  reference is the package's opaque document key; the scope digest goes into
  `preprocessing_version` with the expansion tool and table versions.
- **Query:** `DocumentIndex.similar` compares exact text hashes for eligibility (a changed
  text is never matched by a stale vector), skips the query document itself, and ranks
  by cosine, ties by score then key (v1's rule). The base package needs only the standard
  library to query. The query must be a document of the same index, so `embed_units`
  embeds the subject together with the candidates; querying with a new text's vector,
  and `aggregate` over several query units, are a pull request to the package.
- **Bounds:** at most 10,000 eligible documents and 100 results per query, and the JSON
  format suits few-shot and term scopes, not the corpus. Corpus-wide similarity over RG's
  160,000 regests needs FAISS (the package's `build` extra) or an approximate index
  (Q-84), added to the package by pull request when a Workflow needs it.
- **Where they live:** the host's PC (local-first, ADR-0018). The server keeps only the
  index revision and manifest fields in the log. Another host rebuilds from the inputs on
  a cache miss, cheaply thanks to the per-unit cache on their PC. A shared server store
  is Q-83.

| What | Where | Versioned by | Rebuildable |
|---|---|---|---|
| Abbreviation table | project content (Git), imported from the package | item version; source = package commit | from the package, by its `abk_finden` |
| Expanded text | PC cache | digest of tool, table and unit versions | yes |
| Unit vectors | PC cache | model identity, preprocessing, text hash | yes, on the PC's CPU |
| Index | PC cache; revision in the log | the package's `index_revision` | yes |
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
- Connector: the Python tool runtime, unit reads, derived data by digest and the per-unit
  vector cache. (Revised 2026-10-20: no `embed` primitive, loopback embedding endpoint or
  `topK` in the SDK; V-2.)
- The `embedding` package, pinned: `resolve_abbreviations`, `index_builder`,
  `local_encoder`, `document_index` (V-2 to V-5).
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
