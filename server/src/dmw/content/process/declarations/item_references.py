"""The item versions a value names, which the server reads in its place before a step runs
(F38; ADR-0032 D7): a reference a person picked or
typed, or the `ref` of an item value, alone or in a list. The classes a step's input is then
fitted by are the version's own, never the ones a value claims. Pure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.base_types import REPRESENTATIONS
from dmw.content.process.declarations.fitting import value_fits
from dmw.content.process.value_kinds import ItemValue, ValueKind, value_problems
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.declarations.item_reads import ItemRead
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.content.process.selectors import ItemValueSelector, LabelListSelector


def picked_reference(
    declaration: InputDeclaration, value: JsonValue, types: TypeModel
) -> VersionRef | None:
    """The version reference a person picked for an input of an item type, where the value
    does not fit as given, or the version an item value names: the server reads the item
    it names before the step runs, and refuses one it cannot find (F38), so the classes
    checked are the version's, not the ones a value claims. A plan counts it as given;
    `None` for any other value."""
    if not takes_one_item(declaration, types):
        return None
    if isinstance(value, dict) and not value_problems(ValueKind.ITEM, value):
        named = ItemValue.model_validate(value).ref
        return None if named is None else VersionRef.parse(named)
    if not isinstance(value, str):
        return None
    if value_fits(declaration, value, types):
        return None
    return _version_text(value)


def picked_annotation_set(
    declaration: InputDeclaration, value: JsonValue, types: TypeModel
) -> VersionRef | None:
    """The annotation set a person picked for an input that takes annotations (#230), by the
    version reference F38's picker sends: the server checks its fit and reads its annotations
    in its place before the step runs (`ExampleEligibility.annotation_set_value`). `None` for
    any other input or value, and for text an input that also takes text takes as given."""
    if not isinstance(value, str) or not _takes_annotations(declaration, types):
        return None
    return None if value_fits(declaration, value, types) else _version_text(value)


def takes_annotation_set(declaration: InputDeclaration, types: TypeModel) -> bool:
    """Whether a picked annotation set fills the input (#230): it takes annotations, and a
    version reference would not fit it as given, as text does, so `picked_annotation_set`
    reads every reference a person picks for it. The one rule the picker is offered by."""
    return _takes_annotations(declaration, types) and not value_fits(
        declaration, _A_VERSION_REFERENCE, types
    )


_A_VERSION_REFERENCE: Final = f"{'0' * 8}-0000-7000-8000-{'0' * 12}@{'0' * 40}"
"""The form of any version reference, for the types a reference text would fit."""


def _takes_annotations(declaration: InputDeclaration, types: TypeModel) -> bool:
    """Whether one of the input's types holds annotations."""
    return any(
        (base := types.base_of(reference.type)) is not None
        and REPRESENTATIONS[base].value_kind is ValueKind.ANNOTATIONS
        for reference in declaration.accepts
    )


def _version_text(value: str) -> VersionRef | None:
    try:
        return VersionRef.parse(value)
    except DmwError:
        return None


def listed_references(
    declaration: InputDeclaration, value: JsonValue, types: TypeModel
) -> tuple[VersionRef | None, ...] | None:
    """For a list given to an input that takes many items, the version each element names,
    which the server reads in its place as `picked_reference` does for one: an item value's
    `ref` always, a reference text only where the list does not fit as given (a list of
    text for an input that also takes text stays text). `None` per element that names
    none, and `None` for any other input or value."""
    if not isinstance(value, list) or not _takes_many_items(declaration, types):
        return None
    texts_are_references = not value_fits(declaration, value, types)
    return tuple(
        named_version(element, texts_are_references=texts_are_references) for element in value
    )


def named_version(element: JsonValue, *, texts_are_references: bool) -> VersionRef | None:
    """The version one value names where its input takes items: an item value's `ref`, or a
    reference text where texts are references; `None` for any other value."""
    if isinstance(element, dict) and not value_problems(ValueKind.ITEM, element):
        named = ItemValue.model_validate(element).ref
        return None if named is None else VersionRef.parse(named)
    if isinstance(element, str) and texts_are_references:
        try:
            return VersionRef.parse(element)
        except DmwError:
            return None
    return None


def as_picked(declaration: InputDeclaration, value: JsonValue, types: TypeModel) -> JsonValue:
    """An item value the server read in for an input of one item, as the version reference
    it names, which a person picks and the server reads again in its place
    (`picked_reference`, #230/#231 review R2-07); any other value as it is: a list of items,
    which fits as it is, and an item where its reference would fit as text instead."""
    named = picked_reference(declaration, value, types) if isinstance(value, dict) else None
    if named is None or picked_reference(declaration, str(named), types) is None:
        return value
    return str(named)


def _takes_many_items(declaration: InputDeclaration, types: TypeModel) -> bool:
    return any(
        reference.many
        and (base := types.base_of(reference.type)) is not None
        and REPRESENTATIONS[base].value_kind is ValueKind.ITEM
        for reference in declaration.accepts
    )


def takes_one_item(declaration: InputDeclaration, types: TypeModel) -> bool:
    """Whether the input takes one item version: one of its types has the item base
    (`ItemVersion`, or a class that extends it, such as a Workflow)."""
    return any(
        not reference.many
        and (base := types.base_of(reference.type)) is not None
        and REPRESENTATIONS[base].value_kind is ValueKind.ITEM
        for reference in declaration.accepts
    )


def item_read_version(value: JsonValue) -> VersionRef | None:
    """The version a value for a part read from one project item names, whatever else its input
    takes: what `item_read_selector` reads, so what the project is asked for first."""
    return named_version(value, texts_are_references=True)


def item_read_selector(
    read: ItemRead, input_name: str, value: JsonValue
) -> ItemValueSelector | LabelListSelector:
    """The selector of a part read from one project item as a run reads it with `value` for its
    input `input_name` (Q1 option A): pinned to the version the value names, an item value's or
    a reference's. A value that names none is refused (`INVALID_VALUE`), never read as the
    selector's own target."""
    version = item_read_version(value)
    if version is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A value for a part read from a project item must name the item's version.",
            details={"field": f"input_values.{input_name}", "rule": "item_version"},
        )
    return read.reading(version)
