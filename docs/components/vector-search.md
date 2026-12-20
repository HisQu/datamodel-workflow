# C-B5 · Vector search, few-shot selection and abbreviation expansion

Status: proposed, 2026-10-20; V-2 to V-5 revised 2026-10-20, awaiting Johannes; the
package side of V-2 to V-5 is built (see "As built (component)" in each), the
framework for in-app processes ("As built: the framework"), and local embedding tools and
`few_shot_examples@1` (built provisionally, "As built: local embedding tools") · Owners:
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
| `legacy/deps/Embedding/src/embedding/lemma_embedding.py` | SentenceTransformer per sub-entry (header + sub-entry), FAISS store named `<model>_<resolved>` | V-4: the same embedding model, through the package's `LocalSentenceTransformer` |
| `legacy/pipelines/NER/src/ner/scripts/example_retrieval.py` | mean of a regest's sub-entry vectors; a mini index of only the annotated examples; top N, skipping the query itself | V-6, V-7 |
| `legacy/deps/Embedding-query-index/src/embedding/{index_builder,index_provenance,document_index}.py` | whole-document vectors, a manifest with embedding model ID, checkpoint version, preprocessing identity, dimension and per-vector source mapping with text hashes; eligibility by exact text hash; ties by score then ID; atomic writes | V-5, V-6: the package's index, used as is |
| `legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_merge_review.py` | candidate matches between generated and existing ontology terms with a composite (Jaro–Winkler) similarity | V-8 |

## Decisions

