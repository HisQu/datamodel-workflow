# The search guide: DMW's one search, read as a contributor

Module B's one search over corpus versions: its syntax, its two engines, its ranking and how to
run and measure it. The decisions are [content.md D-16](content.md#d-16--corpus-search-m3) and
[ADR-0034](../adr/0034-one-search-mongodb-search-by-default.md); this page says how they are built.
Paths are under `server/src/dmw/` or `frontend/src/` unless written in full.

D-16 records that tuning, prefix syntax, highlighting by the engine and vector search wait for
the colleague who built v1's regest search. The search language (its parser and its
search-field commands) and its MongoDB mapping came over from v1 as they were (CO-12) and live
here: `content/search/query_language/` and `content/search/mongo_convert_query.py`. SG-7 says how to
work on them. The design round of 13 Nov 2026 for regest search, a proposal awaiting
Johannes's decisions J-1 to J-4, is in [docs/proposals/regest-search/](../proposals/regest-search/):
[the v1 inventory](../proposals/regest-search/inventory.md),
[the audit this guide answers](../proposals/regest-search/v2-search-audit.md),
[the design](../proposals/regest-search/design.md) and
[the storage alternatives](../proposals/regest-search/storage-alternatives.md).

## SG-1 · Where each part lives

| Part | File | What it does |
|---|---|---|
| Search field | `features/search/query/SearchQueryField.tsx` | The field, its syntax help and Enter |
| The view | `features/search/corpus/CorpusSearch.tsx` | Rows, filters, corpus choice, "Show more" |
| State and request | `features/search/corpus/useCorpusSearch.ts` | Query, scope, filters, the request, Enter's wait for the answer |
| Client | `api/content/searchApi.ts` (`searchCorpora`) | `GET /api/projects/{project}/search` and its decoding |
| Route | `api/routes/content/content_reads.py` (`search_corpora`) | Permission, the versions searched, `SearchTarget` |
| Operation | `content/services/corpus/corpus_search.py` (`CorpusSearchService.search`) | The three strategies, their merge and the page |
| The request | `content/services/corpus/corpus_search_request.py` | The page, the hit unit and the scoring, checked first |
| Hit reading | `content/services/corpus/corpus_search_hits.py` (`read_hit`) | Each hit read from its document: segment, snippet, a unit's context |
| The search language | `content/search/query_language/` | The query parser and the command grammar, engine-neutral (import contract `search-language-stands-alone`) |
| Syntax | `content/search/query.py` | The typed query DMW reads from the parser's tree |
| Search-field commands | `content/search/commands.py` | What `/type:`, `/scoring:`, `/search_ontology`, `/header_label:`, `/subentry_label:` and `/clear` mean here |
| Engine port | `content/search/ports.py` (`CorpusSearch`) | What an engine takes and returns |
| MongoDB Search, what it is asked | `content/search/mongo_query.py`, `mongo_convert_query.py` | Index definition and analyzers; v1's mapping (`mongo_convert_query.py`) on DMW's fields, in the version and attached-data filters |
| MongoDB Search, the adapter | `content/search/mongo_corpus_search.py` | The projection kept current; the search run |
| Preparing ahead | `content/services/corpus/version_preparation.py` (`SearchPreparation`) | Each corpus version made searchable in the background (SG-8) |
| Light mode, what it is asked | `content/search/sqlite_query.py` | The FTS5 `MATCH` expression |
| Light mode, the adapter | `content/search/sqlite_corpus_search.py` | One FTS5 file per corpus; the search run |
| Indexed texts | `content/search/segment_texts.py` (`indexed_texts`, `indexed_units`) | What both engines store per document and per hit unit (SG-9) |
| Ranking | `content/search/ranking.py` | Fusion, keys first, statements by matched terms |
| Hit locator | `content/search/matching.py` (`locate_hit`, `locate_unit`) | The segment and snippet shown, matches as character spans |
| Statements | `content/search/statement_search.py` | Which documents' statements say the words (F141) |
| Attached-data filter | `content/search/attached.py` | Which documents a filter leaves |
| Snippet display | `features/search/query/HighlightedSnippet.tsx` | Marks the spans the server names; the text's own brackets stay text |

