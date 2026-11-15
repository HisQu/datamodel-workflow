> **Proposal of 13 Nov 2026, not yet accepted.** Its open decisions J-1 to J-4 are Johannes's. "The colleague" means the colleague who built v1's regest search.

# Design: regest search in v2 (hits below the document)

Owner: DMW design sub-agent (Opus), 13 Nov 2026, for the DMW orchestrator. Status: **proposal, awaiting
Johannes** (architect Phase C). Code read at `.local/wt/sandbox-carrier` (tip `21c5d4a53`); paths under
`server/src/dmw/` or `frontend/src/` unless written in full. The v1 items S-1 to S-18 are in
[inventory.md](inventory.md); the refactors RF-1 to RF-9 in [v2-search-audit.md](v2-search-audit.md).

## Contract

Johannes, 13 Nov 19:58 (shared checkout `DMW/v2/docs/sources/johannes-intent-2026-10-27-frontend.md:3756`; not yet
in the pinned sandbox, verbatim): "Make sure to have
the search module especially code friendly readable and modular so i can let him work on v2 for this, also add a
proposed design for the head subentry pair search. Thats called regest search."

The users' words: #167 (a tester): "nach einzelnen Regesten zu suchen, also Paaren aus Head + Subentry X";
#104 (a tester): "ein Sublemma und ein Header ausreichend, um ein Sublemma zu verstehen"; a third tester: one
understands a regest "besser", "wenn man es im Kontext anderer Regesten sieht". Johannes on hits, 2 Nov (F140):
"After all we searched for documents, so i would expect the whole document".

**Owner/level:** module B's one search (D-16, ADR-0034): `content/search/` with `CorpusSearchService`, the route
`GET /projects/{p}/search` and `features/search/`. Confirmed by the code; no competing corpus search exists (the
library search reuses the same parser and locator; Thread search is a different corpus, see the audit). DMW stays
project-agnostic: "regest search" is RG's name for **hits at a segment unit, with context**. Nothing below names
RG in a type.

## The idea in one paragraph

Today a hit is a document. Regest search lets a hit be a **unit**: one segment of a type that repeats in its
parent (RG: a `subentry`). A unit carries its **context**: the segments that occur once beside it on its way up
(RG: the vita's `head`). A unit matches when one alternative's every term occurs in its own text or its context;
a phrase stays within one segment. Units are ranked by BM25 over two fields, the unit's text weighted above its
context. A hit opens the whole document, focused on its unit (F140, F27). For a corpus cut by rules (RG is one),
units and context follow from the rules it already declares; nothing new is declared.

## How units and context are derived

**Corpora cut by rules (no format change).** Each `SplitRule` names a `repeated_segment_type` and an optional
`leading_segment_type` (`content/domain/segmentation.py:58-64`).

- **Unit types:** the rules' repeated types.
- **Context of a unit:** for each ancestor from the document down to the unit's parent, its leading child if the
  ancestor's rule declares one and it is not on the unit's path, in text order. RG: entry → `head` (leading) and
  `subentry` (repeated); the context of `subentry.3` is the `head`.

**Corpora whose segments come from the input.** Their trees don't say which types are units: every child but the
first carries an ordinal, singletons included (`content/corpus/input_segments.py:173-177`; the fictional table
`caption`, `header.1`, `row.1` in `server/tests/content/corpus/test_input_segments.py:89-95`). Deriving units from
ordinals would make `header` a unit and leave it out of a row's context. So for these corpora either the person
choosing the unit names its type and the context is only each ancestor's ordinal-less first child (the
conservative default this design proposes), or the segmentation configuration gains an optional declaration of
unit and context types. The second changes the stored format `dmw-segmentation/1`: Johannes's call (J-4).

**Wider context on demand:** the whole document, opened at the unit (existing address with `segmentPath`,
`features/search/index.ts:10`); the units before and after it in the document view. Nothing extra is indexed.

```mermaid
flowchart TD
  D["document (entry)"] --> H["head (once: context)"]
  D --> S1["subentry.1 (unit)"]
  D --> S2["subentry.2 (unit)"]
  D --> S3["subentry.3 (unit)"]
  H -. "context of" .-> S2
```

## Candidate shapes

### Shape A · Unit records in the engines (recommended for the port and light mode)

Each engine indexes one record per unit beside the document records: the unit's own texts, its context texts as
a second field, its `SegmentPath`, its document and the versions holding the blob. The query maps as today, over
two fields. BM25 ranks units directly; counts and pages come from the engine.

