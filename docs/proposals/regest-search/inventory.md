> **Proposal of 13 Nov 2026, not yet accepted.** Its open decisions J-1 to J-4 are Johannes's. "The colleague" means the colleague who built v1's regest search.

# Inventory: what v1's regest search does for a user

Owner: DMW design sub-agent (Opus), 13 Nov 2026, for the DMW orchestrator. Scratch; delete once the
design is accepted or filed.

## Sources read

- **v1 app:** `HisQu/datamodel-workflow`, branch `feature/onboarding-documentation` at `4e80eb6b1`
  (the colleague, 13 Nov 16:04, "Partial Word Search"). Below: `DW:` = `git show origin/feature/onboarding-documentation:<path>`.
- **v1 database layer:** `HisQu/MongoDBAPI`, branch `feature/regest_search` at `d5b1e24` (13 Nov 15:34).
  Below: `MA:` = `legacy/deps/MongoDBAPI` at that commit (`git show origin/feature/regest_search:<path>`).
- **v2:** `.local/wt/sandbox-carrier` (origin/v2 `821ea7759` plus gate fixes, tip `21c5d4a53`). Paths below are
  under `server/src/dmw/` or `frontend/src/` unless written in full.
- v2's earlier carry-over of this search is **CO-12** (`docs/carry-over/carry-over-matrix.md`), which pinned v1
  at `7d072dff` and MongoDBAPI at `4bb0760`. Everything since then is new to v2: S-4, S-10, S-11, S-14 and parts of
  S-6 and S-9.

Verdicts: **has** (v2 does it; file and line), **lacks** (not in v2), **decided otherwise** (v2 chose
differently; the decision named).

## S-items

