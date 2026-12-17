"""Spec: a reading round judges each unit as the project's view lays it out (the owner, 15 Dec:
"the claims get the claim error types, the mentions the mention error types and the entities the
entity error types"). Where the data states an entity's kind by a property the view names
(`kind_properties`, as a record of an entity states the kind its source claims for it), the round
reads that kind as the view does: the entity's statement is an entity of its group, and the error
types attached to its kind apply. Pure; fictional terms only."""

from __future__ import annotations

from typing import Final

from dmw.data import ReadingUnit, UnitShapes
from dmw.data.knowledge.domain.reading_units import offers
from dmw.kernel.rdf_vocabularies import RDF_TYPE

TERMS: Final = "http://example.invalid/fictional#"
TYPE: Final = RDF_TYPE.value
PROXY, PERSON, MENTION = f"{TERMS}Proxy", f"{TERMS}Person", f"{TERMS}Mention"
CLAIMED: Final = f"{TERMS}claimedKind"

# One entity's own statement: a record whose kind its source claims, with the mention that names it.
ENTITY_STATEMENT: Final = {
    1: (
        ("ada", TYPE, PROXY),
        ("ada", CLAIMED, PERSON),
        ("m0", TYPE, MENTION),
        ("m0", f"{TERMS}refersTo", "ada"),
    )
}
# "kind" is attached to the entity's kind, "span" to the mention, "other" to nothing.
TERMS_BY_KEY: Final = {
    "kind": frozenset({PERSON}),
    "span": frozenset({MENTION}),
    "other": frozenset[str](),
}


def _offered(kinds: frozenset[str]) -> tuple[ReadingUnit | None, tuple[str, ...]]:
    shapes = UnitShapes(
        frozenset({f"{TERMS}asserts"}), frozenset({PERSON}), frozenset({MENTION}), kinds=kinds
    )
    found = offers(ENTITY_STATEMENT, TERMS_BY_KEY, lambda _: (), shapes, f"{TERMS}Statement")
    return found.units.get(1), found.whole[1]


def test_a_kind_stated_by_the_views_kind_property_types_the_entity_for_its_error_types() -> None:
    unit, whole = _offered(frozenset({CLAIMED}))

    assert unit is ReadingUnit.ENTITY
    assert whole == ("kind", "other")


def test_without_the_kind_property_only_the_entitys_classes_count() -> None:
    _, whole = _offered(frozenset())

    assert whole == ("other",)
