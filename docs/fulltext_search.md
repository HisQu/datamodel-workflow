# Full-Text Search

This document describes the full-text search flow for regests, from query
parsing in the backend to displaying and paging results in the frontend.

## Overview

The search field in the regest drawer distinguishes regest-ID lookup from
full-text search. A non-empty query that is not recognized as a regest ID is
passed to `App.tsx`, which requests the full-text endpoint. The request includes
the active ontology branch and, when selected, the active regest type.

The backend parses the query and delegates counting and retrieval to
`MongoDBAPI.RG_raw`. For each returned regest ID, it checks the annotation and
ontology collections belonging to the requested branch and chooses the
corresponding result type. The frontend displays the IDs and scores, sorts the
current page by descending score, and selects the first result after the first
page has loaded.

## Query syntax

Query syntax and the fields searched for each regest type are documented in
[Regest Mongo Search](./regest_mongo_search.md). The backend parses the query
before passing it to the MongoDB full-text search implementation.

## Backend endpoint

```http
GET /api/regests/fulltext/{query}
```

The query is a URL path parameter and must be URL-encoded by clients. The
frontend uses `encodeURIComponent` for this purpose.

Example:

```http
GET /api/regests/fulltext/Henricus%20AND%20Bocholdia?page=1&page_size=20&branch=main
```

The response has this shape:

```json
{
  "success": true,
  "page": 1,
  "page_size": 20,
  "total": 25,
  "has_next": true,
  "results": [
    {
      "id": "9001",
      "type": "ontology",
      "score": 9.1
    }
  ]
}
```

Each result contains the regest `id`, its selected `type`, and the
search-provider `score`. An empty page returns the same response structure with
an empty `results` list.

### Result type selection

When `regest_type` is omitted or set to `all`, the backend selects the most
developed available representation for each matched ID:

1. `ontology`, if the branch has an ontology for that ID;
2. otherwise `annotated`, if it has an annotation;
3. otherwise `raw`.

If a specific `regest_type` is requested, results without that representation
are omitted. The raw representation is selected only when the ID has neither
an ontology nor an annotation.

### Pagination and type filtering

The full-text match count is calculated independently of `regest_type`.
`total` and `has_next` therefore describe the full-text matches, not necessarily
the number of results remaining after type filtering. Type filtering happens
after the search provider returns the requested page, so a page can contain
fewer than `page_size` results even when `has_next` is true.

For a page after the first, clients can send the first response's `total` as
`known_total`. The backend reuses it when it is non-negative; otherwise it
counts the matches again. `has_next` is calculated as
`page * page_size < total`.

## Frontend behavior

The frontend requests 20 matches per page. It sends the active branch, and
sends `regest_type` when the selected type is not `all`. It sends `known_total`
for subsequent pages when a positive total is already available.

The current page's results are sorted by descending score in the frontend.
When loading additional pages, results are appended and duplicate regest IDs
are removed. The first result from the initial page is selected automatically;
the normal regest-loading flow then fetches its full data.

## Related tests

- `tests/test_regest_search_parser.py` covers query parsing, operators, quoted
  phrases, fuzzy terms, and empty or incomplete input.
- `tests/test_regest_fulltext_search.py` covers result-type selection,
  pagination metadata, and reuse of a known total on later pages.
