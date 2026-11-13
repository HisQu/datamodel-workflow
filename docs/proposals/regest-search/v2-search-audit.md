> **Proposal of 13 Nov 2026, not yet accepted.** Its open decisions J-1 to J-4 are Johannes's. "The colleague" means the colleague who built v1's regest search.

# v2's search, read as a new contributor

Owner: DMW design sub-agent (Opus), 13 Nov 2026. Read at `.local/wt/sandbox-carrier` (tip `21c5d4a53`, origin/v2
`821ea7759` plus gate fixes). Paths are under `server/src/dmw/` or `frontend/src/` unless written in full.

**Owner/level verdict:** the owner is right. Module B owns the one search (D-16, ADR-0034). The port, the parser
and the hit locator are engine-neutral and small. What blocks a contributor is not the shape but how it reads:
the operation lives outside the package; ranking rules sit in five places; engine adapters mix the query mapping
(the colleague's part) with index upkeep; nothing tells you how to run or measure it.

## The five questions

| Question | Answer | Why |
|---|---|---|
| Can a person find the owner? | **Partly.** | `docs/code-map.md:70` says only "Full-text search over corpus versions, behind the `CorpusSearch` port". The operation is `content/services/corpus/corpus_search.py:48`, wired at `content/services/module.py:166` and `:342`; its route is `api/routes/content/content_reads.py:117-142`. `content/search/__init__.py` is one line. Nothing in `content/search/` points to the service. |
| Can they follow the normal path? | **Yes, with effort.** | The path is clean once found (diagram below), but it crosses six files in four folders, and the one method that drives it (`corpus_search.py:58-139`) runs three strategies at once. |
| Can they change one ranking rule in one place? | **No.** | Ranking lives in five places: the engine's BM25 (`content/search/mongo_corpus_search.py:48-73`, `content/search/sqlite_corpus_search.py:76-93`); reciprocal rank fusion (`content/search/rank_fusion.py:23-41`); keys first (`corpus_search.py:126-127`); statements by matched-term count (`corpus_search.py:157-162`, `:187`); the segment shown by term count (`content/search/matching.py:95-127`). No document lists the order. |
| Can they change one syntax rule in one place? | **Yes.** | `content/search/query.py` is the one parser (129 lines), with the colleague's v1 cases verbatim in `server/tests/content/search/test_search_query.py`. The engines map its types: `mongo_corpus_search.py:194-216`, `sqlite_corpus_search.py:188-199`. |
| Can they run its tests? | **Yes, but nobody tells them how.** | One suite runs against both engines (`server/tests/content/search/conftest.py:36`); MongoDB cases skip without `DMW_TEST_MONGO_URL` (`server/pyproject.toml:173`). No unit test pins the `$search` JSON the mapping produces (v1 had them: `MA:src/tests/test_regests.py`), so changing the mapping needs a running `mongot`. |
| Can they read current documentation? | **Partly.** | D-16 (`docs/components/content.md:599-663`) is current. It says what the engines are, not how ranking works, how filters change it, or light mode's fusion (#190). The acceptance cases point at v1 `7d072dff` (`query.py:3-4`), but v1 has moved: bare words are partial since 13 Nov (inventory S-4). |

## The normal path today

```mermaid
flowchart LR
  F["SearchQueryField.tsx<br/>(features/search/query)"] --> C["CorpusSearch.tsx:135-165<br/>state, request, enter"]
  C --> A["api/content/searchApi.ts:208<br/>searchCorpora"]
  A --> R["GET /projects/{p}/search<br/>content_reads.py:117"]
  R --> S["CorpusSearchService.search<br/>services/corpus/corpus_search.py:58"]
  S --> K["keys: _key_matches :194<br/>(CorpusEntryIndex, SQLite)"]
  S --> T["text: CorpusSearch port<br/>search/ports.py:67"]
  S --> St["statements: _statement_hits :141<br/>(in memory)"]
  T --> M["MongoCorpusSearch<br/>mongo_corpus_search.py:104"]
  T --> Q["SqliteCorpusSearch<br/>sqlite_corpus_search.py:113"]
  S --> L["locate_hit + snippet<br/>search/matching.py:95"]
  L --> H["HighlightedSnippet.tsx<br/>parses [ ] (snippetParts.ts:12)"]
```

## What blocks a contributor (with file and line)

- **B-1 · The operation is outside its package.** `corpus_search.py` sits in `content/services/corpus/`, the
  pieces it drives in `content/search/`. The split follows the module's layering (services hold context; the
  package holds pure parts and adapters), so the fix is a map, not a move (RF-1, RF-9).
