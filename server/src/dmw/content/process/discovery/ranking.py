"""Deterministic lexical ranking; no models, external services or corpus assumptions."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pydantic import JsonValue

    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.kernel.refs import VersionRef


def tokens(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


def normalise(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def similarity(left: str, right: str) -> float:
    """Token Dice similarity. Empty descriptions never suggest a duplicate."""
    first, second = tokens(left), tokens(right)
    return 2 * len(first & second) / (len(first) + len(second)) if first and second else 0.0


@dataclass(frozen=True, slots=True)
class DiscoverableItem:
    reference: VersionRef
    kind: ProjectItemKind
    name: str
    description: str
    details: dict[str, JsonValue]
    content_digest: str
    executable_digest: str | None
    text: str = ""
    """The body the library search reads beyond name and description: an artifact's
    content, a prompt's text."""


@dataclass(frozen=True, slots=True)
class RankedItem:
    item: DiscoverableItem
    score: float


@dataclass(frozen=True, slots=True)
class FieldMatches:
    """How many of a query's distinct terms each field of an item holds."""

    name: int
    description: int
    interface: int
    body: int = 0
    """An artifact's content or a prompt's text; only the library search reads it."""


def weighted_score(matches: FieldMatches, *, wanted: int, exact_name: bool) -> float:
    """Query coverage weighted name 4, description 2, interface and body 1; an exact
    normalised name adds 4. `wanted` counts the query's distinct terms."""
    score = (4 * matches.name + 2 * matches.description + matches.interface + matches.body) / wanted
    return score + 4 if exact_name else score


def ranking_order(item: DiscoverableItem, score: float) -> tuple[float, str, str]:
    """Best first; ties by name, then reference, never input order."""
    return (-score, item.name.casefold(), str(item.reference))


def rank_items(
    query: str, items: Iterable[DiscoverableItem], *, limit: int
) -> tuple[RankedItem, ...]:
    """Items sharing words with `query`, by `weighted_score`.

    Empty/punctuation-only queries and zero-overlap items return no results.
    """
    wanted = tokens(query)
    if not wanted or limit < 1:
        return ()
    ranked: list[RankedItem] = []
    for item in items:
        matches = FieldMatches(
            name=len(wanted & tokens(item.name)),
            description=len(wanted & tokens(item.description)),
            interface=len(wanted & tokens(compact_json_text(item.details))),
        )
        score = weighted_score(
            matches, wanted=len(wanted), exact_name=normalise(query) == normalise(item.name)
        )
        if score:
            ranked.append(RankedItem(item, score))
    ranked.sort(key=lambda hit: ranking_order(hit.item, hit.score))
    return tuple(ranked[:limit])
