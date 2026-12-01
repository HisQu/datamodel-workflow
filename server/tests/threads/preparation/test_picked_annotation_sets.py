"""Spec: #230 (design A, accepted by the orchestrator, 1 Dec): a person fills an annotations input
with a reviewed annotation set by its version; before the step runs, the Run asks module B whether
the set fits the documents the Run works on, and reads its annotations in its place. Module B
alone decides the fit; a refusal reaches the run as B gave it. In memory; fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.process import InputDeclaration, TypeRef, ValueKind, core_types
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.preparation.turn_inputs import _items_read

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.path_types import PathView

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


async def test_a_picked_set_is_read_as_its_annotations_for_the_runs_documents() -> None:
    asked: list[tuple[CollectionVersionRef, VersionRef, frozenset[VersionRef]]] = []

    read = await _items_read(
        _content(asked), _view(), (_evidence(),), {"evidence": str(PICKED)}, core_types()
    )

    assert read == {"evidence": ANNOTATIONS}
    assert asked == [(CONTENT, PICKED, frozenset({ENTRY}))]


async def test_a_set_module_b_refuses_stops_the_run_with_its_fit() -> None:
    other = VersionRef(item_id=ItemId.generate(), version=GitObjectId("a" * 40))

    with pytest.raises(DmwError) as refused:
        await _items_read(
            _content([]), _view(), (_evidence(),), {"evidence": str(other)}, core_types()
        )

    assert refused.value.details["fit"] == "other_documents"


async def test_annotations_given_as_a_list_stay_as_given() -> None:
    asked: list[tuple[CollectionVersionRef, VersionRef, frozenset[VersionRef]]] = []

    read = await _items_read(
        _content(asked), _view(), (_evidence(),), {"evidence": ANNOTATIONS}, core_types()
    )

    assert read == {"evidence": ANNOTATIONS}
    assert asked == []