| ID | What the user can do | v1 file and line | v2 |
|---|---|---|---|
| S-1 | **Look up a regest by its ID** in the same field, long (`10100053`) or short (`1/53`); anything else is full text. | `DW:docs/regest_search_proposal.md:3-7`; `DW:docs/fulltext_search.md:8-13` | **has**, generically: the corpus declares `key_forms` (`content/domain/segmentation.py:113-119`); a query that is a key finds that document first (`content/services/corpus/corpus_search.py:194-219`, `:126-127`). CO-14. |
| S-2 | **Words are all required**; `AND` says the same; `OR` separates alternatives; AND binds tighter (`a b OR c` = `(a AND b) OR c`); empty sides are dropped. | `DW:src/datamodel_workflow/regest_search_parser.py:56-67`, `:112-133`; `DW:docs/regest_search_proposal.md:38-47` | **has**: `content/search/query.py:67-85` (typed OR of ANDs). |
| S-3 | **Phrase** `"Henricus de Bocholdia"`: the words in order, within one subentry (or the head); an unclosed quote is ignored. | `regest_search_parser.py:19-24`, `:47-55`; `MA:src/MongoDBAPI/convert_query.py:27-41` (`phrase`, `slop: 0`, `multi: exact`) | **has**: `query.py:88-100`; Mongo `phrase` at `content/search/mongo_corpus_search.py:211-216`; SQLite quoted FTS5 string at `content/search/sqlite_corpus_search.py:192-199`. |
| S-4 | **Partial words** (new, 13 Nov): a bare word matches inside longer words (`fried` finds `Friedrich`); quoted words stay exact. | Parser makes bare words `text` (`regest_search_parser.py:96-110`); Mongo maps `text` to the default analyzer of `header`/`subentries`, phrases and fuzzy to the `exact` multi-analyzer (`convert_query.py:6-9`, `:43-54`); test `MA:src/tests/test_regests.py` (`test_query_to_mongodb_text_uses_partial_search_paths`) | **lacks**. v2 maps a bare word to an exact `phrase` (`mongo_corpus_search.py:216`). D-16 left "prefix syntax" to the colleague (`docs/components/content.md:658-662`). The analyzer that makes `text` partial lives in the `regest_raw_search` index definition, which is in neither repository (**not verified** what it is: edgeGram, nGram or something else). |
| S-5 | **Fuzzy** `word~1`, `word~2`, `word~` (= 2); larger numbers capped at 2; `"a b"~n` makes each word fuzzy. | `regest_search_parser.py:26-46`, `:77-95`; `convert_query.py:56-70` (`text` with `fuzzy.maxEdits`); cap from MongoDB's limit (`DW:docs/onboarding_feedback.md:41-42`) | **has** in the default mode: `query.py:103-130`; `mongo_corpus_search.py:212-215`. **Decided otherwise** in light mode: no fuzzy, refused with `invalid_value` naming the feature (`corpus_search.py:236-257`; ADR-0034 D3). |
| S-6 | **Scoring option**: `constant` (every match scores 1, the default) or `Bm_25`; set in the expert controls or by `/scoring:`. | `convert_query.py:36-39`, `:49-52`, `:65-68`; route parameter `DW:src/datamodel_workflow/routes/regests.py:272`; `DW:docs/fulltext_search.md:203-250` | **lacks**: BM25 only. v1's default `constant` gives equal scores, so its order is the engine's order, not relevance. |
| S-7 | **Annotation-label filter**: choose header labels and subentry labels separately (multi-select loaded from the branch's annotations); every chosen label is required; an empty query with labels lists by labels alone. | `MA:src/MongoDBAPI/ontologies.py:852-1040` (`get_regests_with_annotations`, index `annotation_label_search` at `:929`); options `regests.py` `GET /api/regests/annotation-types` (`:214-255`); UI `DW:frontend/src/components/drawer/ExpertSearch.tsx:146` | **has**, generically: labels by label list and key, per segment type (`content/search/attached.py:87-118`, `:240-262`, `labels_in` at `:163`); options with counts at `GET /projects/{p}/attached-data`; label chooser lists options before typing (F141). **Decided otherwise** on the blank query: v2 refuses a query with no word unless it is a key (`corpus_search.py:236-244`); the Documents list with the same filter covers "list by labels alone" (`DocumentAttachmentsService.list_documents`). |
| S-8 | **Label with value** (new, 9 Nov): `/header_label:[Person=Albertus]` requires an annotation of that label whose text contains that value (case-insensitive substring; the docs say "exactly"). | `MA:src/MongoDBAPI/ontologies.py:1043-1235` (`specific_annotation_search`; `$elemMatch` with unanchored `$regex` at `:1108-1118`); directives `DW:frontend/src/utils/searchQueryDirectives.ts:30-61`; docs `DW:docs/fulltext_search.md:136-153` | **lacks**: v2 filters by label, kind, state and model term, not by an annotation's text. Note the v1 mismatch: docs say exact, code matches a substring. |
| S-9 | **Score of combined searches**: text score plus label score ("transitional"). Issue #167 asked for labels as a Boolean requirement and ranking by the text only. | `ontologies.py:1022-1023`, `:1225`, `:1382-1383` | **decided otherwise**, and as #167 asked: labels are a filter (`OnlyDocuments`), ranking is the engine's text score (`mongo_corpus_search.py:118-126`). |
| S-10 | **Result type and type filter**: each hit shows its most developed form (ontology > annotated > raw) on the branch; `/type:` or the select limits to one form, applied before paging when no labels are chosen. | `regests.py:394-451`; count by type loads every ID of the branch's collection into a set (`MA:src/MongoDBAPI/RG_raw.py:232`) | **has**, generically: most developed form from the process ontology's `dmwp:developmentStage` (`attached.py:40-73`); the kinds/states filter (F88, F91). |
| S-11 | **T-Box/A-Box search** (`/search_ontology`): the same query over the branch's ontology entries (`ontology_name`, `explanation`, `abox`, `tbox`), optionally with labels. | `MA:src/MongoDBAPI/ontologies.py:718-830`; route `regests.py:471-585` | **has**, as statements search: `search_in=statements` matches what a document's attached statements say (F141), in memory (`corpus_search.py:141-187`). **Decided otherwise**: v2 matches statement texts, not stored TTL boxes. |
| S-12 | **Result unit: the whole vita** (one regest ID = one petitioner entry with head and subentries). AND spans the vita; a phrase stays within one subentry; a phrase across two subentries is not found. | `DW:docs/regest_mongo_search.md:3-9`, `:24-30` | **has**, the same: a hit is a document (`content/search/ports.py:80-88`; D-16 at `docs/components/content.md:608-611`). v2 adds the segment where it matches most and a snippet (`content/search/matching.py:95-127`). Pair-level hits (#167, last comment) exist in neither. |
| S-13 | **Pagination and totals**: `page`, `page_size` (default 50; the UI asks for 20), `total`, `has_next`; `known_total` skips recounting on later pages; empty results say so. | `regests.py:259-273`, `:349-354`, `:383-391`; counting with `$count` after `$search` (`RG_raw.py:200`), `$skip`/`$limit` (`RG_raw.py:307-308`); with labels, every match is fetched and paged in Python (`ontologies.py:1033`, `:1235`) | **lacks**: v2 takes `limit` only and has no offset or total (`ports.py:71-79`); the UI's "show more" asks again with a larger limit (`frontend/src/features/search/corpus/CorpusSearch.tsx:26`, `:218`). |
| S-14 | **Search-field directives**: `/type:`, `/scoring:`, `/search_ontology`, `/header_label:`, `/subentry_label:`, `/clear`; unknown directives are refused; `=` instead of `:` is refused. | `searchQueryDirectives.ts:63-146` | **decided otherwise**: v2 has one smart field (F135) and visible filter controls (`frontend/src/features/search/filters/SearchFilterControls.tsx`); no directives. Nothing records a decision against directives; they would be a new syntax layer (proposal in `design.md`, RS-9). |
| S-15 | **Syntax help** in the expert panel: query, scope, filters, scoring, results. | `ExpertSearch.tsx:262-318` | **has**: `frontend/src/features/search/query/SearchSyntaxHelp.tsx`. Hover access asked in #191 is still open (triage row #191). |
| S-16 | **Benchmark**: times the HTTP request the UI makes (warm-up, runs, min/median/p95/max). | `DW:scripts/benchmark_fulltext_search.py:47-137`; `DW:docs/fulltext_search.md:174-201` | **lacks in the repository**: v2's measurements are scratch (`.local/search-bench/`, `.local/p6-search-bench/`), not a script a contributor finds. |
| S-17 | **Documentation of the engine and BM25** (#190 asks for it in `docs/search.md`). | `DW:docs/fulltext_search.md:203-263` | **lacks**: D-16 names the engines but not how ranking works, how filters change it, or light mode's rank fusion (triage row #190). |
| S-18 | **Highlighting**: none; v1 dropped snippets as over-engineering (`onboarding_feedback.md:60`). | — | **decided otherwise**: v2 returns a snippet with matches in `[` `]` (`matching.py:86-93`, `:222-241`). |

## What v2 does beyond v1

- Several corpora in one search, one BM25 in MongoDB and reciprocal rank fusion in light mode (ADR-0034 D4;
  `content/search/rank_fusion.py`).
- Search limited to one segment type, for example the head (F141; `ports.py:76`).
- Model-term filter (labels' `ontology_terms`, statements' classes and properties; `attached.py:203-212`).
- Accent folding the same in both engines (`mongo_corpus_search.py:47-60`, `sqlite_corpus_search.py:49`).

## What neither has

- Hits below the document: a head with one subentry (#167, a tester's comment; #104).
- Paging with a total in v2 (v1 had it); facets with counts for the current query (both count over the whole
  project, not over the hits).
- Hybrid lexical and vector ranking (vector search stays out, ADR-0034 consequences; C-B5 builds indexes on the PC).
