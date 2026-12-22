"""What the reading-round service (`reading_rounds.py`) takes and gives: a round's opening,
and a round or one of its items as one person reads it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.content.public.project import ClassParents
    from dmw.data.knowledge.domain.reading_rounds import (
        DocumentReading,
        LabelChoice,
        ReadingRound,
        RoundItem,
        RoundState,
        StatementVerdict,
        Visibility,
    )
    from dmw.data.knowledge.domain.reading_units import ReadingUnit, UnitShapes


class UnitClasses(Protocol):
    """What the round's error types attach to, read from the project's content (module B) by
    the caller: each label's ontology terms in a label list version, and a data-model version's
    class parents and what the view it binds lays out (`UnitShapes`)."""

    async def label_terms(self, label_list: str) -> Mapping[str, frozenset[str]]: ...

    async def class_parents(self, model: str) -> ClassParents: ...

    async def unit_shapes(self, model: str) -> UnitShapes: ...


@dataclass(frozen=True, slots=True)
class ItemRequest:
    """A document to read in a new round: one result (its document named or, when it has
    one, its own), or a vita assembled from its parts' results; its readers, or none to name
    the round's annotators."""

    sources: tuple[str, ...]
    document: str | None
    assembled: bool
    readers: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RoundOpening:
    title: str
    annotators: tuple[str, ...]
    """The readers of every document that names none."""
    items: tuple[ItemRequest, ...]
    error_types: LabelChoice
    comment_required_for: tuple[str, ...]
    slot_types: LabelChoice
    blind: bool


@dataclass(frozen=True, slots=True)
class RoundView:
    """A round as one person is told of it, and nothing of it beside that: whoever serves it
    serves this whole. Documents are named by their numbers in the round, which never move."""

    round_id: str
    project_id: str
    title: str
    error_types: LabelChoice
    comment_required_for: tuple[str, ...]
    slot_types: LabelChoice
    blind: bool
    state: RoundState
    opened_at: datetime
    closed_at: datetime | None
    leads: tuple[str, ...]
    annotators: tuple[str, ...]
    """Who leads and who reads, for a lead and who manages it; a reader finds themselves alone."""
    documents: dict[int, RoundItem]
    """Those they are told of (`told_items`)."""
    visibility: Visibility
    opened: frozenset[int]
    """The documents they open: `judged`, `units` and `erased` speak of these alone."""
    judged: dict[int, dict[str, dict[ReadingUnit, int]]]
    """By document and annotator: units judged by kind, a lead's view of everyone's, else their
    own; none without classes."""
    units: dict[int, dict[ReadingUnit, int]]
    """By document: its units of each kind now; none once a result of it was erased."""
    parts: dict[int, str]
    """By document: what it reads, the segment its result's Run was about, else the document."""
    erased: frozenset[int]
    """The documents a result of which was erased since the round opened."""
    may_delete: bool
    """`by_right`, and the round holds no verdict and no comment yet."""
    by_right: bool
    """The person holds the project's right to run reading rounds, so manages the round."""


@dataclass(frozen=True, slots=True)
class ItemView:
    """One item as one person reads it: the verdicts as they are now, and the readings they see."""

    reading_round: ReadingRound
    item: int
    verdicts: tuple[StatementVerdict, ...]
    readings: tuple[DocumentReading, ...]
    reader_numbers: dict[str, int]
    """The place among the round's readers of each person named here who still reads in it, so
    that everyone means the same person by a number; for a lead, every reader's."""
    applying: dict[int, tuple[str, ...]]
    """By statement number: the error types that apply to it, in the list's order."""
    parts: dict[int, dict[str, tuple[str, ...]]]
    """By statement number: the mentions an entity's own statement holds, each judged on its own,
    by IRI, with the error types that apply to it."""
    units: dict[int, ReadingUnit]
    """By statement number: what a reader judges it as; a statement without one is not judged."""
