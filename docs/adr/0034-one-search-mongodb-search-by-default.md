# ADR-0034: One corpus search: MongoDB Search by default, SQLite FTS5 as light mode

- Status: Proposed (drafted 2026-10-27, night, by the P6 builder). Johannes decided the
  engine himself (F31); this record states it for his acceptance of the wording.
  Built tonight as far as the MVP rows need ([plan](../plans/frontend-f19-f40.md), P6).
- Date: 2026-10-27
- Decider: Johannes
- Requirements: NFR-10 (memory), FR-CORPUS-4 ([requirements](../requirements.md)).
- Decisions: [F20](../decisions-frontend.md#f20--several-corpora-on-the-documents-page),
  [F31](../decisions-frontend.md#f31--starting-work-opens-the-thread-view-not-a-modal-form),
  [F38](../decisions-frontend.md#f38--artifacts-search-and-filter-by-type).
- Amends: [content.md D-16](../components/content.md#d-16--corpus-search-m3), which chose
  SQLite FTS5 and required every word in one segment.

## Context

D-16 searched one corpus version at a time, on SQLite FTS5, with every word in one segment.
v1's regest search (Simeon, `legacy/dmw/datamodel-workflow` at `7d072dff`, and
`HisQu/MongoDBAPI` `feature/regest_search`) parses phrases, `AND`, `OR` and fuzzy `~n` and runs
on MongoDB Search, where AND spans a document's subentries. The benchmark
(`.local/search-bench/report.md`) measured RG: SQLite takes about 40 MiB but its common words
were slow (p95 723 ms); MongoDB Search answered every probe in under 15 ms, fuzzy included,
but `mongot`, a Java process, took about 0.9 GiB more without a memory limit. `$text` has no
fuzzy matching and no general AND.

Johannes chose: "we use simeons version as default with options to add to the command to get
the light version instead", and "We can later switch the search out but i want to let simeon
handle it he is the expert"
([his words](../sources/johannes-intent-2026-10-27-frontend.md#simeons-search-as-the-default-sqlite-as-the-light-mode-f31)).

## Decision

1. **D1 · One search operation, one syntax.** Module B's `corpus_search.search(corpus
   versions, query, segment type, limit)` serves every caller: all of a project's corpora or a
   selection. One typed parser, owned by no engine, reads Simeon's syntax; his parser tests are
   its acceptance cases. AND works at document level; a phrase stays within one segment.
2. **D2 · The engine is an installation setting behind `CorpusSearch`.**
   `content.search_engine` is `mongodb_search` (the default: `$search`, served by `mongot`
   beside `mongod`) or `sqlite_fts5` (light mode). The start commands' `--light` option sets
   it; nothing else chooses the engine. The entry index of keys and titles stays SQLite in both.
3. **D3 · An override of the native, memory-light rule for this one component.** The default
   stack runs `mongot` (Java; 212 to 452 MiB measured under the 1 GiB limit every stack
   sets, so plan 1 GiB): Johannes's explicit choice. Light mode keeps the native path,
   without fuzzy words; the API and the UI say so. A broader light mode for the rest of DMW
   is later.
4. **D4 · Several corpora.** MongoDB Search ranks them in one index (one BM25). Light mode
   ranks each corpus's file, then merges by reciprocal rank (k = 60), since BM25 scores of
   different files are not comparable.
5. **D5 · Ownership.** The MongoDB adapter carries Simeon's mapping; later engine changes are
   his. The port, the parser and the hit locator stay engine-neutral, so he can change the
   engine without touching callers.

## Consequences

- The default stack needs `mongod` as a replica set and `mongot`, pinned in `versions.toml`;
  the gate's disposable stack runs both, and its search tests run against both engines.
- Hits are documents, each with the segment where it matches most and a snippet. The old
  per-corpus route `GET /corpora/{corpus}/search` goes; `GET /projects/{project}/search` replaces it.
- Light mode's fix of the common-term bottleneck (document rows, the rank taken in FTS5 before
  any join, kept connections) brings its p95 under 100 ms on the bench's common probes.
- Artifacts are searched with the same syntax, in memory, by kind and content type (F38).
- Vector search stays out (F38); it would join MongoDB Search later, with its own decision.
