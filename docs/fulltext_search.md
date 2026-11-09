# Full-Text Search

This document describes the full-text search flow for regests, from query
parsing in the backend to displaying and paging results in the frontend.

## Overview

The search field in the regest drawer distinguishes regest-ID lookup from
full-text search. A non-empty query that is not recognized as a regest ID is
passed to `App.tsx`, which requests the full-text endpoint. If annotation labels
are selected, the user can also submit an empty query to search by those labels
alone. The request includes the active ontology branch and, when selected, the
active regest type.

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

### Annotation-label filtering

Users can optionally pass `header_annotation_labels` and
`subentry_annotation_labels` to restrict results to regests matching the
selected annotation labels. With a non-empty query, the backend combines
full-text and annotation-label matches. With an empty query, at least one
annotation label is required and results are matched by the selected labels
alone.

The backend does not retain the complete set of matches between requests.
Consequently, each page request repeats the searches and computes the
intersection before returning that page. The `known_total` optimization
described below applies to searches without annotation-label filters.

Currently, the full-text and annotation-search scores are added to produce the
result score. This is a provisional approach and may be replaced by a more
suitable scoring strategy.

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

Without annotation-label filters, an explicit `regest_type` is applied before
pagination. `total` and `has_next` describe the matches that have the requested
representation, so a page is not made sparse by filtering out results after it
has been selected.

With annotation-label filters, `total` and `has_next` describe the intersection
of the full-text and annotation-label matches. Type filtering can still reduce
the number of results returned on a page.

For a page after the first, clients can send the first response's `total` as
`known_total` for searches without annotation-label filters and without an
explicit `regest_type`. The backend recalculates the total for explicit type
filters so a stale total from a different type cannot advertise empty pages.
`has_next` is calculated as `page * page_size < total`.

## Frontend behavior

The frontend requests 20 matches per page. It sends the active branch, and
sends `regest_type` when the selected type is not `all`. It sends `known_total`
for subsequent pages when a positive total is already available.

The current page's results are sorted by descending score in the frontend.
When loading additional pages, results are appended and duplicate regest IDs
are removed. The first result from the initial page is selected automatically;
the normal regest-loading flow then fetches its full data.

### Search-field directives

The search field also accepts directives for settings that are available in
the expert-search controls. The frontend removes directives from the query and
applies them before sending the remaining text to the API:

| Directive | Effect |
| --- | --- |
| `/type:raw`, `/type:annotated`, `/type:ontology`, `/type:all` | Sets the regest type filter. An unsupported or empty value resets it to `all`. |
| `/scoring:constant`, `/scoring:Bm_25` | Sets the full-text scoring option. An unsupported or empty value resets it to `constant`. |
| `/search_ontology` | Enables full-text search in the ontology T-/A-boxes. |
| `/header_label:Person=Johannes` | Selects a header label and requires its value to match exactly. Multiple criteria can be comma-separated. |
| `/subentry_label:Event=Battle` | Selects a subentry label and requires its value to match exactly. Multiple criteria can be comma-separated. |
| `/clear` | Resets the regest type to `all`, scoring to `constant`, ontology search to off, and both label selections to empty. It clears the current search results and does not issue a search request. |

Label entries without `=` continue to filter by label only, for example
`/header_label:[Person, Place]`. To match a specific annotation value, separate
the label and value with `=`, for example
`/header_label:[Person=Johannes, Place=Bocholdia]`. Header and subentry filters
are sent separately. The frontend checks label names against the available
annotation labels. If any requested name is unavailable, the filters for that
category are reset to empty.

Value-specific filters are handled by
`MongoDBAPI.ontologies.specific_annotation_search`, which receives separate
header and subentry label/value lists, the parsed full-text query, pagination,
and scoring option. Label-only entries included alongside a value-specific
entry are passed with an empty value, which represents an unrestricted value
for that label.

An unrecognized directive is rejected with a search error instead of being
sent to the API. `/search_ontology` and `/clear` are flags and do not accept a
value. For example:

```text
Henricus /type:annotated /scoring:Bm_25 /header_label:[Person=Johannes]
/subentry_label:Date=Schlacht
```

In this example, only `Henricus` is sent as the full-text query; the directives
set the options used for the request.

## Related tests

- `tests/test_regest_search_parser.py` covers query parsing, operators, quoted
  phrases, fuzzy terms, and empty or incomplete input.
- `tests/test_regest_fulltext_search.py` covers result-type selection,
  pagination metadata, and reuse of a known total on later pages.

## Measuring search response times

Use `scripts/benchmark_fulltext_search.py` to measure the HTTP request used by
the frontend against a running backend:

```bash
uv run python scripts/benchmark_fulltext_search.py "Henricus AND Bocholdia"
```

The query is URL-encoded in the same way as the frontend request. By default,
the script targets `http://localhost:8000`, searches branch `main`, requests
the first page with 20 results, performs one unmeasured warm-up request, and
then measures five requests. It prints each duration and a summary with the
minimum, median, 95th percentile, and maximum.

Options allow selecting another backend with `--base-url` (or the
`DMW_API_BASE_URL` environment variable), branch, result type, page, page size,
known total, number of measured runs, warm-up count, and timeout. For example:

```bash
uv run python scripts/benchmark_fulltext_search.py "Bocholdia" \
  --branch main --runs 10 --warmup 2
```

These values measure the complete HTTP round trip and JSON response parsing,
not just MongoDB Search execution. For comparable results, use the same
environment and dataset, and ensure the MongoDB Search index has finished
building.

## Search engine and scoring

The full-text search is powered by Lucene. It uses an inverted index to find
matching documents and BM25 to rank the results. The index and ranking are
managed by MongoDB Search and can be configured independently.

### Inverted index

When documents are indexed, Lucene splits their text into tokens and records
which documents contain each token. A query uses this index to find matching
documents instead of scanning the collection.
Because matching is based on complete tokens, this does not support substring
search: for example, searching for `Jo` does not find `Johannes`.

### Fuzzy search

Fuzzy search uses the Damerau-Levenshtein algorithm to match terms that differ
by a limited number of character insertions, deletions, substitutions, or
transpositions.

### BM25 ranking

BM25 ranks matches using factors that include term frequency, term rarity, and
field length. Repeated occurrences of a term increase a document's score, but
with diminishing gains (`k1`). Matches in shorter fields count more than
matches in longer fields (`b`).

The `k1` and `b` parameters are fixed internally at `1.2` and `0.75`,
respectively, and cannot be configured.

### Configuring the ranking

The `score.function` option can replace the calculated score for a search
operator. For example, a `constant` score gives all matches the same score and
therefore ignores differences in term frequency and field length.

For `string` and `autocomplete` fields, the index definition can instead set
`similarity.type` to `boolean`, which assigns one point for each distinct query
term found in a document. It ignores term frequency, field length, and term
rarity. Queries with multiple terms can still produce different scores.

This alternative can be useful when scores need to remain consistent across
search nodes, for example during pagination. BM25 remains the default, but its
scores can differ between nodes.

Fuzzy search needs separate consideration: a constant score removes the score
difference between exact and fuzzy matches, and the behavior of `constant` with
`fuzzy` has not been tested. BM25 is the available fallback.

### Search architecture

MongoDB Search runs in a separate process called `mongot`, alongside `mongod`.
The application sends a `$search` stage to `mongod`, which forwards the query
to `mongot`. The search process uses the Lucene index to find document IDs and
scores; `mongod` then loads the matching documents and returns them to the
application.

`mongot` builds the index by first syncing existing documents and then
following the collection's change streams. Because updates are applied
asynchronously, newly added or changed documents may take a short time to
become searchable.