"""Merging the ranked results of several indexes into one list (content.md D-16).

Reciprocal rank fusion (Cormack, Clarke and Büttcher, SIGIR 2009): a document scores
`1 / (k + rank)` in each list it appears in, summed; `k = 60` as in the paper. BM25 scores
of different indexes are not comparable, so only ranks are used. With one document per
list, the merge takes every list's first before any list's second; ties keep the order of
the lists, then of the documents.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.search.ports import DocumentMatch

RECIPROCAL_RANK_CONSTANT: Final = 60


def fuse_by_reciprocal_rank(
    ranked_lists: Sequence[Sequence[DocumentMatch]], *, limit: int
) -> list[DocumentMatch]:
    """The best `limit` documents; a single list keeps its order and its scores."""
    if len(ranked_lists) == 1:
        return list(ranked_lists[0][:limit])
    fused: dict[tuple[str, str], tuple[float, int, DocumentMatch]] = {}
    for list_index, ranked in enumerate(ranked_lists):
        for rank, match in enumerate(ranked, start=1):
            key = (str(match.corpus_version), str(match.document))
            score = 1 / (RECIPROCAL_RANK_CONSTANT + rank)
            earlier = fused.get(key)
            fused[key] = (
                (earlier[0] + score, earlier[1], earlier[2])
                if earlier is not None
                else (score, list_index * 1_000_000 + rank, match)
            )
    ordered = sorted(fused.values(), key=lambda entry: (-entry[0], entry[1]))
    return [replace(match, score=score) for score, _, match in ordered[:limit]]
