"""DMW's one search over corpus versions (D-16): its syntax, the `CorpusSearch` port, both
engines, the ranking order and the hit locator. The operation that drives them is
`services/corpus/corpus_search.py`; the guide is `docs/components/content-search.md`.

The guide follows a search from the field to the engine and back, lists the ranking order
R-1 to R-6 and hits below the document (SG-9), and says how to run and measure it. The
operation, `CorpusSearchService.search` in `content/services/corpus/corpus_search.py`,
drives the parts below;
`GET /api/projects/{project}/search` (`api/routes/content/content_reads.py`) and the
agents' `search_corpus` tool call it.

- `query_language/`: the search language, engine-neutral and free of DMW: the query parser and
  the search-field command grammar, carried over from v1 (CO-12).
- `query.py`: the typed query every engine takes, read from the parser's tree.
- `commands.py`: the search-field commands (`/type:`, `/scoring:`, `/header_label:` …),
  read by the command grammar, and what each means here.
- `ports.py`: `CorpusSearch`, the engine port, with `DocumentMatch`, `SearchFeature`,
  `SearchScoring` and `SearchTarget`; `CorpusEntryIndex`, keys and titles for pickers.
- `mongo_query.py`, `sqlite_query.py`: what each engine is asked, pure, tested without one;
  MongoDB Search's query by v1's mapping (`mongo_convert_query.py`, CO-12), on DMW's index.
- `mongo_corpus_search.py`, `sqlite_corpus_search.py`: the engines, which prepare each
  corpus version ahead of its searches (SG-8) and run the query; `adapters.py` builds light
  mode's.
- `sqlite_files.py`: each corpus's SQLite file, shared by light mode and the entry index.
- `segment_texts.py`: the texts every engine indexes, built once (`indexed_texts`).
- `ranking.py`: the ranking order in one place.
- `matching.py`: the hit locator, the segment and snippet shown for a hit (R-5).
- `statement_search.py`: the search in what documents' statements say (F141).
- `attached.py`: the attached-data filter and what each document has attached.
- `sqlite_entry_index.py`: entry keys and titles for pickers and key lookups, SQLite in
  both modes.
"""
