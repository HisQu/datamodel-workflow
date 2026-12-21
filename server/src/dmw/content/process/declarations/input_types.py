"""What an input's types tell the web app beyond fitting (ADR-0032 D8): how each accepted
type's value is entered, chosen and shown (`presentations.py` decides), and the item kinds whose
versions may fill it, which its picker offers. Both come from the type model the input is fitted
in; neither widens what fits (`fitting.py` decides that). Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.process.datatypes.base_types import REPRESENTATIONS
from dmw.content.process.datatypes.presentations import (
    ResolvedPresentation,
    TypePresentation,
    type_presentation,
)
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.declarations.step_declarations import ROUTE_TYPE
from dmw.content.process.graph.item_classes import KIND_CLASSES
from dmw.content.process.graph.item_terms import stored_kind_classes
from dmw.content.process.value_kinds import ValueKind

if TYPE_CHECKING:
    from dmw.content.process.datatypes.type_model import TypeLineage, TypeModel
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.content.project.item_kinds import ProjectItemKind


def lineages_of(declaration: InputDeclaration, types: TypeModel) -> tuple[TypeLineage, ...]:
    """Each type the input accepts with every data type it extends, in the order of
    `accepts`: the views are chosen by these, and nothing is fitted by them."""
    return tuple(types.lineage(reference.type) for reference in declaration.accepts)


def presentations_of(
    declaration: InputDeclaration, types: TypeModel
) -> tuple[TypePresentation, ...]:
    """How each accepted type's value is entered, chosen and shown, in the order of `accepts`
    (ADR-0032 D8): what the web app renders, by name."""
    return tuple(type_presentation(lineage) for lineage in lineages_of(declaration, types))


def route_pick() -> ResolvedPresentation | None:
    """How an agent step's LLM route is chosen (ADR-0032 D8, F106): the core's pick view of
    `ROUTE_TYPE`, which the Thread's settings fill, not an input."""
    return type_presentation(core_types().lineage(ROUTE_TYPE)).pick


def held_item_kinds(
    declaration: InputDeclaration, types: TypeModel
) -> frozenset[ProjectItemKind] | None:
    """The item kinds a change-set input says it holds (`holds`): a kind one of whose
    classes (`stored_kind_classes`) is a held class or extends one; `None` when it names
    none, which holds any (G-C1)."""
    held = [iri for reference in declaration.accepts for iri in reference.holds]
    if not held:
        return None
    return frozenset(
        kind
        for kind in KIND_CLASSES
        if any(types.is_a(found.value, iri) for found in stored_kind_classes(kind) for iri in held)
    )


def item_kinds_of(declaration: InputDeclaration, types: TypeModel) -> tuple[ProjectItemKind, ...]:
    """The item kinds whose versions may fill one item of the input: a kind one of whose
    classes (`stored_kind_classes`) is an accepted type or extends it, or a kind an
    accepted project type extends (a review Workflow is a Workflow). Whether a version of
    the kind carries the project type is checked on the version when the step runs
    (`value_types._fits_item`)."""
    wanted = [
        reference.type
        for reference in declaration.accepts
        if not reference.many
        and (base := types.base_of(reference.type)) is not None
        and REPRESENTATIONS[base].value_kind is ValueKind.ITEM
    ]
    return tuple(
        kind
        for kind in KIND_CLASSES
        if any(
            types.is_a(found.value, iri) or types.is_a(iri, found.value)
            for found in stored_kind_classes(kind)
            for iri in wanted
        )
    )