The agents' `search_corpus` tool (`api/mcp/tools/corpus.py`) calls the same operation. The
package's front page, `content/search/__init__.py`, lists the same files.

## SG-2 · The normal path

```mermaid
flowchart LR
  F["SearchQueryField"] --> H["useCorpusSearch<br/>after a typing pause"]
  H --> A["searchCorpora<br/>searchApi.ts"]
  A --> R["GET /api/projects/{p}/search<br/>content_reads.py"]
  R --> S["CorpusSearchService.search"]
  S --> K["_by_key<br/>entry index"]
  S --> T["_in_text<br/>CorpusSearch port"]
  S --> St["_in_statements<br/>statement_search.py"]
  T --> M["MongoCorpusSearch<br/>mongo_query.py"]
  T --> Q["SqliteCorpusSearch<br/>sqlite_query.py"]
  K --> G["keys_first<br/>ranking.py"]
  T --> G
  St --> G
  G -- "key and text hits" --> L["locate_hit<br/>matching.py"]
  L --> V["HighlightedSnippet"]
```

1. The field's text is searched after a typing pause. Where results open, a key or reference
   with a version or segment is looked up first and shown as the one result (F135).
2. The route checks the project, resolves the corpora to exact versions and calls the
   operation with `SearchTarget.TEXT` or `SearchTarget.STATEMENTS` (`search_in`).
