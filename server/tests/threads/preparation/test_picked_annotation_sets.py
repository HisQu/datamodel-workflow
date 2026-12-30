"""Spec: #230 (design A, accepted by the orchestrator, 1 Dec): a person fills an annotations input
with a reviewed annotation set by its version; before the step runs, the Run asks module B whether
the set fits the documents the Run works on, and reads its annotations in its place. Module B
alone decides the fit; a refusal reaches the run as B gave it; a retry keeps the pick. In memory;
fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.process import (
    AgentStepDefinition,
    InputDeclaration,
    InputSource,
    TypeRef,
    ValueKind,
    core_types,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.domain.turn_entries import PlaceholderUse
from dmw.threads.preparation.picked_values import picked_values_read
from dmw.threads.preparation.prompt_filling import _read_from
from dmw.threads.preparation.retry_basis import _picked
from tests.threads.fictional_threads import annotation_step

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.turn_entries import TurnRequestedPayload
    from dmw.threads.preparation.turn_builder import TurnPlan

pytestmark = pytest.mark.asyncio

CONTENT: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)
CORPUS: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("d" * 40)
)
ENTRY: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("b" * 40))
PICKED: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40))
ANNOTATIONS: Final[list[JsonValue]] = [{"label": "Person", "quote": "Fictional Petent"}]


def _evidence() -> InputDeclaration:
    return InputDeclaration(
        name="evidence",
        accepts=(TypeRef.of_stored(ValueKind.ANNOTATIONS),),
        required=False,
        label="Annotated entries",
        description="",
    )


def _view() -> PathView:
    bindings = ThreadBindings(
        content_version=str(CONTENT), corpus_version=str(CORPUS), subject=str(ENTRY)
    )
    return cast("PathView", SimpleNamespace(bindings=bindings))


def _content(
    asked: list[tuple[CollectionVersionRef, VersionRef, frozenset[VersionRef]]],
) -> ContentModule:
    async def annotation_set_value(
        version: CollectionVersionRef, reference: VersionRef, subject: frozenset[VersionRef]
    ) -> JsonValue:
        asked.append((version, reference, subject))
        if reference != PICKED:
            raise DmwError(ErrorCode.INVALID_VALUE, "Refused.", details={"fit": "other_documents"})
        return ANNOTATIONS

    return cast(
        "ContentModule",
        SimpleNamespace(examples=SimpleNamespace(annotation_set_value=annotation_set_value)),
    )


async def _read(content: ContentModule, values: dict[str, JsonValue]) -> Mapping[str, JsonValue]:
    step = annotation_step(str(PICKED), str(ItemId.generate()), required=False).definition
    plan = cast("TurnPlan", SimpleNamespace(input_values=values, project_id=ProjectId.generate()))
    return await picked_values_read(
        content, step, (_evidence(),), plan, view=_view(), types=core_types()
    )


async def test_a_picked_set_is_read_as_its_annotations_for_the_runs_documents() -> None:
    asked: list[tuple[CollectionVersionRef, VersionRef, frozenset[VersionRef]]] = []

    read = await _read(_content(asked), {"evidence": str(PICKED)})

    assert read == {"evidence": ANNOTATIONS}
    assert asked == [(CONTENT, PICKED, frozenset({ENTRY}))]


async def test_a_set_module_b_refuses_stops_the_run_with_its_fit() -> None:
    other = VersionRef(item_id=ItemId.generate(), version=GitObjectId("a" * 40))

    with pytest.raises(DmwError) as refused:
        await _read(_content([]), {"evidence": str(other)})

    assert refused.value.details["fit"] == "other_documents"


async def test_annotations_given_as_a_list_stay_as_given() -> None:
    asked: list[tuple[CollectionVersionRef, VersionRef, frozenset[VersionRef]]] = []

    read = await _read(_content(asked), {"evidence": ANNOTATIONS})

    assert read == {"evidence": ANNOTATIONS}
    assert asked == []


async def test_a_turn_records_the_set_it_read_and_try_again_gives_the_set_back() -> None:
    """Sol r1 finding 1: the request freezes the annotations the agent read, and the input's
    placeholder records the set they came from; Try again gives that set again, so the picker
    shows it and module B checks its fit again."""
    given = {"evidence": str(PICKED), "notes": "Typed by the person"}
    resolved: dict[str, JsonValue] = {"evidence": ANNOTATIONS, "notes": "Typed by the person"}
    evidence = InputSource(source="input", input="evidence")
    notes = InputSource(source="input", input="notes")

    assert _read_from(evidence, given, resolved) == (str(PICKED),)
    assert _read_from(notes, given, resolved) == ()

    definition = annotation_step(
        f"{ItemId.generate()}@{'f' * 40}", str(ItemId.generate()), required=False
    ).definition
    assert isinstance(definition, AgentStepDefinition)
    definition = definition.model_copy(
        update={"placeholders": {**definition.placeholders, "evidence": evidence}}
    )
    use = PlaceholderUse(
        placeholder="evidence",
        source="input",
        selector_kind=None,
        selector_version=None,
        references_read=(str(PICKED),),
        input_entry=None,
        reduction_level=0,
    )
    payload = cast(
        "TurnRequestedPayload",
        SimpleNamespace(versions_used=SimpleNamespace(placeholders=(use,))),
    )

    assert _picked(payload, definition) == {"evidence": str(PICKED)}
