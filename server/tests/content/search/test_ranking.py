"""How light mode merges the ranked lists of several corpora (content.md D-16): by reciprocal
rank with k = 60, since BM25 scores of different files are not comparable."""

from __future__ import annotations

from dmw.content.search.ports import DocumentMatch
from dmw.content.search.rank_fusion import fuse_by_reciprocal_rank
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

_FIRST = CollectionVersionRef(CollectionId.generate(), GitObjectId("1" * 40))
_SECOND = CollectionVersionRef(CollectionId.generate(), GitObjectId("2" * 40))


def _match(corpus: CollectionVersionRef, key: str, score: float) -> DocumentMatch:
    return DocumentMatch(corpus, VersionRef(ItemId.generate(), GitObjectId("3" * 40)), key, score)


def test_one_corpus_keeps_its_engines_order_and_scores() -> None:
    ranked = [_match(_FIRST, "a", 9.0), _match(_FIRST, "b", 4.0), _match(_FIRST, "c", 1.0)]
    assert fuse_by_reciprocal_rank([ranked], limit=2) == ranked[:2]


def test_several_corpora_take_each_first_before_any_second() -> None:
    first = [_match(_FIRST, "a1", 30.0), _match(_FIRST, "a2", 20.0), _match(_FIRST, "a3", 10.0)]
    second = [_match(_SECOND, "b1", 0.5), _match(_SECOND, "b2", 0.1)]

    fused = fuse_by_reciprocal_rank([first, second], limit=4)

    assert [(match.document_key, match.score) for match in fused] == [
        ("a1", 1 / 61),
        ("b1", 1 / 61),
        ("a2", 1 / 62),
        ("b2", 1 / 62),
    ]
