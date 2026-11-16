"""The search language: what a user types into DMW's one search means, before any engine runs
it. Engine-neutral and free of DMW: it imports nothing of DMW and no engine (import contract
`search-language-stands-alone`), so its tests run alone in seconds
(`tests/content/search/query_language/`).

- `regest_search_parser.py`: the query parser, a tree of `text`, `phrase`, `fuzzy`, `and`
  and `or` nodes. Carried over byte for byte from HisQu/datamodel-workflow `e8c50237b`
  (`src/datamodel_workflow/regest_search_parser.py`).
- `search_query_directives.py`: the search-field command grammar (`/type:`, `/scoring:`,
  `/search_ontology`, `/header_label:`, `/subentry_label:`, `/clear`), the Python port of
  v1's `frontend/src/utils/searchQueryDirectives.ts` (datamodel-workflow `e8c50237b`), as
  drafted at HisQu/MongoDBAPI `f835c90`.

DMW reads the parser's tree in `query.py` and the commands in `commands.py`. Each engine
translates the tree in its own adapter: MongoDB Search by `mongo_convert_query.py` (the
same author's mapping), light mode by `sqlite_query.py` (CO-12; record R1)."""

from __future__ import annotations

from dmw.content.search.query_language.regest_search_parser import parse_regest_search_query
from dmw.content.search.query_language.search_query_directives import parse_search_query_directives

__all__ = ["parse_regest_search_query", "parse_search_query_directives"]
