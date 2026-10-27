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


def rank_items(
    query: str, items: Iterable[DiscoverableItem], *, limit: int
) -> tuple[RankedItem, ...]:
    """Query coverage weighted name 4, description 2, structured interface 1.

    An exact normalised name adds 4; ties use name and reference, never input order.
    Empty/punctuation-only queries and zero-overlap items return no results.
    """
    wanted = tokens(query)
    if not wanted or limit < 1:
        return ()
    ranked: list[RankedItem] = []
    for item in items:
        score = (
            4 * len(wanted & tokens(item.name))
            + 2 * len(wanted & tokens(item.description))
            + len(wanted & tokens(compact_json_text(item.details)))
        ) / len(wanted)
        if normalise(query) == normalise(item.name):
            score += 4
        if score:
            ranked.append(RankedItem(item, score))
    ranked.sort(key=lambda hit: (-hit.score, hit.item.name.casefold(), str(hit.item.reference)))
    return tuple(ranked[:limit])
