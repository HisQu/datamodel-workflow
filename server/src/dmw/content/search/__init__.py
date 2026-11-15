"""DMW's one search over corpus versions (D-16): its syntax, the `CorpusSearch` port, both
engines, the ranking order and the hit locator. The operation that drives them is
`services/corpus/corpus_search.py`; the guide is `docs/components/content-search.md`.

The guide follows a search from the field to the engine and back, lists the ranking order
R-1 to R-5 and says how to run and measure it. The operation, `CorpusSearchService.search`
in `content/services/corpus/corpus_search.py`, drives the parts below;
`GET /api/projects/{project}/search` (`api/routes/content/content_reads.py`) and the
agents' `search_corpus` tool call it.

- `language.py`: the one seam to the search language package (`mongodbapi-search`, pinned
  provisionally, record R1; its home is open): its parser, MongoDB mapping and command grammar.
- `query.py`: the typed query every engine takes, read from the package's parser tree.
- `commands.py`: the search-field commands (`/type:`, `/scoring:`, `/header_label:` …),
  read by the package's command grammar, and what each means here.
- `ports.py`: `CorpusSearch`, the engine port, with `DocumentMatch`, `SearchFeature`,
  `SearchScoring` and `SearchTarget`; `CorpusEntryIndex`, keys and titles for pickers.
- `mongo_query.py`, `sqlite_query.py`: what each engine is asked, pure, tested without one;
  MongoDB Search's query by the package's mapping, on DMW's index.
- `mongo_corpus_search.py`, `sqlite_corpus_search.py`: the engines, which keep their
  indexes current and run the query; `adapters.py` builds light mode's.
- `sqlite_files.py`: each corpus's SQLite file, shared by light mode and the entry index.
- `segment_texts.py`: the texts every engine indexes, built once (`indexed_texts`).
- `ranking.py`: the ranking order in one place.
- `matching.py`: the hit locator, the segment and snippet shown for a hit (R-5).
- `statement_search.py`: the search in what documents' statements say (F141).
- `attached.py`: the attached-data filter and what each document has attached.
- `sqlite_entry_index.py`: entry keys and titles for pickers and key lookups, SQLite in
  both modes.
"""
