"""Spec: a value a step run took, given back for a run of the step again (`as_given`; the
retry-basis package of #230/#231, the orchestrator's brief of 25 Nov, built provisionally,
awaiting acceptance). An item the server read in for an input of one item comes back as the
reference a person picks (R2-07), unless that reference would fit as text; a list of items
comes back as it is, which fits. A value the input takes anyway, the start's or else its
default, is not given back, but one that only equals the default while the start gave
another is. Pure; fictional values."""

from __future__ import annotations

from typing import Final

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.declarations.step_values import as_given
from dmw.content.process.value_kinds import ValueKind
from dmw.kernel.ids import ItemId
from tests.content.process.test_input_sources import _step

TYPES: Final = core_types()
REFERENCE: Final = f"{ItemId.generate()}@{'d' * 40}"
ITEM: Final = {"ref": REFERENCE, "kind": "artifact", "content": "A fictional note."}
ONE_ITEM: Final = InputDeclaration(
    name="feedback",
    accepts=(TypeRef.of_stored(ValueKind.ITEM),),
    required=True,
    label="Feedback",
    description="",
)


def _given(declaration: InputDeclaration, value: object, **earlier: object) -> object:
    return as_given(
        _step(declaration),
        declaration,
        value,  # type: ignore[arg-type]
        earlier=earlier,  # type: ignore[arg-type]
        workflow_default=None,
        types=TYPES,
    )


def test_an_item_read_in_comes_back_as_the_reference_a_person_picks() -> None:
    assert _given(ONE_ITEM, ITEM) == REFERENCE


def test_an_item_whose_reference_would_fit_as_text_stays_the_item() -> None:
    either = ONE_ITEM.model_copy(
        update={"accepts": (TypeRef.of_stored(ValueKind.TEXT), *ONE_ITEM.accepts)}
    )
    assert _given(either, ITEM) == ITEM


def test_a_list_of_items_comes_back_as_it_is() -> None:
    many = ONE_ITEM.model_copy(
        update={"accepts": (TypeRef.of_stored(ValueKind.ITEM).model_copy(update={"many": True}),)}
    )
    assert _given(many, [ITEM]) == [ITEM]


def test_a_value_the_input_takes_anyway_is_not_given_back() -> None:
    defaulted = ONE_ITEM.model_copy(
        update={"accepts": (TypeRef.of_stored(ValueKind.TEXT),), "default": "The default."}
    )
    assert _given(defaulted, "The default.") is None
    assert _given(defaulted, "The start's.", feedback="The start's.") is None
    assert _given(defaulted, "The default.", feedback="The start's.") == "The default."
    assert _given(defaulted, "Typed for the run.") == "Typed for the run."


def test_a_value_equal_only_in_python_is_given_back() -> None:
    """Review round 2, S6: as JSON, `0` is not the start's `false`."""
    either = ONE_ITEM.model_copy(
        update={"accepts": (TypeRef.of_base(BaseType.BOOLEAN), TypeRef.of_base(BaseType.INTEGER))}
    )
    assert _given(either, 0, feedback=False) == 0