- **B-2 · One method runs three searches.** `CorpusSearchService.search` (`corpus_search.py:58-139`, 82 lines):
  length check, deferred refusal, project lookup, attached filter, key lookup, statement search (a `bool` flag,
  `in_statements`, translated from the API's `search_in` at `content_reads.py:139`), engine search, merge, hit
  location. Each strategy's rule is inline.
- **B-3 · Ranking in five places** (table above). Changing "keys first" or "statements after text" means reading
  the whole method.
- **B-4 · Engine files mix two jobs.** `mongo_corpus_search.py` (263 lines) holds the index definition (`:48-73`),
  index upkeep (`_ensure_version`, `:143-174`; `_records`, `:219-240`) and the query mapping (`:194-216`). The
  mapping is what the colleague will change; it has private names and no test of its own. Same in
  `sqlite_corpus_search.py` (`_fts5_query`, `:188-199`, among schema code).
- **B-5 · The indexed texts are built twice.** `mongo_corpus_search.py:224-227` and `sqlite_corpus_search.py:261-264`
  both group `own_segment_texts` by segment type.
- **B-6 · Matches travel as `[` `]` inside the text.** `matching.py:222-241` writes them; the frontend splits them
  again (`features/search/query/snippetParts.ts:7-34`) and admits it can't tell a mark from a bracket in the text.
  RG's text has editorial brackets. A wire detail known in two layers (information leakage). Fixing it changes the
  wire format, so it is design work (`design.md` RS-4), not a refactor.
- **B-7 · No offset, no total.** `ports.py:71-79` takes `limit` only; the UI asks again with a larger limit
  (`CorpusSearch.tsx:26`, `:218`). Design work (`design.md` RS-1).
- **B-8 · The frontend's corpus search has no hook.** The library search has one
  (`features/search/library/useLibrarySearch.ts`); `CorpusSearch.tsx` (270 lines) holds state, the request
  (`:158`), Enter handling (`:170-183`) and the view, with six lines over 160 characters.
- **B-9 · No guide.** No page says: where each part lives, the ranking order, how to run the tests with or without
  MongoDB, how to measure, and which parts are the colleague's (D-16: "Later engine changes are the colleague's",
  `content.md:658-662`). The benchmarks are scratch (`.local/search-bench/`, `.local/p6-search-bench/`).

## Refactor list, in build order

Each item keeps behaviour and has its own commit. Sizes are estimates in net lines (+ added, − removed).

