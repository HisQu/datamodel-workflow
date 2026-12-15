"""What a reader of a reading round judges (the owner, 15 Dec: "the claims get the claim error
types, the mentions the mention error types and the entities the entity error types"): each unit
as the project's view lays it out, so the round reads like the viewer. One criterion, the view's:
the server reads the same profile the reader's page draws from."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.data.knowledge.domain.reading_rounds import applying_error_types, part_error_types
from dmw.kernel.rdf_vocabularies import RDF_TYPE

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Mapping, Sequence

Triple = tuple[str, str, str | None]
"""A statement's triple: its subject, its predicate and the IRI it gives, `None` for a literal."""


class ReadingUnit(StrEnum):
    ENTITY = "entity"
    MENTION = "mention"
    CLAIM = "claim"


@dataclass(frozen=True, slots=True)
class UnitShapes:
    """What the project's view lays out: the properties by which a statement asserts what it is
    about (its claim cards), the classes of its entity groups, and its mention classes."""

    claims: frozenset[str]
    entities: frozenset[str]
    mentions: frozenset[str]


def unit_kind(
    predicates: Collection[str], typed: Mapping[str, frozenset[str]], shapes: UnitShapes
) -> ReadingUnit | None:
    """A statement's unit, by its predicates and the classes (with their superclasses) of what it
    types: a claim asserts content; an entity's own statement types an entity of a group; a
    statement that types only mentions is a mention. Any other (a relation, a date, a text's
    record) is shown on its entity's card or its text, and is not judged on its own."""
    if shapes.claims.intersection(predicates):
        return ReadingUnit.CLAIM
    if any(classes & shapes.entities for classes in typed.values()):
        return ReadingUnit.ENTITY
    if typed and all(classes & shapes.mentions for classes in typed.values()):
        return ReadingUnit.MENTION
    return None


@dataclass(frozen=True, slots=True)
class Offers:
    """By statement number: the error types that apply to it as a whole, those that apply to each
    mention it holds if it is an entity's own statement (each judged on its own), and its unit."""

    whole: dict[int, tuple[str, ...]]
    parts: dict[int, dict[str, tuple[str, ...]]]
    units: dict[int, ReadingUnit]


def offers(
    numbered: Mapping[int, Sequence[Triple]],
    terms: Mapping[str, frozenset[str]],
    above: Callable[[str], Iterable[str]],
    shapes: UnitShapes,
    statement_class: str,
) -> Offers:
    """A statement's units are its subjects' types other than the mentions it holds, as the
    document types them, their superclasses, and the project's statement class; a mention's are
    its own types and theirs. A list whose labels attach to nothing applies whole everywhere."""
    typed = _types(triple for triples in numbered.values() for triple in triples)
    with_above = {
        subject: frozenset(kinds.union(*(above(kind) for kind in kinds)))
        for subject, kinds in typed.items()
    }
    found = Offers({}, {}, {})
    for number, triples in numbered.items():
        own = {subject: with_above[subject] for subject in _types(triples)}
        unit = unit_kind({predicate for _, predicate, _ in triples}, own, shapes)
        if unit is not None:
            found.units[number] = unit
        kinds = {subject: with_above.get(subject, frozenset()) for subject, _, _ in triples}
        held = {
            s for s, kind in kinds.items() if unit is ReadingUnit.ENTITY and kind & shapes.mentions
        }
        rest = frozenset().union(*(kind for s, kind in kinds.items() if s not in held))
        attached = any(terms.values())
        found.whole[number] = (
            applying_error_types(terms, rest | {statement_class}) if attached else tuple(terms)
        )
        offered = {s: part_error_types(terms, kinds[s]) for s in sorted(held)}
        found.parts[number] = {s: keys for s, keys in offered.items() if keys}
    return found


def _types(triples: Iterable[Triple]) -> dict[str, set[str]]:
    """Each individual's classes, as `triples` type it."""
    found: dict[str, set[str]] = {}
    for subject, predicate, value in triples:
        if predicate == RDF_TYPE.value and value is not None:
            found.setdefault(subject, set()).add(value)
    return found
