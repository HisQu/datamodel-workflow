"""What a reader of a reading round judges (the owner, 15 Dec: "the claims get the claim error
types, the mentions the mention error types and the entities the entity error types"): each unit
as the project's view lays it out, so the round reads like the viewer. One criterion, the view's:
the server reads the same profile the reader's page draws from."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.data.knowledge.domain.reading_rounds import (
    StatementVerdict,
    applying_error_types,
    part_error_types,
)
from dmw.data.knowledge.graphs.ntriples import read_ntriples
from dmw.kernel.rdf import Iri
from dmw.kernel.rdf_vocabularies import RDF_TYPE

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from dmw.data.knowledge.domain.facts import RecordedStatement

Triple = tuple[str, str, str | None]
"""A statement's triple: its subject, its predicate and the IRI it gives, `None` for a literal."""


class ReadingUnit(StrEnum):
    ENTITY = "entity"
    MENTION = "mention"
    CLAIM = "claim"


@dataclass(frozen=True, slots=True)
class UnitShapes:
    """What the project's view lays out: the properties by which a statement asserts what it is
    about (its claim cards), the classes of its entity groups, its mention classes, and its
    evidence classes."""

    claims: frozenset[str]
    entities: frozenset[str]
    mentions: frozenset[str]
    evidence: frozenset[str] = frozenset()
    kinds: frozenset[str] = frozenset()
    """The view's `kind_properties`: where one gives an individual a term, that term is among its
    classes too, as the view reads it."""


def statement_triples(statement: RecordedStatement) -> list[Triple]:
    """A statement's triples as IRIs, the object `None` where it is a literal."""
    return [
        (subject.value, predicate.value, value.value if isinstance(value, Iri) else None)
        for subject, predicate, value in map(read_ntriples, statement.triples)
    ]


def unit_kind(
    triples: Sequence[Triple], typed: Mapping[str, frozenset[str]], shapes: UnitShapes
) -> ReadingUnit | None:
    """A statement's unit, by its triples and the classes (with their superclasses) of what it
    types: a claim asserts content where the viewer reads it, at the first of its subjects that is
    no evidence and that none of its other triples names (the regest view's `nestSaid`); a
    statement whose first such subject says something else, such as an event that ends a
    holding, is no claim card there and none here. An entity's own statement types an entity of
    a group, or, holding a mention, one that is no evidence (the viewer's "Weitere"); a statement
    that types only mentions is a mention. Any other (a relation, a date, a text's record) is
    shown on its entity's card or its text, and is not judged on its own. A view that lays out no
    claim cards numbers every statement, as the viewer does without one: each is a claim."""
    if not shapes.claims:
        return ReadingUnit.CLAIM
    said = [s for s, _, _ in triples if not typed.get(s, frozenset()) & shapes.evidence]
    named = {value for s, _, value in triples if s in said and value is not None and value != s}
    root = next((s for s in said if s not in named), None)
    if any(s == root and p in shapes.claims for s, p, _ in triples):
        return ReadingUnit.CLAIM
    mentioned = any(classes & shapes.mentions for classes in typed.values())
    other = any(not classes & (shapes.mentions | shapes.evidence) for classes in typed.values())
    if any(classes & shapes.entities for classes in typed.values()) or (mentioned and other):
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
    typed = _types((triple for triples in numbered.values() for triple in triples), shapes.kinds)
    with_above = {
        subject: frozenset(kinds.union(*(above(kind) for kind in kinds)))
        for subject, kinds in typed.items()
    }
    found = Offers({}, {}, {})
    for number, triples in numbered.items():
        own = {subject: with_above[subject] for subject in _types(triples, shapes.kinds)}
        unit = unit_kind(triples, own, shapes)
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


def unit_counts(found: Offers) -> dict[ReadingUnit, int]:
    """How many units of each kind a reader judges in one document: its statements' units, and
    each mention an entity's statement holds."""
    counts = Counter(found.units.values())
    counts[ReadingUnit.MENTION] += sum(len(parts) for parts in found.parts.values())
    return {unit: count for unit, count in counts.items() if count}


def judged_units(
    verdicts: Iterable[StatementVerdict], units: Mapping[int, Mapping[int, ReadingUnit]]
) -> dict[int, dict[str, dict[ReadingUnit, int]]]:
    """By item and annotator, the units judged of each kind; "cannot judge" counts, as their
    verdict. A verdict on a statement judged as no unit counts nowhere."""
    judged: dict[int, dict[str, dict[ReadingUnit, int]]] = {}
    for verdict in verdicts:
        unit = (
            ReadingUnit.MENTION if verdict.part else units.get(verdict.item, {}).get(verdict.number)
        )
        if unit is not None:
            counts = judged.setdefault(verdict.item, {}).setdefault(verdict.annotator, {})
            counts[unit] = counts.get(unit, 0) + 1
    return judged


def _types(triples: Iterable[Triple], kinds: frozenset[str]) -> dict[str, set[str]]:
    """Each individual's classes, as `triples` type it or state its kind by one of `kinds`."""
    found: dict[str, set[str]] = {}
    for subject, predicate, value in triples:
        if (predicate == RDF_TYPE.value or predicate in kinds) and value is not None:
            found.setdefault(subject, set()).add(value)
    return found
