"""The search's ranking order, in one place (content.md D-16; the search guide,
`docs/components/content-search.md`, lists the same order).

- R-1 · The engine's BM25 orders the documents whose text matches: MongoDB Search
  (`mongo_query.py` has its analyzer) or light mode's FTS5 rank (`sqlite_corpus_search.py`).
  With `constant` scoring, equal scores keep the engine's order, as in v1.
- R-2 · Light mode searches each corpus in its own file and merges the lists by
  reciprocal rank (`fuse_by_reciprocal_rank`); MongoDB Search ranks all corpora in one index.
- R-3 · The documents a key names come first (`keys_first`).
- R-4 · A search in statements orders documents by matched terms (`most_matched_first`).
- R-5 · Within a hit, the segment shown is the one holding most terms
  (`matching.locate_hit`).
- R-6 · A unit hit (#218) matches in its own text or its context; a match in its own text
  scores higher than one only in the context, a preference, not a strict order: MongoDB
  Search scores the query on the unit's own text again (`mongo_query.corpus_operator`),
  light mode weighs its columns (`sqlite_corpus_search._UNIT_WEIGHTS`). Built
  provisionally, to be measured.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content.domain.documents import CorpusSearchHit
    from dmw.content.search.ports import DocumentMatch
    from dmw.kernel.refs import VersionRef

RECIPROCAL_RANK_CONSTANT: Final = 60


def fuse_by_reciprocal_rank(
    ranked_lists: Sequence[Sequence[DocumentMatch]], *, offset: int = 0, limit: int
) -> list[DocumentMatch]:
    """R-2: the best `limit` hits after the first `offset` of several ranked lists, each
    holding at least `offset + limit` where it has them; a single list is that page already
    and keeps its order and its scores. A hit is its corpus version, document and unit.
    Reciprocal rank fusion (Cormack, Clarke and Büttcher, SIGIR 2009): a
    document scores `1 / (k + rank)` in each list it appears in, summed; `k = 60` as in the
    paper. BM25 scores of different indexes are not comparable, so only ranks are used. With
    one document per list, the merge takes every list's first before any list's second; ties
    keep the order of the lists, then of the documents."""
    if len(ranked_lists) == 1:
        return list(ranked_lists[0][:limit])
    fused: dict[tuple[str, str, str], tuple[float, int, DocumentMatch]] = {}
    for list_index, ranked in enumerate(ranked_lists):
        for rank, match in enumerate(ranked, start=1):
            key = (str(match.corpus_version), str(match.document), str(match.unit_path))
            score = 1 / (RECIPROCAL_RANK_CONSTANT + rank)
            earlier = fused.get(key)
            fused[key] = (
                (earlier[0] + score, earlier[1], earlier[2])
                if earlier is not None
                else (score, list_index * 1_000_000 + rank, match)
            )
    ordered = sorted(fused.values(), key=lambda entry: (-entry[0], entry[1]))
    return [replace(match, score=score) for score, _, match in ordered[offset : offset + limit]]


class _Located(Protocol):
    @property
    def document(self) -> VersionRef: ...


def keys_first[Found: _Located](keyed: Sequence[Found], found: Iterable[Found]) -> list[Found]:
    """R-3: the documents a key names first, then the strategy's own, without those again."""
    named = {each.document for each in keyed}
    return [*keyed, *(each for each in found if each.document not in named)]


def most_matched_first(hits: Iterable[CorpusSearchHit]) -> list[CorpusSearchHit]:
    """R-4: the statement search's hits, whose score is their matched terms: most first,
    then by key."""
    return sorted(hits, key=lambda hit: (-hit.score, hit.document_key))