| ID | Change | Net lines | Removes |
|---|---|---:|---|
| RF-1 | **The search guide** `docs/components/content-search.md`: owner map (every file of the path above, server and web app), the normal path (the diagram), the ranking order in one numbered list (R-1 engine BM25 with its analyzer, R-2 fusion across corpora in light mode, R-3 keys first, R-4 statements by matched terms, R-5 the segment shown), Boolean and filter effects on scores, light mode's differences, how to run and measure, which parts are the colleague's. **This answers #190**, in DMW's docs, not v1's `docs/search.md`. D-16 keeps its decisions and points to the guide. Code map line 70 names the files. | +180 docs, −15 | the engine paragraphs that D-16 and the two adapter docstrings repeat |
| RF-2 | **Pure query mappings with their own tests.** `content/search/mongo_query.py` (`search_operator(query, path) -> Document` and the index definition) and `content/search/sqlite_query.py` (`fts5_expression(query) -> str`), moved out of the adapters. Unit tests assert the produced `$search` JSON and FTS5 strings for the colleague's cases, as his v1 tests did; they need no MongoDB. | +10 code, +90 tests | the private mappers `mongo_corpus_search.py:194-216`, `sqlite_corpus_search.py:188-199` (moved, not copied) |
| RF-3 | **One builder of indexed texts.** `segment_texts.indexed_texts(document) -> IndexedTexts` (all texts, texts by type); both adapters call it. Regest search extends it (design RS-2). | −3 | the two groupings (B-5) |
| RF-4 | **The operation as named strategies.** `CorpusSearchService.search` calls `_by_key`, `_in_text`, `_in_statements`; each returns ranked matches; one `merged(...)` holds the order. The statement matcher moves to `content/search/statement_search.py` (pure: query and attachments to ranked documents). `in_statements: bool` becomes `SearchTarget` (`TEXT`, `STATEMENTS`) end to end, as the API already names it. | +15 | the inline branches `corpus_search.py:94-138`; the `bool` translation `content_reads.py:139` |
| RF-5 | **Ranking in one file.** `content/search/ranking.py` takes `rank_fusion.py` (fusion) and the two orderings now inline (keys first; statements by matched terms). The guide's ranking list (RF-1) cites its functions. | +10 | `rank_fusion.py` (merged in), `corpus_search.py:126-127`, `:187` |
| RF-6 | **Re-pin the acceptance cases.** `query.py` and `test_search_query.py` name v1 at `4e80eb6b1`; the cases that changed (bare words became `text`) are marked as v1's newer behaviour that v2 has not taken yet (design RS-7). | +6 | the stale pin `query.py:3-4` |
| RF-7 | **The benchmark in the repository.** `scripts/search_bench.py`: v1's HTTP timing (warm-up, runs, p50/p95/max; S-16) against `GET /projects/{p}/search`, plus the probe list from `.local/search-bench/queries.json`. Takes a server URL and a probe file; holds no corpus. | +140 | nothing in the tree; the scratch copies stay with their owners |
| RF-8 | **`useCorpusSearch` hook.** State, request and Enter handling move out of `CorpusSearch.tsx` into `features/search/corpus/useCorpusSearch.ts`, as `useLibrarySearch.ts` does; the long lines break. | +12 | `CorpusSearch.tsx:135-183` (moved) |
| RF-9 | **The package's front page.** `content/search/__init__.py` gets a module docstring that maps the package and names the operation's file, so `content/search/` points to the service. | +12 | — |

**Total, estimated:** about +55 net lines of code, +90 of tests, +140 of script, +165 of documentation;
the superseded pieces are moved, not kept beside. RF-1 alone makes the next four questions answerable;
RF-2 is the one the colleague needs before changing the engine.

## Found, not fixed (other owners)

- **A second search syntax.** Thread titles and entries are searched with MongoDB `$text` and its own syntax
  (`threads/persistence/threads.py:306-327`): OR by default, `-word` excluded. DMW's one syntax (D-16) doesn't
  reach it. Owner: module C (threads). Route as a question: should Thread search take the typed query?
- **RG names in DMW's planner.** `threads/extraction_planning/plan.py:1-16`, `:44-50` and
  `threads/services/tool_turns/batch_tools.py:98-120` name `vita`, `regest` and `head` in DMW code; the segment
  types come from run parameters, but the types and messages are RG's (design-red-flags "Corpus specifics in a
  generic item"). Relevant to #104; the design's "unit with context" (`design.md`) would give them generic names.
- **One BM25 across projects.** `mongo_corpus_search.py:16` ("One index serves every corpus"): term statistics
  of every project's corpora shape every project's scores. See `storage-alternatives.md` R-13.