**Corrected 2026-10-21 (C2/D4).** Johannes chose v1's embedding flow and the same
embedding model/package (Q-80 (a), (f)); he did not choose raw text plus BM25/RRF. The latter was
an agent's adoption of a research proposal, being reverted through
[library change sets](../demo/rg/v1-parity.md#corrective-library-plan-corrected-2026-10-21).
The dated as-built notes below retain that history. The current few-shot contract is
V-7 and [C2/D4](v1-workflow-as-processes.md#dense-retrieval-contract-c2d4-corrected-2026-10-21):
Embedding 0.5.1, v1 MPNet, abbreviation expansion, dense ranking only, accepted eligibility,
subject exclusion, recorded vector aggregation, top 3 and persistent package indexes.
`lexical_match` and `merge_rankings` are for D10/V-8 equivalent terms only.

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

As built (2026-10-20): the document and segment forms resolve in module B for batch runs
([workflows.md, As built: batch runs](workflows.md#as-built-batch-runs-fr-wf-5-aud-59-2026-10-20)).
The tool-input extension below adds the `items` and `terms` forms, selector
rendering and `maximum_scope_units`.

**As built: scoped tool inputs (v1 parity engine lane, 2026-10-20).** The implementation
brief authorizes this slice of V-1 without another design sign-off. `source_scope@1`
is a tool-input selector. For example, a Workflow step declares:

```json
{"inputs":{"corpus":{"source":"selector","selector":{"kind":"source_scope","version":1,"scope":{"corpus":"bound"}}}}}
```

The documents, metadata, segments-within, explicit segment references, union,
intersection and except forms resolve at the Thread's bound corpus version. Item scopes
select every matching few-shot example (all requested tags), with no 20-example display
cap, or text artifacts. Terms select by kind and bound ontology modules; text rendering
version 1 is `labels · definition · parents`. Unsupported item text fields fail
explicitly. `accepted: true` (kind `artifact`, no tags; as built 2 Nov, provisionally) is
the annotation pool: the `dmw-annotation-set/1` artifacts merged into `main` at the bound
content version that `content.examples` lets count (the set's label list must be the
version the content holds, and the cut-off applies), each unit the set's version with its
documents' raw text. A draft is never accepted. Among compatible versions of one source
(the same documents; for a few-shot example the document, and segment, of its `source`),
only the one last changed latest in the label history counts (R7, as built 2 Nov); an
example without a source is its own, and a library's example, with no label history here,
is kept (provisional). `content.examples` applies this for the frozen scope and the tagged
`few_shot_examples@1` source alike. Not built yet: retired terms for a set's labels.
The same rule, as one fit (`AnnotationSetFit`: fits, not accepted, another label list
version, before the cut-off, another document version, superseded by a newer set of the same
source), also serves a Run's annotations
input (#230, as built 1 Dec): `POST /projects/{project}/threads/annotation-sets` lists the
sets on the bound documents with their fit, a person picks one by its version, and before
the step runs `content.examples` reads its annotations in its place or refuses it with its fit.

Resolution retains one document body at a time and uses a disk-backed SQLite reference
set for ordering, deduplication and set algebra. New public corpus/item iterators walk
Git lazily, avoiding the existing paged listing APIs' whole-tree reference allocation.
The published immutable manifest holds
reference, kind, SHA-256 of UTF-8 text and byte count. Its digest covers these records in
reference order, both exact collection bindings and rendering version. The turn records
the original scope, digest, complete count and bindings in the input value; its ordinary
input digest and run digest cover that descriptor. Existing batch scope digests retain
their previous semantics. Advancing the corpus produces a new tool scope digest even
when most unit texts are unchanged.

Sketch comparison: (a) immutable digest-addressed manifests, reused across turns;
(b) separately sealed per-turn manifest chunks. Both bound memory and transport.
Shape (a) is the base: it avoids duplicating manifests on reruns and keeps the turn
record small. Shape (b)'s explicit turn-membership authorization is retained at the read
boundary. Inline JSON and re-resolving a live scope per page were rejected because they
respectively defeat bounded consumption and frozen membership.

Local departures: delivery resolution lives in `threads/frozen_scopes` using module B's
public reads, rather than extending B's existing in-memory batch resolver; this keeps
the batch contract and concurrent corpus change-set work intact. The scope-unit limit
is `[threads.tools] maximum_scope_units` (200000), rather than `[content]`. A unit is at
most 1 MiB of UTF-8 text; larger units fail before dispatch. Reads use bounded pages
(128 references, 4 MiB text responses), not one whole-corpus blob. The connector stages
verified local files and both SDKs expose repeatable unit iterators and the scope digest.
The form uses its existing JSON selector editor. See processes.md's scoped-input note
for authorization and cache bounds.

Open follow-ups: a module B streaming-resolution port can replace the delivery-local
resolver without changing the descriptor; annotation-set text needs its content model;
chunked oversized units and retention of historical manifests need policy. W2-2's run
memo, derived-data size bound and connection-wide read token remain separate work.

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

| Tool | Package function | Inputs → outputs | Embedding model use |
|---|---|---|---|
| `expand_abbreviations` | `embedding.resolve_abbreviations.resolve_text_with_abbreviations` | `text_units` → `text_units` with source maps (V-3) | none |
| `embed_units` | `embedding.index_builder.build_index` with `embedding.local_encoder.LocalSentenceTransformer` | `text_units`, parameters (batch size) → `derived` document index (V-5) | embedding, local |
| `vector_query` | `embedding.document_index.DocumentIndex` (`load`, `similar` over eligible text hashes) | query `text_units` (one or more), candidate index (`derived`), parameters (`k`, `minimum_score`, `exclude_same_unit`, `aggregate`: `mean` or `max` over query units) → `item_refs` with scores | none |
| `lexical_match` | none in the package; a small tool | query `text_units`, candidate `text_units`, `k` → `item_refs` (normalised Jaro–Winkler) | none |
| `merge_rankings` | none in the package; a small tool | several `item_refs`, weights → `item_refs` | none |

What the package lacks is added by pull request to `HisQu/Embedding`, not inside DMW
(V-3 lists the first three). New kinds of search are new tools or new Workflows of these,
never DMW code. The tools written earlier in the example seed's `upcoming/` folder
(`embed_units.py`, `vector_query.py`, calling FAISS and sentence-transformers directly; removed
after 6dcbba42a, EDGES-3) and `expand_abbreviations.mjs` are replaced ([carry-over CO-3](../carry-over/carry-over-matrix.md)).

**As built (component).** The package pin moves to branch `dev` of `HisQu/Embedding`,
commit `581d76294180452bab7be72ddaf920168abc6746`, version 0.4.0. `dev` merges `main`, the
query index ([#25](https://github.com/HisQu/Embedding/pull/25)) and
[#23](https://github.com/HisQu/Embedding/pull/23) (record: `docs/dev-branch.md` in the
package). It adds seven stacked pull requests, one per gap:
[#26](https://github.com/HisQu/Embedding/pull/26) no import-time MongoDBAPI or pandas,
[#27](https://github.com/HisQu/Embedding/pull/27) table as package data,
[#28](https://github.com/HisQu/Embedding/pull/28) source map,
[#29](https://github.com/HisQu/Embedding/pull/29) query by text or vector,
[#30](https://github.com/HisQu/Embedding/pull/30) incremental build and manifest,
[#31](https://github.com/HisQu/Embedding/pull/31) migration from v1 stores and
[#32](https://github.com/HisQu/Embedding/pull/32) a CLI for sandboxed tools. They are
merged into `dev`, not into `main`. The tools install the `encode` extra only:

```python
# /// script
# requires-python = ">=3.11"
# dependencies = ["embedding[encode] @ git+https://github.com/HisQu/Embedding@581d76294180452bab7be72ddaf920168abc6746"]
# ///
```

The repository is private, so the install needs Git access; the tool run needs none. The
tools call the package's Python API, or its CLI, which reads and writes files only
(package README, "Command line for sandboxed tools"):

| Tool | Call as built |
|---|---|
| `expand_abbreviations` | `embedding.abbreviations.expand_abbreviations(text, load_packaged_table())` → `expanded_text`, `source_map`, `applied`; record `table.identity` |
| `embed_units` | `embedding index update --index out/<name>.json --documents in/units.jsonl --model-cache <PC model cache> --model-revision <commit> --preprocessing-version <scope digest and tool versions> [--expand-abbreviations] --output out/build.json`, or `embedding.indexing.incremental.update_document_index` |
| `vector_query` | `embedding index query --index in/<name>.json (--text-file in/query.txt \| --vector-file in/vector.json \| --document <unit key>) --eligible in/eligible.jsonl --limit <k> [--exclude <unit key>] --output out/hits.json`, or `DocumentIndex.similar`, `.similar_to_vector`, `embedding.indexing.query.similar_to_text` |

`minimum_score` and `aggregate` over several query units are not in the package. The
tool applies them to the returned scores, or a later pull request adds them.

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

**As built (component).** The three pull requests are merged into the pinned `dev`
commit (V-2):

1. [#26](https://github.com/HisQu/Embedding/pull/26): importing the package,
   `resolve_abbreviations`, `embedding.abbreviations` or the index modules loads no
   MongoDBAPI, pandas, FAISS, torch or numpy; a test guards it. The MongoDB loaders need
   the new `mongo` extra.
2. [#27](https://github.com/HisQu/Embedding/pull/27): the table is package data,
   `embedding/abbreviations/data/eindeutigeAbk.json`, read with `importlib.resources`.
   `load_packaged_table().identity` is `rg-abbreviations`, version `1`, SHA-256
   `c9dbf88f92ee47729982ffeeee8ecfb8ca5bfc4fd4efc4448b0090f404ea6737` (canonical JSON, so
   line endings do not count). The artifact item's `source` names this identity and the
   package commit.
3. [#28](https://github.com/HisQu/Embedding/pull/28): `expand_abbreviations(text, table)`
   returns the expanded text, identical to v1's (checked against v1's code on 3,000
   generated texts). It also returns `source_map`, a partition of the expanded text into
   `copy`, `expansion` and `inserted` spans, each with its original code-point span, and
   `applied`, each replacement with its key and original span.
   `original_span(start, end)` maps a hit back. `resolve_text_with_abbreviations` is a
   thin wrapper.

`expand_abbreviations.mjs` can now be replaced; that is a seed-tool change, not yet made.

<a id="v-4--embedding-runs-through-the-connectors-routes"></a>

### V-4 · Embedding runs locally with v1's embedding model, through the package

*Revised 2026-10-20, awaiting Johannes.* Replaces API or Ollama embeddings through a
connector endpoint.

- **Embedding model:** the same as v1, `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (768 dimensions,
  L2-normalised), as `lemma_embedding.py` used it. It runs on the host's CPU through the
  package's `LocalSentenceTransformer`, which loads a local checkpoint only
  (`local_files_only`, no remote code, never downloads). The checkpoint is provisioned
  once per PC; the tool itself needs no network, which suits the Python tool runtime's
  socket ban.
- `embed_units` declares `model_use = "embedding"`, but needs no route and no key: no
  embedding call leaves the PC, and nothing is paid. If a Workflow ever wants API
  embeddings, they go through the GTA component (ADR-0020), not a connector endpoint.
- **Tool-code source:** the exact embedding model ID is declared in
  [`embed-units.py`](../../server/seed/library/items/tools/embed-units.py), line 24.
  The legacy store filename below is a historical name, not the embedding model ID.
- **Embedding model identity** = the package's `model_id` and `model_version` (the checkpoint's
  exact revision) plus the dimension. The identity is fixed by the checkpoint, so a
  rebuilt index has the same vectors.
- **Existing vectors carry over.** Same embedding model and same preprocessing (abbreviations
  expanded with the same table) give v1's vectors for the same text. v1's stores built by
  `lemma_embedding.py` (FAISS, per sub-entry, named `all-mpnet-base-v2_resolved`) stay
  readable through the package's legacy entry points. The package's new document index
  (V-5) refuses older index files and asks for a rebuild from exact sources, by design
  (package README, "Neutral whole-document indexes"); that rebuild is one CPU pass.
- **Per-unit cache** on the PC: key = SHA-256 of (embedding model identity, preprocessing identity,
  unit text hash). A new corpus version re-embeds only changed units (the spirit of
  FR-CORPUS-3); a second Thread on the same PC embeds nothing. `build_index` encodes every
  document it is given, so incremental building is a pull request to the package.

**As built (component).**

- **Embedding model provisioning:** `embedding model fetch --model-cache <folder>` (or
  `embedding.local_encoder.fetch_model`) downloads a checkpoint at the revision it is given.
  DMW's embedding tools name `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` at
  `4328cf26390c98c5e3c738b4460a05b95f4911f5` in their headers, the revision their index
  manifests record; the header is the pin, and the connector fetches exactly it on first use.
  At run time `resolve_cached_model(folder, model_id, revision)` finds the checkpoint
  without network. The CLI sets `HF_HUB_OFFLINE` and `TRANSFORMERS_OFFLINE`. A build and
  a text query ran with every socket connection refused.
- **Incremental building** ([#30](https://github.com/HisQu/Embedding/pull/30)):
  `update_document_index` embeds only documents whose key is new or whose text SHA-256
  changed, and keeps the other vectors byte for byte. An update without changes keeps
  the index revision. This is the per-unit cache within one index; a cache shared across
  indexes is still DMW's.
- **Carrying over v1 vectors** ([#31](https://github.com/HisQu/Embedding/pull/31)):
  `migrate_index` reads schema-1 index files (reused on matching embedding model and text hash) and
  v1 FAISS stores (the caller maps units to FAISS IDs). It re-embeds a sample of 16 and
  reuses stored vectors only if every sample has a cosine of at least 0.999; otherwise it
  re-embeds everything. v1's lemma stores hold one vector per sub-entry, so they carry
  over only where a unit is one sub-entry's text.
- **Measured** on this PC (AMD Ryzen 7 7800X3D, CPU only, batch 32), 1,000 fictional
  documents of 60 to 200 words: 4.9 s reusing a verified FAISS store, 199 s re-embedding
  all of them (about 0.2 s per document).

### V-5 · Indexes are derived data on the host's PC

*Revised 2026-10-20, awaiting Johannes.* Replaces DMW's own `dmw-vector-set/1` format.

- **Manifest and bytes:** the package's schema-2 document index
  (`embedding.document_index.write_index`): one canonical JSON file with embedding model ID, embedding model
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
| Unit vectors | PC cache | embedding model identity, preprocessing, text hash | yes, on the PC's CPU |
| Index | PC cache; revision in the log | the package's `index_revision` | yes |
| Query result | Thread log (`item_refs`) | the entry | not needed: it is the record |

**As built (component).**

- **Manifest** ([#30](https://github.com/HisQu/Embedding/pull/30)): every build or update
  writes `<index stem>.manifest.json` next to the unchanged schema-2 index. It holds
  `index_revision`, `model_id`, `model_version` (checkpoint commit), `dimension`,
  `preprocessing_version`, `abbreviation_table` (name, version, SHA-256), `package` (name,
  version, Git commit for Git installs) and `documents` (key → text SHA-256). The
  `embed_units` run records it in `turn_finished`. `preprocessing_version_for(base,
  table)` puts the table digest into the preprocessing version, so the index revision
  changes with the table. An update with another identity, or of an index without a
  manifest, is refused.
- **Query** ([#29](https://github.com/HisQu/Embedding/pull/29)): besides `similar` from
  an indexed document, `similar_to_vector` and `similar_to_text` rank against a new
  text's vector. The text is embedded with the index's embedding model, checked by embedding model ID and
  commit, so `embed_units` no longer needs to index the subject with the candidates.
  `eligible=None` means every indexed document. The CLI query reads the embedding model commit and
  abbreviation table from the manifest. Each hit carries document key, score, document
  ID, revision and text hash, with the index identity alongside.
- **Bounds:** `SearchBounds(max_results=100, max_candidates=10_000)` are defaults that
  each call can raise. Measured for 10,000 documents of 768 dimensions: 0.5 s per query,
  about 160 MB of JSON and 10 s to load. That still suits few-shot and term scopes, not
  the corpus (Q-84 unchanged).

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
  Q & V --> VQ[vector_query k=3] --> R[item_refs] --> A[agent step:<br/>few_shot_examples@1 placeholder]
```

- The sub-workflow `select_few_shot_examples` (role `input`) exports `examples`
  (`item_refs`). The main step binds a placeholder with the new selector
  `few_shot_examples@1`, whose source is either an input of kind `item_refs`, or tags, or
  pinned items. It renders input and output of each example, with a reduction ladder for
  compaction (drop notes, then examples from the end). A ranked or pinned reference may
  name a `few_shot_example` or an accepted `dmw-annotation-set/1` artifact (as built, 2 Nov):
  an annotation set renders as its raw entry, each segment after its path, and its
  annotations as `- [path] "quote" → label`, never expanded text (v1:
  `legacy/pipelines/NER/src/ner/scripts/prompt_creation.py:120-143`).
- **Eligible examples** are accepted results valid at the Thread's bound content version:
  accepted annotation sets of the bound label list (annotation), or accepted
  `few_shot_example` items with ontology output (modelling), passed as `--eligible`.
  Tags may narrow this set; they do not rank it. Drafts are never eligible. v1's
  "closest guideline version" matching
  (`legacy/pipelines/NER/src/ner/scripts/data_loading.py`) is replaced by exact versions
  (Q-43: examples are bound to the ontology version).
- **Retired terms** (Q-OS-5 d; accepted by Johannes, 2026-10-27): an example whose output
  uses a term the bound data model marks `owl:deprecated true` is not a candidate, on both paths
  that list examples (the frozen source scope, `threads/frozen_scopes/resolution.py`, and
  the tagged `few_shot_examples@1` source), through `ontology.retired_terms_in`.
- **Cut-off for old examples** (Q-OS-5 a–c; accepted by Johannes, 2026-10-27; built):
  v1 had a per-run minimum example version (`min_example_version`,
  `legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_contracts.py`). In v2 an
  example counts as renewed at the data model version where it last changed; the cut-off is named
  by a version label (ADR-0033) and is a project setting, by default none. **Design
  (approved 2026-10-27):** the cut-off names one
  labelled version of one of the project's ontology modules (for example "RG core 2.0.0"),
  in a field of the project's bindings artifact (`dmw-bindings/1`), empty by default; an
  example counts if its last change was committed at or after the merge of that labelled
  version; it is applied where the retired-terms rule is. **As built:** `example_cut_off` in
  `content/process/bindings.py`; both rules have one owner, `content.examples.eligible`
  (`content/services/project/example_eligibility.py`), which the frozen source scope and the
  tagged `few_shot_examples@1` source call; positions in history come from the label index
  (ADR-0033); an example a library holds is left to that library. *Follow-up:* if a project
  gets a whole-model release label, the same field may name that instead.
- **Corrected 2026-10-21, vector construction:** NER used means of expanded sub-entry
  vectors (`legacy/pipelines/NER/src/ner/scripts/example_retrieval.py:46–86`); OPA used
  `search_lemma` with the package's `selection_logic` and `rag_top_k = 3`
  (`legacy/pipelines/OPA/src/opa/nlp_ont_pipeline.py:489–505`). Preserve these dense
  paths through the package. Whole-document vectors remain an explicit configuration;
  record selection/aggregation in the index identity. First-128-token truncation without
  averaging is not the whole-document or sub-entry-mean path.
- Expand subject and candidates using the package table (`--expand-abbreviations`),
  with its digest recorded. Exclude all subject source identities (`--exclude`), including
  examples derived from those sources, even if their text/version differs. Use the full
  accepted pool; `few_shot_examples@1`'s 20-example display cap is not a retrieval bound.
  Return at most 3, or fewer if eligibility leaves fewer. Never backfill with the subject.
- Update/reuse the package index in the connector's persistent derived work folder where
  supported; immutable published revisions identify query inputs. A missing index or an
  incompatible embedding model/preprocessing identity can rebuild it; an unchanged query does not.
  Item tools adapt package interfaces; any missing aggregation or eligibility support is
  an explicit package/engine follow-up, not a silent replacement ranker.

### V-8 · Equivalence checks

- **Terms:** before proposing a new class or property, the agent (or a tool step) queries
  the bound ontology's terms with the proposed term's card text. `vector_query` and
  `lexical_match` over `{terms: …}`, merged by `merge_rankings`, give candidate
  equivalents with scores, as v1's merge review did with Jaro–Winkler alone. The report
  is an input of the proposing step or of the human review; a check kind in review comes
  later.
- **Documents:** dense `vector_query` over document/segment scopes can find similar
  regests across volumes. Corrected 2026-10-21: lexical fusion is specified for D10 term
  equivalence only; it is not part of C2/D4 few-shot or document selection.

## As built: the framework (MVP, 2026-10-20)

Johannes (2026-10-20): the process items (tools, steps, sub-Workflows, settings artifacts)
are authored inside DMW, proposed by an agent in a Thread and merged by a curator, not
written as seed files. This section is the framework they build on. The drafts once parked
in `server/seed/processes/upcoming/` were removed after 6dcbba42a (EDGES-3).

- **V-2, the package.** `HisQu/Embedding` commit
  `803a4617e3afebee08c1a5cc4f6edb46afae8177`, version 0.5.1: branch `dev` with
  [#37](https://github.com/HisQu/Embedding/pull/37) on top (a draft until merged into `dev`).
  New since the pin above:
  [#33](https://github.com/HisQu/Embedding/pull/33) a FAISS backend,
  [#34](https://github.com/HisQu/Embedding/pull/34) the default embedding model and `index migrate`,
  [#36](https://github.com/HisQu/Embedding/pull/36) version 0.5.0,
  [#37](https://github.com/HisQu/Embedding/pull/37) a model fetch of only the files the
  encoder reads, version 0.5.1. Tool environments install
  without Git credentials and from binary wheels only (security review H-2), so a tool
  pins `embedding[encode,faiss]==0.5.1` (with every other dependency `==` and
  `exclude-newer`) and the PC gets the wheel from the connector's `find_links` folder,
  built by `just tool-wheels`.
- **V-4, the embedding model.** The package's default is now
  `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`, the embedding model of v1's
  production index `paraphrase-multilingual-mpnet_resolved` (768 dimensions); fetched
  commit `4328cf26390c98c5e3c738b4460a05b95f4911f5`, about 1.1 GB: the configurations, the
  tokenizer and `model.safetensors`, not the repository's 11 GB of ONNX, OpenVINO and
  TensorFlow exports and second weights (#37). An embedding model evaluation runs
  in parallel and may recommend another. The embedding model is never code: a project binds it in a
  settings artifact (embedding model ID, revision, index name, expansion on or off and the table),
  so a curator changes it by change set. The connector fetches it into its embedding model
  folder once, on the first run that needs it, after the PC owner's consent
  ([connector.md](connector.md), local data); in a clone `just embedding-model-fetch [model]
  [revision]` does the same by hand. The run itself has no network.
  `--device auto` builds on a GPU when there is one.
- **V-5, indexes.** `embedding index build|update|query --backend faiss` writes the same
  manifest as the JSON index (embedding model ID and revision, preprocessing with the table digest,
  per document key, revision, text hash and spans, `index_revision`) beside `<stem>.faiss`,
  `<stem>.vectors.npy` and `<stem>.mapping.json`, whose digest is the revision and covers the
  vector bytes. Default `Flat` (exact, cosine on normalised vectors), any FAISS factory
  string allowed; updates stay incremental by document digest; queries run on the CPU with
  no candidate bound. `index migrate --v1-faiss-store … --legacy-ids …` imports v1 stores
  into either backend, reusing vectors only after a verified sample (v1's production store
  is 223,540 sub-entry vectors). The connector keeps derived data on the PC
  (`derived-data/entries/<digest>/`, read and write for every tool run; `work/<name>/` for a
  tool's state between runs) and embedding model files (`models/`, read only), named in
  `request.json` and reached through the SDKs' `derived_data(digest)`,
  `derived_work_folder(name)` and `model_folder()`
  ([connector.md](connector.md#as-built-derived-data-and-embedding-models-on-the-pc)). The cache has
  no size bound yet (W2-2). **A server-side shared index is planned for the full app**
  (Q-83); in the MVP each PC builds its own from the recorded inputs.
- **V-6, results.** `item_refs` entries may carry `refers_to` (`document`, `segment`, `item`,
  `term`), `label` and `snippet`. The Thread shows any ranking as a list, best first, with
  scores, snippets and links to the source page or item page; terms stay text. A turn
  records the `derived` value's digest and index revision, so its hits are reproducible.
- **V-7, sharing processes.** `dmw-seed-export --items with-dependencies:<Workflow>`
  writes a Workflow authored in a project, with every item it names, into a seed folder
  byte for byte, with `provenance.json` naming the change set, Thread and Workflow behind
  each version. That is how a few-shot or similarity Workflow made for one corpus becomes
  a seed for others.
- **The core stays generic.** `just check-core-boundary` (part of `just check`) fails if the
  server, connector or web app name FAISS, sentence-transformers, rapidfuzz, an embedding model or the
  abbreviation table, or import the package (`scripts/core_boundary.toml`).

## As built: local embedding tools and `few_shot_examples@1` (2026-10-20)

**Corrected 2026-10-21.** The attribution to Johannes in this build record was wrong.
The agent retained `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`, revision
`4328cf26390c98c5e3c738b4460a05b95f4911f5` (768 dimensions), but chose raw text without
expansion and lexical RRF (`k = 60`) from the agent-written
[embedding evaluation, Phase 2](../research/embedding-evaluation.md#phase-2). That proposal
did not override Q-80 (a)/(f). This hybrid is being reverted to the dense flow above;
the build remains historical evidence, not accepted retrieval behaviour. Local embedding
tools may run; API embeddings still require GTA (ADR-0020). Built provisionally, awaiting
acceptance of V-4 and V-7.

- **V-4, the gate.** An embedding tool names its embedding model in its header's `[model]` table
  (`location = "local"`, `id`, `revision`, `dimension`). Turn preparation and the
  connector's admission let it run: no inference endpoint, no key, no route,
  `provider_contact: none`. The embedding model identity is in the run
  (`tool_turn_requested.run.model`), in the run digest (the memo key) and in the run's
  runtime identity, which the server checks against the request
  ([processes.md, As built: local embedding tools](processes.md#as-built-local-embedding-tools-2026-10-20)).
  Where that exact checkpoint isn't in the connector's embedding model folder yet
  (`models--<owner>--<name>/snapshots/<revision>`), the run fetches it first, before the
  tool's time starts; a fetch that fails fails the run `tool_model_unavailable`, saying why
  (PK-2). A connector without `tool_model_provisioning/1` refuses the run instead. The tool reads the
  identity with the SDK's `model()` and loads that checkpoint from `model_folder()`. *Deviation from "As built: the framework" above:* the embedding model is fixed by
  the reviewed tool version, not bound through a settings artifact, so the server knows it
  before the run and the PC owner's consent covers it. A project changes its embedding model by a
  new tool version. Binding it through a typed settings artifact is a follow-up.
- **V-7, the selector** `few_shot_examples@1`
  (`server/src/dmw/threads/preparation/few_shot_examples.py`):
  `{kind, version: 1, examples, maximum_examples (1–20), include_notes}`. `examples` is one of:
  - `{source: "ranking", input: <slot>}`: an `item_refs` input of the agent step, such as
    a `vector_query` output, best first. Each `ref` must be a few-shot example version of the
    Thread's project content (else `resource_not_found`); the recorded version is read as it
    is, so a rerun shows the same examples (V-6); a reference ranked twice shows once. The
    placeholder records the ranking's entry. A definition check requires the slot to accept
    `item_refs` only, and refuses this source as a tool input.
  - `{source: "tags", tags: [...]}`: the examples of the project's own content at the bound
    version that carry **every** tag, in creation order (pinned libraries' examples are not
    listed yet).
  - `{source: "items", items: [ItemSelector]}`: these examples, in this order.
  As text, each example is a block in v1's format: `--- EXAMPLE n: <name> ---`,
  `[SOURCE TEXT]`, `[EXPECTED OUTPUT]` with the Turtle and, if `include_notes`, `[NOTES]`.
  Compaction drops the notes, then examples from the end, down to "(No examples.)". As a
  tool input (tags or items), it renders `text_units`, one unit per example with its
  `VersionRef` as `unit`, so a similarity tool can rank them.
- **Provisional defaults (Q-69, awaiting Johannes):** the block format above; tags match
  all given tags (the narrowest choice); at most 20 examples; a ranking gives no examples
  when its optional input is unbound, and fails the step when it is required.
- **Web app:** the step form decodes the selector and edits it as JSON, like
  `competency_questions`; a form of its own is a follow-up.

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
