> **Proposal of 13 Nov 2026, not yet accepted.** Its open decisions J-1 to J-4 are Johannes's. "The colleague" means the colleague who built v1's regest search.

# Retrieval: what limits it today, and what could serve better

Owner: DMW design sub-agent (Opus), 13 Nov 2026. Code at `.local/wt/sandbox-carrier` (tip `21c5d4a53`), paths
under `server/src/dmw/` unless written in full. **Measured** means a filed measurement; **cited** means
official documentation read on 13 Nov; **not verified** says so.

Johannes, 13 Nov 19:58 (verbatim): "The actual bottleneck might be the way collections are stored in mongo and
the. Mongodb api being too stiff / Also recommend alternatives, be creative, even if it gets more benefits even
other database systems like nrese maybe, if requirments colluld be cleanly scoped for any work ahead we could
throw at it for retrieval".

## 1. Evidence: how v2 stores what search reads

The premise needs one correction: documents, segments and vectors are **not** stored in MongoDB.

| What | Where | Evidence |
|---|---|---|
| Documents and their segment trees | Git corpus repositories, one blob per document version | `content/services/corpus/corpus_search.py:16-20`, `:259-289` (`read_document_version` per hit); `.local/search-bench/report.md` "Why SQLite exists beside MongoDB" |
| Search projection (default mode) | MongoDB `content_search_documents`: **one record per corpus and document blob**, with `segments` (array of each segment's own text), `segments_by_type`, `version_keys`, `item_id`, `document_key`; `content_search_versions` marks indexed versions. One index, `content_corpus_text`, for every corpus of every project | `content/search/mongo_corpus_search.py:45-73`, `:219-240` |
| Search projection (light mode) | One SQLite file per corpus: a row per document and per segment type, FTS5 | `content/search/sqlite_corpus_search.py:53-93` |
| Keys and titles | The same SQLite file, in both modes | `content/search/ports.py:9-11` |
| Annotations and statements attached to documents | Annotation sets in the project's repositories and results recorded by module D; **read whole on every search** | `content/services/corpus/document_attachments.py:93-102`, `:140-154` |
| Vectors | Not on the server. Derived index files on the host's PC, built by the `embedding` package | `docs/components/vector-search.md` V-5 (`:333-390`) |

## 2. Where MongoDB Search is too stiff for the inventory and the design

MongoDB Search is **not slow** on the queries it can express. On RG (72,070 documents, 224,679 segments,
32.5 MiB text), `$search` answered the 19 common probes at p95 7.49 ms, against SQLite's 722.95 ms before its
fix (**measured**, `.local/search-bench/report.md`, 27 Oct). The limits are in what the layout and the API can say.

| ID | Limit | Effect on S-items and the design | Status |
|---|---|---|---|
| ST-1 | AND within one array element can't be said over today's string array. Two ways out: one record per unit (repeats the head), or `embeddedDocuments` with `returnScope`, which returns, scores and counts each element as a result but needs `storedSource`, returns no root fields, reaches the head only through `hasRoot`/`hasAncestor`, and counts every element toward a 2.1-billion-object limit | regest search (design Shape A vs C) | **cited** ([embeddedDocument](https://www.mongodb.com/docs/atlas/atlas-search/embedded-document/), [returnScope](https://www.mongodb.com/docs/search/query/return-scope/)); Community `mongot` support for `returnScope` **not verified** |
| ST-2 | A phrase can't be fuzzy; `"a b"~1` becomes fuzzy words in any order. Fuzzy stops at two edits | S-3, S-5 | v1's finding (`DW:docs/onboarding_feedback.md:41-42`); v2 `query.py:9-10` |
| ST-3 | Attached data isn't in the index. Every search loads all of the project's attachments in Python (also unfiltered, to show them on hits); with a filter it builds a set of item IDs and sends it as one `in` clause, or as a `mustNot` list when the filter asks for documents with nothing attached | S-7, S-10; facets per unit (RS-6) | code: `document_attachments.py:140-154`; `mongo_corpus_search.py:120-126`, `:202-203`. v1 does the same (`MA:ontologies.py:983`, `:1189`). Cost at 160,000 annotated regests **not measured** |
| ST-4 | Facet counts for the current hits need the facet fields in the same index (`$searchMeta` facets); attachments aren't there, so v2 counts over the whole project | IM-DOCUMENTS "filter as capable as the colleague's" | code: `content/search/attached.py:284-318`; facet indexing rule **not verified** this round |
| ST-5 | Statements are not indexed at all: matched in memory per request | S-11 | code: `corpus_search.py:141-187` |
| ST-6 | DMW's kernel exposes `$search` with `$limit` only; no skip, cursor or highlight. Counting exists (`$searchMeta` total) | S-13 | code: `kernel/persistence/mongo.py:211-231`. `searchAfter` cursors **not verified** for Community mongot |
| ST-7 | Index updates are asynchronous. v2 indexes a version on its first search and polls inside that request until `mongot` sees it, up to 120 s | freshness, first search of a new version | code: `mongo_corpus_search.py:143-188`; `docs/components/content.md:961`. Insert to visible 489 ms **measured** |
| ST-8 | One index for every project: BM25 statistics of all projects' corpora shape each project's scores | score statistics (R-13b) | code: `mongo_corpus_search.py:16`; the attack class: OWL-RS `literature/wiki/research/R24 search statistics as a side channel.md` |
| ST-9 | `mongot` is a JVM: about 0.9 GiB resident without a limit; 212 to 452 MiB under the 1 GiB limit every stack sets | NFR-10, C-2, `native-low-memory` (an explicit override, ADR-0034 D3) | **measured** (`.local/search-bench/report.md`; `content.md:632-640`) |
| ST-10 | Hybrid ranking: `$rankFusion` combines `$search` and `$vectorSearch` pipelines from MongoDB 8.0 on; whether Community mongot 1.70.5 serves it is not stated. Vectors would first have to move from the PC into MongoDB | hybrid (R-11) | **cited** ([$rankFusion](https://www.mongodb.com/docs/manual/reference/operator/aggregation/rankfusion/)); Community support **not verified** |
| ST-11 | Licence: `mongod` and `mongot` Community are SSPL v1 | install and redistribution | **measured** in the bench's sources (`report.md`, "Search behaviour") |

**Verdict on Johannes's guess:** half right. The storage layout (one record per document, attachments outside
the index, one index for everyone) blocks hits below the document, facets and statement search; for units the API
offers duplicated records or nested records with `returnScope`, each with costs. The engine's own latency is
measured fast; its memory is measured high. The service around it (HTTP, reading every hit's document from Git,
loading all attachments per search, concurrent users) is **not measured**, so it may still be where the time goes.

## 3. Requirements any retrieval backend must meet

Each can be tested. Sizes from `docs/requirements.md` NFR-9 (`:314`), NFR-10 (`:315`), C-2 (`:341`) and the bench.

| ID | Requirement | Test |
|---|---|---|
| R-1 | **Scale:** RG now (72,070 documents, about 152,000 units, 32.5 MiB text); up to a million documents and about 3 million units later | Index both sizes (the second synthetic) |
| R-2 | **Latency:** first page with its total within 1 s at p95 at a million documents and a million results (NFR-9); at RG scale p95 under 100 ms for the bench's probes, fuzzy included | Bench probes, 20 runs × 3 trials |
| R-3 | **Memory:** the binding rule is NFR-10's whole-stack budget, measured, and C-2/`native-low-memory`, with ADR-0034 D3's accepted JVM exception for `mongot` standing until Johannes decides otherwise. **Proposed targets for comparing candidates** (not requirements): the engine's resident memory at RG scale under 150 MiB in the default mode and under 60 MiB in light mode, counted as the engine's own processes (or its in-process share) idle and under the bench load | RSS of the engine's processes, idle and under load |
| R-4 | **Light mode:** runs in the server process on a PC, no extra service | Start with `--light` |
| R-5 | **Offline install:** no network at install or run; pinned wheels or binaries for Windows and Linux | Install on a machine without network |
| R-6 | **Query semantics.** Mandatory in every engine: key lookup (S-1), words all required, `AND`, `OR` with its precedence (S-2), phrases within one segment (S-3), hit units (R-7). Optional, and then named in `SearchEngineDescription` and by the UI: fuzzy words (S-5; ADR-0034 lets light mode go without) and partial words (S-4) until Johannes and the colleague decide them | The shared suite, both engines; optional features tested where described |
| R-7 | **Hit units:** documents and any repeated segment type, with context fields; AND within the unit; phrase within one segment | design.md cases |
| R-8 | **Paging and totals:** offset to `maximum_search_offset`; exact total up to a limit, a lower bound above it | Page 1, 10, 50 of a common word |
| R-9 | **Filters and facets on attachments:** kinds, states, labels per segment (later per unit), label with value, model terms; counts for the current hits | Workload: RG scale with 160,000 annotated units and a fictional label set of 30 labels. Filters keeping 1 %, 10 % and 50 % of documents: p95 of a filtered search at most 1.5 × the unfiltered p95 plus 50 ms (proposed bound); facet counts equal a brute-force count over the same hits |
| R-10 | **Statements searchable** by index, not by a scan per request | 1 million statements |
| R-11 | **Hybrid ready:** the search takes a second ranked list of the same units (from wherever vectors live) and fuses it by rank under the same restriction; embeddings are still made on the PC (V-4). Whether the retrieval engine also stores and serves vectors is conditional on the embeddings design round | Fuse a given vector result list with the lexical list over the same restriction |
| R-12 | **Highlights** as spans that agree with what matched, fuzzy included | Span checks on fuzzy probes |
| R-13a | **Project boundaries for rows, counts and facets (mandatory):** no hit, total or facet count includes another project's corpora | Two projects sharing a rare word: each sees only its own hits and counts |
| R-13b | **Score statistics policy (proposed setting):** `global` (all corpora in one index, today's behaviour) or `per_project` (statistics from the searched project's corpora only); default `global` until Johannes decides, as NRESE chose for itself (R24) | Per mode: with `per_project`, adding a rare word to project B's corpus leaves project A's scores unchanged; with `global`, the change is documented |
| R-14 | **Freshness:** a version is indexed by the import workflow after its commit, not inside a user's search; a search of a version not yet ready answers with an explicit "indexing" state, never partial results; the index is derived from the repositories and rebuildable | Import RG; time from the import's commit to "ready" (proposed bound: 120 s, today's `search_ready_timeout_seconds`); a search during indexing returns the state |
| R-15 | **Replaceable:** behind `CorpusSearch`; the shared suite passes; nothing outside `content/search/` names the engine (NFR-12) | The suite; an import check |
| R-16 | **Open licence** acceptable to Johannes (SSPL is accepted today) | Licence list |

## 4. Alternatives

A design fact first, the most useful one: **corpus versions never change.** A version is a Git commit; its
documents are content-addressed blobs. A search index per version can be **written once at import and never
updated**, sharing unchanged blobs with the previous version. That removes ST-7 entirely and favours engines
with immutable index segments.

### ALT-1 · MongoDB Search with a new layout

Unit records (design Shape A) or nested segments with `returnScope` (Shape C); attachments copied into the records as `token` fields (kinds, states, label keys
by segment, model terms) so filters and facet counts run in `$searchMeta`; statements as their own records;
paging with `$skip` or cursors; the engine's `highlight`.

- **Unlocks:** R-7, R-8, R-9, R-10, R-12 in one engine; keeps the colleague's expertise and his mapping.
- **Costs:** the JVM stays (ST-9); every accepted annotation rewrites unit records (attachments change often,
  unlike text), then waits for `mongot`; per-project statistics need a collection and index per project.
- **Risks:** copies of attachment state in a second place (one owner per state: module D owns it, the index
  only mirrors it); Community `mongot` features lag Atlas (ST-10).
- **Port:** yes, nothing leaves `content/search/`.

### ALT-2 · SQLite FTS5 as the one engine

Unit rows beside document rows; fuzzy by expanding a fuzzy word into the index's own vocabulary (`fts5vocab`,
then the edit-distance check that `matching.py:193-219` already has) and OR-ing the terms; partial words by FTS5
prefix queries or a trigram table; attachments and statements as plain tables, so filters and facet counts are SQL
over the hits; vectors with the `sqlite-vec` extension if the embeddings round puts them on the server; fusion
exists (`rank_fusion.py`).

- **Unlocks:** one engine and one behaviour in both modes (no fuzzy refusal), about 40 MiB resident (**measured**,
  light adapter), no service, public-domain licence; write-once files per version fit the immutability fact.
- **Costs:** fuzzy expansion to build and tune (about 150 to 250 lines, estimated); one file per corpus means
  fused ranks, not one BM25, across corpora (ADR-0034 D4 already accepts this in light mode); a million documents
  not measured.
- **Risks:** fuzzy recall and cost on a large vocabulary (not measured); Johannes chose MongoDB as the default for
  the colleague (F31).
- **Port:** yes; it is already one of the two adapters.

### ALT-3 · Tantivy, embedded (Rust, MIT)

A Lucene-like library: BM25, phrases, fuzzy terms with a Levenshtein automaton (distance, transposition as one
edit, and a fuzzy-prefix form: **cited**, [FuzzyTermQuery](https://docs.rs/tantivy/latest/tantivy/query/struct.FuzzyTermQuery.html)),
fast fields for filters, facets, a snippet generator, immutable segments. From Python through `tantivy-py` (PyO3).

- **Unlocks:** MongoDB Search's query power without a JVM, in both modes; immutable segments match write-once
  version indexes; NFR-11 asks for performance-heavy parts in Rust through PyO3.
- **Costs:** a new dependency; one index writer at a time per index (builds go through one worker); filters and
  facets need attachments in the index (same copy question as ALT-1).
- **Risks:** `tantivy-py` documents `Query.fuzzy_term_query` (distance, transposition, prefix),
  `Query.phrase_query`, `Query.boolean_query`, `SnippetGenerator` with highlighted ranges and facet fields
  (**cited**, [API reference](https://tantivy-py.readthedocs.io/en/latest/api/tantivy/tantivy.html), read 13 Nov);
  it documents no facet-counting collector. How these behave in the version M-1 would pin, and Windows wheels,
  are **not tested**.
- **Port:** yes.

### ALT-4 · A small search server

Meilisearch (Rust; typo tolerance, facets, built-in hybrid with embedders), Typesense (C++; index in memory),
Manticore (C++; SQL, BM25). Elasticsearch, OpenSearch and Solr are out (JVM).

- **Unlocks:** facets, typo tolerance and hybrid ready-made.
- **Costs and risks:** another service in every stack; their query models differ from the colleague's syntax (for
  example Meilisearch ranks by its own rules, not BM25, and has no general OR between query words: from its
  documentation as known, **not verified** this round); Typesense's memory grows with the corpus.
- **Port:** yes, but semantics would differ by engine. **Not recommended.**

### ALT-5 · Vector-first stores

LanceDB (embedded, Rust, Apache-2.0; full-text, vectors and hybrid in one table), Qdrant (Rust server; dense and
sparse vectors, payload filters), `sqlite-vec` (an SQLite extension).

- **Unlocks:** R-11 with filters; LanceDB could hold units, vectors and filters in one embedded table.
- **Costs and risks:** today the server holds no vectors (C-B5 keeps them on the PC); where they live is the
  embeddings design round Johannes set for next week (13 Nov, answer 1). LanceDB's full-text features (fuzzy,
  phrases) **not verified**.
- **Port:** the hybrid step is a second ranked list fused by `rank_fusion.py`; any store fits.

### ALT-6 · NRESE

Johannes's RDF store in Rust (`C:/Users/Johannes/Documents/OWL-RS/README.md:190-191`,
`docs/ops/http-api.md:68-126`, tip `5009ce9bd`): BM25 full-text over every string literal with phrases, prefixes,
fuzzy words (`~`, `~1`) and stemming in 18 languages including German; relevance normalised to (0, 1]; vector
search through `SERVICE nrv:search`, exact or HNSW, filtered by the rest of the query; graph-level access control;
one binary, no JVM; indexes kept in `derived/` across restarts.

- **Unlocks:** text, statements, labels and vectors in **one query**: "units whose text says X, whose document has
  an accepted statement of class Y, nearest to this vector", with counts by `GROUP BY` (R-9, R-10, R-11); graph
  ACL gives project boundaries for rows (R-13), and NRESE has a per-reader statistics setting (R24).
- **Costs:** the corpus text copied into RDF (units as resources with literals); a second RDF store beside QLever
  unless one replaces the other (a separate decision); snippets or match spans are not offered in its HTTP
  documentation (DMW's locator would keep doing them); `OR` of word groups is a SPARQL `UNION`.
- **Risks:** a hobby project with one writer at a time (`README.md:20-22`); the text index is one index over all
  literals, built in memory at first search (its size at RG scale **not measured**); DMW would depend on a project
  whose owner is also DMW's.
- **Port:** yes for corpus text; for statements it would be a second port (module D's retrieval), which is the
  better fit.

### ALT-7 · Split by job (the creative one)

Stop asking one engine to do everything. **Text** in write-once per-version index files from an embedded engine
(ALT-2 or ALT-3), built at import; **statements and attachments** where module D keeps its graph, queried as RDF
(NRESE or the existing QLever) and handed to the text search as a restriction or a second ranked list;
**vectors** wherever the embeddings round puts them. The service fuses ranked lists (RRF exists) and applies
restrictions. Each store does the job it is good at; the port keeps each swappable.

## 5. Ranked recommendation

1. **Build regest search on today's engines first** (design RS-0 to RS-3, Shape A). It needs no engine change,
   and every later choice keeps the same port and suite.
2. **Then screen with M-1** (below), and build a full adapter only for an engine that passes the screen. If a
   native embedded engine then passes the shared suite and R-2, R-3's targets and R-8 at a million documents,
   propose to Johannes and the colleague **one native engine for both modes, write-once per version (ALT-7's text
   part), with Tantivy first and SQLite FTS5 second**, retiring `mongot` (about 0.9 GiB unlimited) by amending
   ADR-0034. Until then MongoDB Search stays the default, as he chose, and engine changes stay the colleague's.
3. **ALT-1 is the fallback** if neither native engine meets them: keeps the colleague's MongoDB mapping and the JVM.
4. **NRESE for statements and attachments** (R-9, R-10), as a bounded spike once module D's statements are
   queryable as RDF; not as the corpus text engine now.
5. **Vectors** follow the embeddings design round; the search side only needs a second ranked list.
6. **Not recommended:** search servers (ALT-4).

## 6. The first measurement: M-1

**One fleet job, one to two hours** (estimate), reusing `.local/search-bench/` (`prepare.py`, `queries.json`, the
published RG edition its brief authorised; nothing from the live server):

- Index RG as documents **and** as units with head context in (a) MongoDB Search, unit records and, if Community
  `mongot` accepts it, nested segments with `returnScope`; (b) SQLite FTS5, unit rows with vocabulary-expanded
  fuzzy; (c) Tantivy through `tantivy-py`.
- Probes: the bench's 19 common probes; fuzzy `~1`, `~2`; a pair AND (one word in the head, one in the
  subentry); a phrase; a restriction of 1 %, 10 % and 50 % of the documents; the total for each; pages 1, 10
  and 50 of a common word.
- Record p50 and p95, build time, index size, idle and loaded RSS; repeat on a fourteenfold synthetic copy
  (about a million documents, about 2.1 million units) for NFR-9's size.
- Ranking: a judged set of about 30 queries with expected pairs, written with the colleague or the historians, to see
  whether head repetition and the context weight order pairs as intended.
- **It screens, it doesn't settle:** it measures the engines alone, not DMW's service (HTTP, Git reads, attached
  data), and the full semantics suite needs an adapter. It decides which engines get an adapter and whether
  the MongoDB layout should be A or C; the settling run is the shared suite plus this bench through
  `GET /projects/{p}/search` (RF-7's script) on the chosen adapter.

## Not verified

- How `tantivy-py`'s documented fuzzy queries, snippets and facets behave, and its Windows wheels.
- `$rankFusion`, `returnScope` and `searchAfter` on Community `mongot` 1.70.5.
- MongoDB Search facet indexing rules for ST-4 (from memory of the docs, not read this round).
- Meilisearch's and LanceDB's query features (ALT-4, ALT-5).
- The cost of reading all attachments per search at RG scale (ST-3), and NRESE's text-index size at RG scale.
