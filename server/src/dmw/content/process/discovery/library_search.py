"""The library search: process items matched with DMW's one search syntax (F38).

A model version holds tens to hundreds of process items, so they are matched in memory
with the corpus search's matcher (`content/search/matching.py`), the same syntax and
folding, fuzzy words included, in both search modes. Ranking weighs where the terms occur
with `ranking.py`'s weights (the body, an artifact's content or a prompt's text, counts as
much as the interface).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.process.discovery.ranking import (
    FieldMatches,
    normalise,
    ranking_order,
    weighted_score,
)
from dmw.content.search.matching import (
    distinct_terms,
    matched_terms,
    text_matches,
    text_snippet,
)
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.domain.documents import SearchSnippet
    from dmw.content.process.discovery.ranking import DiscoverableItem
    from dmw.content.search.query import SearchQuery


@dataclass(frozen=True, slots=True)
class FoundItem:
    item: DiscoverableItem
    score: float
    snippet: SearchSnippet | None
    """The body around its first match; `None` if only the name or interface matched."""


def search_items(
    query: SearchQuery, query_text: str, items: Iterable[DiscoverableItem], *, limit: int
) -> tuple[FoundItem, ...]:
    """Items an alternative of `query` matches, best first; ties by name, then reference."""
    found: list[FoundItem] = []
    wanted = distinct_terms(query)
    for item in items:
        interface = compact_json_text(item.details)
        if not text_matches(query, [item.name, item.description, item.text, interface]):
            continue
        matches = FieldMatches(
            name=matched_terms(query, item.name),
            description=matched_terms(query, item.description),
            interface=matched_terms(query, interface),
            body=matched_terms(query, item.text),
        )
        score = weighted_score(
            matches, wanted=wanted, exact_name=normalise(query_text) == normalise(item.name)
        )
        found.append(FoundItem(item, score, text_snippet(query, item.text) if item.text else None))
    found.sort(key=lambda hit: ranking_order(hit.item, hit.score))
    return tuple(found[:limit])


def list_items(items: Iterable[DiscoverableItem], *, limit: int) -> tuple[FoundItem, ...]:
    """Every item, by name, then reference: the library search without words."""
    ordered = sorted(items, key=lambda item: ranking_order(item, 0.0))
    return tuple(FoundItem(item, 0.0, None) for item in ordered[:limit])