- **Matching:** each term on `[unit, context]`; a phrase on one field within one array element (MongoDB keeps
  array elements apart; SQLite joins pieces with its boundary token, `sqlite_corpus_search.py:50-52`).
- **Ranking:** BM25 over the two fields, the context weighted lower by a setting (`content.search_context_weight`,
  proposed `0.5`, the colleague's to tune). FTS5 weights columns inside one `bm25()` score; MongoDB boosts each clause.
  A lower weight makes context-only matches tend to rank lower; it does not guarantee it (term frequency and
  length can outweigh it). Whether that suffices is measured (M-1's judged probes) before anyone promises an order.
- **Cost:** RG has 72,070 documents and 224,679 non-empty segments (`.local/search-bench/report.md`); unit
  records add about 150,000 records at RG scale (subentries; heads are not units), each repeating its head.

### Shape B · Units located after a document search

The engine finds documents as today. The service splits each found document into units with the existing
locator (`matching.py`), keeps the units whose own text and context match, and orders them by matched terms,
then document score.

- **Gains:** no index change, both engines at once, about 150 lines in the service.
- **Costly at scale:** no BM25 over units; page N needs documents expanded until the page fills; an exact total
  is exhaustive: every matching document read from Git and split (`corpus_search.py:269-289` reads one document
  per hit). For a common word that is thousands of reads; whether that stays within NFR-9's 1 s is **not
  measured**, but it grows with the hits, not the page.

### Shape C · Nested records in MongoDB Search

One record per document, its segments as `embeddedDocuments`; the `embeddedDocument` operator makes AND hold
within one segment, and `returnScope` returns, scores, sorts and counts each embedded object as its own result
([returnScope](https://www.mongodb.com/docs/search/query/return-scope/), read 13 Nov). It needs `storedSource`
for the returned fields and `returnStoredSource`; root fields aren't returned, and fields outside the scope (the
head, if kept at the root) are queried through `hasRoot` or `hasAncestor`; the root document's ID needs MongoDB
8.3 or later (DMW pins 9.0.4, `versions.toml:95-98`).

- **Gains:** no repeated head per unit in MongoDB; one record per document as today.
- **Open:** whether Community `mongot` 1.70.5 serves `returnScope`, `hasRoot` and highlighting with it is **not
  verified**; each embedded object counts toward the index's 2.1-billion-object limit
  ([embeddedDocument](https://www.mongodb.com/docs/atlas/atlas-search/embedded-document/)).
- **Seam:** C is a layout **inside the MongoDB adapter**. Light mode can give the same answers with unit rows, so
  it does not by itself break ADR-0034's one semantics.

### Comparison

| | A · unit records | B · locate after | C · nested + `returnScope` |
|---|---|---|---|
| Ranks units by relevance | yes (BM25, two fields) | no (term count within found documents) | yes, if Community serves it (not verified) |
| Exact total, deep pages | yes (engine) | exhaustive, grows with hits | yes, per embedded object |
| Same answers in light mode | yes (unit rows) | yes | yes, if light mode uses unit rows |
| Index size | +1 record per unit, head repeated | none | one record per document, larger |
| Port surface | `HitUnit`, `PageRequest`, `SearchPage` | none | the same as A |

**Synthesis:** the **port** is A's: `HitUnit`, paging and counts behind `CorpusSearch`, the same in both engines.
How the MongoDB adapter lays out units, unit records (A) or nested segments with `returnScope` (C), is an adapter
choice for the colleague, settled by M-1 (`storage-alternatives.md`); light mode uses unit rows either way. From B the
design takes the locator for highlighting inside the unit and its context (engine-neutral, already fuzzy-aware).
B alone is rejected for its exhaustive totals. The architect skill asks for parallel candidate runners; the
brief capped helpers, so the shapes were drafted here, screened against `design-red-flags.md` (A adds one
parameter to a deep port; the unit rule comes from the corpus's rules, not from RG; the texts come from one
builder, RF-3) and reviewed in one sol-loop round.

## Seams: types and signatures

```python
# content/search/ports.py
class UnitScope(StrEnum):
    WITH_CONTEXT = "with_context"   # unit text and its context count (default)
    UNIT_ONLY = "unit_only"

@dataclass(frozen=True, slots=True)
class HitUnit:
    """What one hit is. `segment_type=None`: the document, as today."""
    segment_type: str | None = None
    scope: UnitScope = UnitScope.WITH_CONTEXT

@dataclass(frozen=True, slots=True)
class PageRequest:
    offset: int
    limit: int

@dataclass(frozen=True, slots=True)
class TotalCount:
    value: int
    exact: bool                      # False: "at least value" (a cheap lower bound)

@dataclass(frozen=True, slots=True)
class DocumentMatch:                 # existing type, one field added
    corpus_version: CollectionVersionRef
    document: VersionRef
    document_key: str
    score: float
    unit_path: SegmentPath | None = None   # None: a document hit

@dataclass(frozen=True, slots=True)
class SearchPage:
    matches: tuple[DocumentMatch, ...]
    total: TotalCount

class CorpusSearch(Protocol):
    @property
    def description(self) -> SearchEngineDescription: ...   # features gain UNITS once both engines have them
    async def search(
        self, corpora: Sequence[SearchedCorpus], query: SearchQuery, *,
        unit: HitUnit, segment_type: str | None, page: PageRequest,
        restriction: DocumentRestriction | None = None,
    ) -> SearchPage: ...
    async def unit_types(self, corpus: SearchedCorpus) -> tuple[str, ...]: ...

# content/search/segment_texts.py  (RF-3 extended: the one builder both engines index)
@dataclass(frozen=True, slots=True)
class IndexedUnit:
    segment_path: SegmentPath | None          # None: the document record
    unit_type: str | None
    texts: tuple[str, ...]                    # the unit's own pieces (a phrase stays in one)
    context_texts: tuple[str, ...]            # once-only segments on its way up
    texts_by_type: Mapping[str, tuple[str, ...]]

def indexed_units(document: CorpusDocument) -> Iterator[IndexedUnit]: ...   # the document, then each unit

# content/search/matching.py  (spans replace the [ ] marks, B-6)
@dataclass(frozen=True, slots=True)
class HitText:
    segment: SegmentPath | None
    text: str                                 # the excerpt shown
    matches: tuple[tuple[int, int], ...]      # character spans within `text`

def locate_unit(document: CorpusDocument, unit: SegmentPath, query: SearchQuery,
                scope: UnitScope) -> tuple[HitText, tuple[HitText, ...]]: ...   # unit, context

# kernel/persistence/documents.py  (the kernel's MongoDB seam; readiness keeps exact counts)
@dataclass(frozen=True, slots=True)
class SearchCount:
    value: int
    exact: bool

async def search(self, index: str, operator: Document, *, offset: int, limit: int,
                 fields: Sequence[str]) -> list[Document]: ...           # adds $skip
async def search_count(self, index: str, operator: Document, *,
                       exact_up_to: int | None = None) -> SearchCount: ...  # None: total (readiness)

# content/services/corpus/corpus_search.py  (defaults keep today's callers working)
async def search(self, corpus_versions, query: str, *, segment_type: str | None,
                 limit: int, offset: int = 0, unit: HitUnit = HitUnit(),
                 attached: AttachedFilter | None = None,
                 target: SearchTarget = SearchTarget.TEXT) -> CorpusSearchResult: ...
```

**Rules for `segment_type` and `UnitScope`:**

- Document hits (`unit.segment_type is None`): `segment_type` keeps its meaning (F141: search only in heads) and
  still picks which labels count for the attached filter (`attached.py:240-262`); `unit.scope` is ignored.
- Unit hits: `segment_type` must be `None`; anything else is refused with `invalid_value`, naming the field.
  `unit.scope` says whether the context's text counts. The attached filter counts labels from any segment of the
  document until RS-6 brings unit-level labels.

**Identity of a match:** corpus version + document version + `unit_path`. Fusion keys on all three
(`rank_fusion.py:32` keys on corpus version and document today, which would merge a document's units); the
service deduplicates on the same triple; the web app's row key and its open address carry the unit path
(`CorpusSearch.tsx:95-97` keys rows by document version and opens with `segmentPath: null` today).

**API:** `GET /projects/{p}/search?query=&unit=&unit_scope=&offset=&limit=&…` returns `total`, `total_exact`,
`has_next`, and per hit `unit` (segment reference or null), `text` and `context` as `{segment, text, matches}`.
`GET /projects/{p}/search/units?corpus=` lists the unit types for the chooser.

**Callers to migrate in the same steps:** the agents' `search_corpus` tool (`api/mcp/tools/corpus.py:236`) keeps
`limit` (offset 0, document hits) and reads a plain excerpt instead of `snippet`; `CorpusSearchHit`
(`content/domain/documents.py:98`) gains `text`, `context` and the result a `total`. The library search keeps its
bracketed snippet (`features/search/library/LibraryHitDetail.tsx:10`) until it moves to spans too (RS-4);
`snippetParts.ts` goes only after both.

## How a hit is identified, ranked, highlighted, paged and counted

- **Identified:** `SegmentRef` = document version + `SegmentPath` (`kernel/refs.py:233-237`), plus the corpus
  version (see "Identity of a match"). Stable for a document version; the path (`subentry.3`) survives a new
  version that doesn't re-cut.
- **Ranked:** (1) a whole-query key match first (S-1, unchanged; in unit mode the keyed document shows as a
  document hit); (2) the engine's BM25 over unit and context fields with the context weight; (3) light mode fuses
  corpora by reciprocal rank, as for documents. Known risk, to measure in M-1 (`storage-alternatives.md`): a head
  repeated in each unit record counts once per unit in the context field's statistics, so head words look
  commoner than they are. The weight dampens it; the nested layout (Shape C) would avoid it.
- **Paged over the merged sequence:** the result is `k` key hits, then the engine's hits without those
  documents. For a page `[offset, offset + limit)` the service asks the engine for `offset' = max(0, offset - k)`
  and `limit + k` hits (so dropping duplicates of key hits can't leave a gap), then cuts the merged sequence.
  `k` is at most a few (one per key form and corpus, `corpus_search.py:194-219`).
- **Counted over the merged sequence:** `total = engine total + k - overlap`, where `overlap` counts key hits the
  engine also finds (checked with `text_matches` on the `k` documents); a key-only result has `total = k`.
- **Highlighted:** the locator marks spans in the unit's text and in each context segment, fuzzy words included;
  the snippet is the unit's text (cut to `SNIPPET_WORDS` around its first match) and the context in one line.
- **Paged:** `offset` and `limit`, up to `content.maximum_search_offset` (new setting, default 1,000), so deep
  pages stay bounded in light mode's fusion (each corpus file returns `offset + limit`).
- **Engine counts:** MongoDB: `$searchMeta` count through the kernel's `search_count`, which today always asks
  for `total` and reads `count.total` (`kernel/persistence/mongo.py:223-231`); it gains `exact_up_to` and returns
  `SearchCount`, asking `lowerBound` with that threshold (`content.search_exact_count_limit`, new setting) and
  reading the matching field. Version readiness keeps calling it without a threshold. SQLite: `count(*)` over
  the `MATCH` per file, summed. The UI shows "1,234 Treffer" or "mehr als 1,000".
- **Filters:** first version: the attached-data filter stays per document; a unit passes when its document
  passes. Next (RS-6): labels placed in the unit or its context, which needs the label's segment path in
  `LabelPlace` (`content/search/attached.py:111-118` has only the type).

## One search, both engines (ADR-0034)

Shape A keeps D1 (one operation, one syntax), D2 (the engine is a setting) and D4 (several corpora). It amends
D1's "AND works at document level": **AND works at the hit unit's level; the document is the default unit.**
That needs Johannes's acceptance (an ADR amendment, Proposed). Both adapters store `IndexedUnit` records from the
one builder; the suite keeps running every case on both engines (`server/tests/content/search/conftest.py:36`).

## UI (IM-DOCUMENTS search)

- A chooser beside the segment scope: "Treffer: Dokumente | <unit type's label>", labels from the corpus's own
  segment labels (the corpus-specific labels Johannes asked for, "Head = Kopf"). Its default is a project setting,
  `search.default_hit_unit` (document by default): it depends on the project, so it is a setting.
- A unit hit shows the full key (F139), the context in a muted line, the unit's text with highlights; consecutive
  hits of one document sit under one key.
- Clicking opens the whole document in a new tab, focused on the unit (F140, F27).
- "Mehr anzeigen" asks for the next offset; the count shows above the list.

## Build order

Each step ships on its own and keeps the rest working.

| ID | Step | Who (proposal) |
|---|---|---|
| RS-0 | Refactors RF-1 to RF-9 (audit) | DMW coder, before the colleague starts |
| RS-1 | `PageRequest`, `TotalCount`, `SearchPage` for document hits; the kernel's `search` with offset and `search_count` with `exact_up_to`; paging and totals over the merged sequence with key hits; "Mehr anzeigen" by offset; count shown (S-13). Callers keep working through the defaults | The colleague (port and engines) |
| RS-2 | `indexed_units` and unit storage in both engines (MongoDB layout A or C after M-1; light mode unit rows); `HitUnit` in the port; identity with `unit_path` through fusion and deduplication; refusal of `segment_type` with a unit | The colleague |
| RS-3 | Unit hits through the service and the API; `GET …/search/units`; the agents' `search_corpus` tool moved to the new hit fields | The colleague |
| RS-4 | Spans instead of `[` `]` for the corpus search and the library search; unit and context highlighted; `snippetParts.ts` removed after both | The colleague, with the web app owner |
| RS-5 | UI: unit chooser, unit hit card, grouping, project setting | web app owner |
| RS-6 | Label filter at unit level (`LabelPlace` with path) | module B owner |
| RS-7 | Partial words (S-4), decided for both engines: prefix (`word*` or bare-word prefix) in FTS5 and MongoDB, or the n-gram analyzer v1 uses | The colleague |
| RS-8 | Label with value (S-8): `label=value`, exact or containing, decided once | The colleague |
| RS-9 | Optional: v1's directives (S-14) as a parsed layer over the typed query and the filter, only if the colleague and Johannes want a second way in | The colleague, if decided |

## Proposed carry-over row

| ID | v1 source | Enters v2 as | How | Decided | Source |
|---|---|---|---|---|---|
| CO-17 | The colleague's search after CO-12: `legacy/dmw/datamodel-workflow` branch `feature/onboarding-documentation` at `4e80eb6b1` (`regest_search_parser.py`, `routes/regests.py:256-585`, `frontend/src/utils/searchQueryDirectives.ts`, `docs/fulltext_search.md`, `scripts/benchmark_fulltext_search.py`); `HisQu/MongoDBAPI` `feature/regest_search` at `d5b1e24` (`convert_query.py`, `ontologies.py:852-1235`) | **Ideas and test cases**: paging with totals (S-13) in the port; the benchmark (S-16) as `scripts/search_bench.py`; partial words (S-4) and label with value (S-8) as the colleague's next engine items; the ranking documentation (S-17) in the search guide | **Carried:** S-4, S-8, S-13, S-16, S-17. **Not carried:** the `constant` score (S-6): equal scores make the order arbitrary, and #167 asks ranking by the text; the summed text and label scores (S-9): #167 asks labels as a Boolean filter; counting by loading every ID of a collection (`RG_raw.py:232`) and paging in Python (`ontologies.py:1235`): the engine counts and pages; directives (S-14) for now: one smart field and visible filters (F135, F141); the colleague may propose them (RS-9) | proposed, awaiting Johannes | this design; [inventory.md](inventory.md) |

## What is Johannes's to decide

1. **J-1 · The shape and the ADR amendment.** (a) A's port, AND at the hit unit's level, units derived from the
   corpus's rules, document hits the default; MongoDB's layout (A or C) left to the colleague after M-1. **Recommended.** (b) Shape B now, A later: cheaper now, but no
   counts or relevance at scale. (c) Documents only, as today.
2. **J-2 · Who builds it.** (a) A DMW coder does RS-0 first, the colleague builds RS-1 to RS-4 and RS-7/RS-8 in v2, the
   web app owner RS-5. **Recommended:** matches "so i can let him work on v2 for this" and D-16's "Later engine
   changes are the colleague's". (b) A DMW coder builds RS-1 to RS-5, the colleague reviews and owns the engine afterwards.
3. **J-3 · The engine question** is separate and follows a measurement: see `storage-alternatives.md`.
4. **J-4 · Units in corpora whose segments come from the input.** (a) The unit type is chosen at search time and
   its context is only the ordinal-less first children on its way up; no format change. **Recommended for now.**
   (b) `dmw-segmentation/1` gains an optional declaration of unit and context types (a stored-format change).
   Corpora cut by rules (RG) need neither.

Decided here as provisional, reversible defaults (tell, not ask): a head word matches every pair of its vita,
weighted below a match in the subentry ("Paaren aus Head + Subentry"; whether the weight orders them reliably is
measured); document hits stay the default unit, as a project setting; a unit hit opens the whole document (F140).

## Not verified

- The analyzer behind v1's partial words (index `regest_raw_search` is defined outside both repositories).
- The size and build time of unit records in either engine (M-1 measures them).
- `returnScope`, `hasRoot` and highlighting with them on Community `mongot` 1.70.5 (Shape C).
- Whether head repetition skews BM25 enough to matter (M-1's probe set with known-good pairs).