3. The operation refuses a query that is too long and reads its search-field commands with
   the command grammar (`commands.py`): `/clear` alone searches nothing and answers `cleared`, so the
   screen clears its settings; the others add to the request's settings, every one required,
   and a contradiction is refused. v1's header and subentry are the leading and the repeated
   child of each corpus's document split rule. It parses the words left (a query that is no
   syntax may still be a key, `Letter~1`; a key is the whole text typed, commands included,
   `folder/clear`), applies the attached-data filter, then runs
   `_by_key` and either `_in_text` or `_in_statements`, and merges them (SG-3). Labels
   named without words list the documents they leave, each corpus's in key order
   (`_labelled`).
   A label with a value (`/header_label:[person=Ada]`) follows v1's two stages
   (`LabelNamed.found_in`): some text marked in that place holds the value as whole words,
   folded (v1's indexed phrase), and a text that label marks there holds it as a case-blind
   substring (v1's regular expression); v1's docs say exact, its code is followed. If the
   corpora searched split their entries differently, a label command is refused.
   The filter's own labels may name where they lie (`head:<list>#<key>`), whatever the
   search is limited to: v1's header and subentry lists side by side (`AttachedWith.placed`).
   The result carries `total`, how many documents match beyond the page (v1's total): the
   engine's count (`CorpusSearch.count`), the entry index's for labels alone, a document found
   by key counted once.
   Before the words are matched in text, the engine says whether every version is prepared
   (`CorpusSearch.unprepared`); if one is not, the result says `index: "preparing"`, lists
   only key matches, and the version is prepared in the background (SG-8). The search never
   waits for an index.
4. Each key or text hit's document is read once to locate its segment and snippet (R-5). A
   statement hit's snippet is its best statement (`text_snippet`); no document is read.

## SG-3 · The ranking order

`content/search/ranking.py` holds the rules the search owns; this list is the order a result
follows.

1. **R-1 · The engine's BM25** orders the documents whose text matches.
   - MongoDB Search: Lucene BM25 over `segments` (or `segments_by_type.<type>` with a segment
     type). Words are folded by the standard tokenizer with lower case and ASCII folding
     (`mongo_query.SEARCH_INDEX_DEFINITION`). Each text is indexed twice, as v1's mapping
     reads it: the field by the starts of its words (up to `PARTIAL_WORD_LONGEST` letters),
     for a bare word as `text`; its `exact` form by whole words, for phrases and fuzzy words.
     One index serves every corpus of the
     installation, so all projects' texts shape the term statistics.
   - Light mode: FTS5's `bm25` rank over one row per document (`document_texts`) or per
     document and segment type (`typed_texts`, one table for all types, filtered by type). The
     tokenizer is `unicode61 remove_diacritics 2`. A hit's score is the negated rank.
   - With `scoring=constant` (v1's choice; BM25 stays the default, built provisionally),
     MongoDB gives each matching term a score of 1 (the mapping's `scoring_option`); light mode lets
     BM25 pick the page, then scores every hit 1. Equal scores keep the engine's order, as
     in v1.
2. **R-2 · Several corpora in light mode** are searched each in its own file and merged by
   reciprocal rank, `1 / (60 + rank)` summed (`fuse_by_reciprocal_rank`): each corpus's first
   before any corpus's second. Scores then are fusion scores. One corpus keeps its BM25 scores.
   MongoDB Search ranks all corpora in one query, so it needs no fusion.
3. **R-3 · A key first.** The documents whose key the whole query is, in full or in a short
   form the corpus declares, come first (`keys_first`, score 0, `by_key`), then the strategy's
   hits without them again: the engine is asked with those documents left out, so its pages
   and its count need no correction. A page is `offset` and `limit` over that sequence, as deep
   as `content.maximum_listed_items`. With a hit unit (SG-9) a key still finds its document,
   as a document hit, and its units stay hits.
4. **R-4 · Statements by matched terms.** A search in statements scores each document by the
   distinct terms its best statement holds, most first, then by key (`most_matched_first`).
   `segment_type` is not used there.
5. **R-5 · The segment shown** for a text hit is the one holding most distinct terms over all
   its pieces, the first on a tie; its snippet is cut around the piece holding most
   (`matching.locate_hit`). It names the segment; it does not reorder hits.
6. **R-6 · A unit's own text first.** A unit hit matches in its own text or its context; a
   match in its own text scores higher than one only in the context, a preference, not a
   strict order (term frequency and length still count). MongoDB Search scores the query
   on the unit's own text again (`compound.should`); light mode weighs its two columns 1 and
   0.5 (`_UNIT_WEIGHTS`). Built provisionally, to be measured with judged probes.

**How Boolean queries and filters change scores.**

- Words in one alternative are all required (`compound.must` in MongoDB, `AND` in FTS5); each
  matching term adds to the score.
- `OR` alternatives are `compound.should` with one match required in MongoDB, `OR` in FTS5. A
  document matching several alternatives scores higher in both engines.
- A phrase stays within one segment: one array element in MongoDB, between boundary tokens in
  FTS5 (`sqlite_corpus_search._SEGMENT_BOUNDARY`). AND spans the whole document.
- Fuzzy words (`word~1`, `word~2`) are `text` with `fuzzy.maxEdits` in MongoDB only.
- The version scope and the attached-data filter never score: MongoDB puts them in
  `compound.filter` and `mustNot`, light mode in SQL conditions. A filter only removes hits.

## SG-4 · Light mode's differences

- No fuzzy words: the operation refuses them with `invalid_value` naming the feature before
  any engine runs; the web app says so ahead of time (`SearchFeature.FUZZY`).
- Folding differs in detail: FTS5 removes diacritics, MongoDB's ASCII folding maps more
  characters. A word may match in one engine and not the other at the edges.
- Several corpora are fused by rank (R-2), not ranked together.
- Constant scores: MongoDB counts each matching term, so a document matching two `OR`
  alternatives scores 2; FTS5 can't count terms, so every light-mode hit scores 1.
- Partial words: FTS5's prefix query has no longest start, where MongoDB's index holds starts
  up to `PARTIAL_WORD_LONGEST` letters. A bare word of several pieces (`St.-Victor`) matches
  any piece's start in both engines, as MongoDB's `text` does.
- Entry keys and titles (`sqlite_entry_index.py`) are SQLite in both modes.

## SG-5 · Run its tests

From `server/`:

- **Pure, no Docker, seconds:** the language's own cases (`tests/content/search/query_language/`),
  the MongoDB mapping's through the adapter (two cases in `test_mongo_query.py`; the mapping has
  no test file of its own at present), what DMW reads from the parser's tree
  (`tests/content/search/test_search_query.py`),
  what each engine is asked
  (`test_mongo_query.py`, `test_sqlite_query.py`), the ranking rules (`test_ranking.py`) and the
  indexed texts (`test_segment_texts.py`):
  `uv run pytest tests/content/search/test_search_query.py tests/content/search/test_mongo_query.py tests/content/search/test_sqlite_query.py tests/content/search/test_ranking.py`.
- **What a search must find:** `tests/content/search/search_behaviour_cases.toml` states v1's
  search meaning as cases (a fictional corpus, a query, the hits), which
  `test_search_behaviour.py` runs on both engines. A case an engine does not mean yet is
  marked `red` for it, with why; the run fails once it passes, so the table moves with the
  engines. The file is plain data, so another engine's owner can run the same cases.
- **Both engines, one suite:** `tests/content/search/` runs each case on light mode and on
  MongoDB Search (`conftest.py`, fixture `search_module`). Without `DMW_TEST_MONGO_URL` the
  MongoDB cases skip and light mode still runs: `uv run pytest tests/content/search`.
- **With MongoDB Search** (Docker): from the repository root,
  `python scripts/mongo_search.py run --owner <you> search-tests uv run --directory server pytest tests/content/search`
  starts a disposable `mongod` and `mongot`, runs the tests with `DMW_TEST_MONGO_URL` set and
  removes them on every exit. On a shared machine this belongs in a fleet job
  (`just gate --tests tests/content/search`).
- **Web app**, from the repository root: `npm --prefix frontend run test -- src/features/search`.

A changed engine mapping changes the expectations in `test_mongo_query.py` or
`test_sqlite_query.py` first; the both-engine suite then shows whether the hits still agree.

## SG-7 · Working on the search

The search language and its MongoDB mapping came over from v1 as they were (CO-12) and are
maintained here, in module B's search. The language says what a query and its commands mean,
before any engine runs them; each engine's adapter translates them; DMW's operation binds them
to corpora, filters and ranking. The behaviour cases say what every engine must find.

**From a fresh clone to a changed behaviour with a passing test:**

1. Get the code and the server's packages:
   `git clone --branch v2 https://github.com/HisQu/datamodel-workflow.git dmw-v2`, then
   `cd dmw-v2/server` and `uv sync`.
2. Run the language's own tests and the mapping's cases (seconds, no database):
   `uv run pytest tests/content/search/query_language tests/content/search/test_mongo_query.py`.
   The MongoDB mapping has no test file of its own at present: its own tests were removed on
   7 Dec (`c535122d8`). Two cases in `test_mongo_query.py` check what it sends for partial
   words and for constant scoring, and the behaviour cases run it on MongoDB Search.
3. Change the language or the mapping: `src/dmw/content/search/query_language/` with
   `tests/content/search/query_language/`, or `src/dmw/content/search/mongo_convert_query.py`
   with a case in `tests/content/search/test_mongo_query.py`. Run step 2 again.
4. Say what the search must now find: add a case to
   `tests/content/search/search_behaviour_cases.toml` (a query and its hits over the fictional
   corpus at its top; `red` for an engine that can't mean it yet, with why). When a case starts
   holding, remove that engine from `red`; when `red` is empty, remove `red` and `red_because`.
   A red case passes while the gap exists and fails once the engine means it, so a fixed gap
   cannot stay marked. Run every search test on light mode, in seconds:
   `uv run pytest tests/content/search`.
5. Check the server's rules, in seconds to a minute: `uv run ruff check src tests`,
   `uv run mypy`, `uv run lint-imports`.
6. Commit. The gate runs the same cases on MongoDB Search, with the rest of the server's
   tests, as a fleet job (`just gate`, SG-5). With Docker, the MongoDB cases also run on one's
   own machine, from the repository root:
   `python scripts/mongo_search.py run --owner <you> search-tests uv run --directory server pytest tests/content/search`.

**What changes where:**

| Changed freely, with its tests | DMW's, changed with DMW's review |
|---|---|
| `query_language/regest_search_parser.py`: the query grammar | `query.py`, `commands.py`: what DMW reads from the tree and the commands |
| `query_language/search_query_directives.py`: the command grammar | `mongo_query.py`: DMW's index, fields and filters around the mapping |
| `mongo_convert_query.py`: the tree as a MongoDB Search operator | `sqlite_query.py`, the adapters, `ranking.py`, `attached.py` |
| `search_behaviour_cases.toml`: new cases and `red` marks | the operation, the API and the web app |

The language imports nothing of DMW and no engine, and only the MongoDB adapter uses the
mapping (import contracts `search-language-stands-alone` and `mongo-mapping-only-for-mongodb`),
so `uv run lint-imports` refuses a change that would tie them together. The carried files keep
their author's style; ruff and strict mypy leave them out (`server/pyproject.toml`).

**A ready first task: C-11.** An unknown `/type:` value is read as `all` today. It should be
refused with a plain message, and the type words (`raw`, `annotated`, `ontology`) should come in
as a parameter rather than a constant. The case is in the table, red on both engines; it turns
green with the change in `query_language/search_query_directives.py`. An unknown `/scoring:` value is
read as `constant` the same way. The test beside it checks `/type:` and `/scoring:` together
today; replace the unknown-type expectation and keep the unknown-scoring one. Beside it, two
input rules DMW still applies on top of the
parser (`query.py`, `_term`) could move into the language: a fuzzy word with no edits
(`word~0`) is the whole word, and an empty phrase or fuzzy word (`""`, `~2`) is no term.

**Worked example: partial words** (`fried` finds `Friedrich`). (1) The mapping sends a bare
word as `text` on the field itself and phrases and fuzzy words to its `exact` form
(`test_mongo_query.py`, `test_his_mapping_reads_bare_words_as_word_starts_and_the_rest_as_whole_words`). (2) Cases W-1 and W-4 say `fried` finds the entries whose
words start so, and that partial and exact words combine. (3) DMW's share: `query.py` reads the
bare word as `PartialWord`; `mongo_query.py`'s index gives each text an edge-gram analyzer
(`PARTIAL_WORD_LONGEST`) and an `exact` form; `sqlite_query.py` writes it as a quoted FTS5
prefix; `matching.py` marks it in the snippet.

```mermaid
flowchart TB
  subgraph lang["The search language, query_language/: engine-neutral"]
    P["regest_search_parser.py"]
    Cmd["search_query_directives.py"]
  end
  subgraph dmw["DMW's search, module B"]
    Q["query.py"] --> P
    C["commands.py"] --> Cmd
    Op["corpus_search.py<br/>the operation"] --> Q & C
    Op --> At["attached.py<br/>filters"]
    Op --> Port["ports.py<br/>CorpusSearch"]
    Port --> Mongo["mongo_query.py<br/>MongoDB adapter"] --> Map["mongo_convert_query.py<br/>the MongoDB mapping"]
    Port --> Lite["sqlite_query.py<br/>light mode"]
  end
  API["API route and agents' tool"] --> Op
  Web["web app search"] --> API
  Cases["search_behaviour_cases.toml"] -. "runs on" .-> Mongo & Lite
```

## SG-9 · Hits below the document (#218)

A hit is a whole document by default. With `unit` (a kind of segment a corpus's rules repeat,
its `unit_types`, such as a register's `subentry`), each hit is one such segment, with the
segment that leads its siblings (the `head`) as its context: "Paaren aus Head + Subentry X"
(#167). The rule has one home, `Segment.units` in module B: the search serves each hit's unit
and context, and a document read serves each unit's `context`, which a Run started on that
segment reads with it (#104). The web app shows what it gets and keeps no copy of the rule.

- **Matching:** an alternative's every term holds in the unit or its context; a phrase stays
  in one segment; words in two sibling units are no unit hit (behaviour cases U-1 to U-7).
- **Identity:** corpus version, document version and the unit's segment path, through fusion
  (R-2), the API (`unit`) and the web app's rows and links.
- **Index:** both engines keep one record per unit beside each document's
  (`segment_texts.indexed_units`): MongoDB Search a record with `unit_type`, `segments` and
  `context` in the same collection and index, light mode a row in `unit_texts`. Derived data:
  a projection format (`mongo_query.PROJECTION_FORMAT`) or schema version (`_SCHEMA_VERSION`)
  newer than a prepared version's makes it unprepared, and SG-8 prepares it again in the
  background. A search reads records of today's format only.
- **Labels:** a label the filter names, as a facet or a command, counts for a unit only where
  it lies on that unit or on its context, never on a sibling unit (#167, #218; PRV-188;
  behaviour cases U-8 to U-14). A part a citation names takes the same rule, in a search for
  whole documents too (CP-1 to CP-10); a document's own key does not. Each unit's record names
  where it and its context lie (`unit_segments`; light mode's `unit_segment` and
  `context_segment`), and the filter's segments, `OnlyDocuments.labelled_segments`, name where
  each label lies, its segment's parents included. A label's value asks its two questions of
  the unit and its context too, so no sibling's text answers one of them (U-14). Kinds and
  terms still count over the document.
- **Refused:** a unit with a kind of segment, a search in statements or labels alone; those
  find documents.
- **Highlighting:** snippets carry their matches as character spans for every caller (the
  corpus search, the library search and Run inputs); nothing writes marks into a text.
- **Open:** whether hits default to documents or units (a project setting) is Johannes's
  decision; units for corpora whose segments come from the input wait for J-4.

## SG-8 · Nobody waits for an index

Johannes, 16 Nov: a search that builds its index when a person searches, "120 Sekunden", is
not usable (intent map IM-DOCUMENTS, Search). So each corpus version is prepared ahead of its
searches, in the background, one at a time (`SearchPreparation`):

- at the server's start, for every live corpus's latest version (`SearchPreparation.request_latest`,
  started by the application's lifespan). A deploy that changes the index definition is
  prepared here: MongoDB Search rebuilds the index from the records, which stay;
- when a version becomes current: a committed import or a merged change set
  (`prepare_new_version`, which also prepares the entry summaries);
- when a search meets a version that isn't prepared, an older one a Thread pins for example:
  it asks for it and answers at once.

The engine owns the answer to "is it prepared" and keeps it in its own store, so it holds
across restarts: MongoDB's versions collection with `mongot` serving today's definition, or
light mode's `indexed_versions`. A preparation that fails is logged; the version's next search
asks again. `content.search_ready_timeout_seconds` bounds how long one waits for `mongot`.

A search only asks, and only reads: light mode's file is never migrated by it, and `mongot`
gets 2 s to say whether the index serves. If `mongot` hangs or is down, the search answers
`preparing` with its key matches, and the preparation it asks for is logged as failed until
`mongot` is back.

While a version is being prepared, the web app says so and asks again every 5 s; the agents'
`search_corpus` returns `index: "preparing"`, so an empty list proves nothing.

Measured on RG's corpus (72,696 documents) with production's `mongot` (1 GiB, 2 CPUs;
`scripts/search_prepare_bench.py`, fleet jobs of 16 Nov):

| Step | Time |
|---|---|
| Reading a version's documents from git and cutting them | 3 s |
| The first version, index created (`MongoCorpusSearch.prepare`) | 60 s |
| An upgrade from the definition before 15 Nov; the old index answers meanwhile | 30 s |
| A new version, 10 documents changed, until `mongot` counts it | 43 s |
| A second corpus of RG's size beside it | 32 s |

`mongot`'s own memory (cgroup `anon`) stayed at 450–470 MiB; the rest up to its 1 GiB cap was
page cache, which the kernel gives back. No `OutOfMemoryError` was logged with two RG-sized
corpora. The cap is `mongot`'s `mem_limit` in `compose.yaml`.

## SG-6 · Measure it

`scripts/search_bench.py` times the search over HTTP as the web app asks it, v1's way: warm-up
requests, measured runs, p50, p95 and maximum per probe. It takes a running server, a project
and a probe file (a JSON list of `{"id": …, "query": …}`), and reads a bearer token from
`DMW_API_TOKEN`:

```text
python scripts/search_bench.py --server http://localhost:8000 --project <project id> --probes probes.json --runs 5
```

The repository holds no project's probes or corpus; a project keeps its own probe file. NFR-9
asks for an answer within 1 s at the 95th percentile; D-16's as-built notes give the last
measured numbers.
