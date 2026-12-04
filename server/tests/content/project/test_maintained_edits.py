"""Spec: ADR-0044, only DMW's rebuild writes a maintained item. Any other edit of it is refused
with `maintained_item_edited`, so a hand edit is never lost to a rebuild; a commit that stops
maintaining a role may edit its item; `built` is left out of every other write."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType, BuiltRecord
from dmw.content.process.bindings import BindingsAt, ProjectBindings
from dmw.content.project.edit_operations import CreateItem, RemoveItem, ReplaceItem
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.maintained_edits import checked_maintained_edits
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

STEP: Final = "01a15806-d722-75c5-a78e-28b6426228b0@e654afcbc11bb530dfd53b581b17d3f74c8db0c4"
GUIDELINE: Final = ItemId.generate()
OTHER: Final = ItemId.generate()
BINDINGS_ITEM: Final = ItemId.generate()
BUILT: Final = BuiltRecord(step=STEP, digest="sha256-jcs:" + "a" * 64)


def _bindings(*, maintained: bool) -> ProjectBindings:
    return ProjectBindings.model_validate(
        {
            "roles": {"annotation_guideline": str(GUIDELINE)},
            "maintained": (
                {"annotation_guideline": {"step": STEP, "output": "guideline"}}
                if maintained
                else {}
            ),
        }
    )


def _stored(*, maintained: bool) -> BindingsAt:
    return BindingsAt(
        reference=VersionRef.parse(f"{BINDINGS_ITEM}@{'1' * 40}"),
        bindings=_bindings(maintained=maintained),
    )


def _artifact(text: str, *, built: BuiltRecord | None = None) -> ArtifactContent:
    return ArtifactContent(
        kind="artifact",
        name="Annotation guideline",
        media_type=ArtifactMediaType.MARKDOWN,
        schema="markdown",
        derived_from=(),
        content=text,
        built=built,
    )


def _bindings_edit(*, maintained: bool) -> ReplaceItem:
    return ReplaceItem(
        item_id=BINDINGS_ITEM,
        content=ArtifactContent(
            kind="artifact",
            name="Bindings",
            media_type=ArtifactMediaType.JSON,
            schema="dmw-bindings/1",
            derived_from=(),
            content=_bindings(maintained=maintained).model_dump(mode="json"),
        ),
    )


@pytest.mark.parametrize(
    "edit",
    [
        ReplaceItem(item_id=GUIDELINE, content=_artifact("# By hand")),
        RemoveItem(item_id=GUIDELINE, kind=ProjectItemKind.ARTIFACT),
    ],
    ids=["replaced", "removed"],
)
def test_a_person_or_agent_may_not_change_a_maintained_item(
    edit: ReplaceItem | RemoveItem,
) -> None:
    with pytest.raises(DmwError) as raised:
        checked_maintained_edits(_stored(maintained=True), [edit], frozenset())
    assert raised.value.code is ErrorCode.MAINTAINED_ITEM_EDITED
    assert raised.value.details["role"] == "annotation_guideline"


def test_a_change_that_starts_maintaining_an_item_may_not_edit_it_in_the_same_commit() -> None:
    edits = [
        _bindings_edit(maintained=True),
        ReplaceItem(item_id=GUIDELINE, content=_artifact("# By hand")),
    ]
    with pytest.raises(DmwError) as raised:
        checked_maintained_edits(_stored(maintained=False), edits, frozenset())
    assert raised.value.code is ErrorCode.MAINTAINED_ITEM_EDITED


def test_a_change_that_stops_maintaining_an_item_may_edit_it() -> None:
    edits = [
        _bindings_edit(maintained=False),
        ReplaceItem(item_id=GUIDELINE, content=_artifact("# By hand")),
    ]
    assert checked_maintained_edits(_stored(maintained=True), edits, frozenset()) == tuple(edits)


def test_the_rebuild_writes_a_maintained_item_with_its_built_record() -> None:
    rebuilt = ReplaceItem(item_id=GUIDELINE, content=_artifact("# Built", built=BUILT))
    (checked,) = checked_maintained_edits(
        _stored(maintained=True), [rebuilt], frozenset({GUIDELINE})
    )
    assert isinstance(checked, ReplaceItem)
    assert isinstance(checked.content, ArtifactContent)
    assert checked.content.built == BUILT


def test_a_rebuild_of_an_item_no_role_maintains_is_refused() -> None:
    rebuilt = ReplaceItem(item_id=OTHER, content=_artifact("# Built", built=BUILT))
    with pytest.raises(DmwError) as raised:
        checked_maintained_edits(_stored(maintained=True), [rebuilt], frozenset({OTHER}))
    assert raised.value.code is ErrorCode.MAINTAINED_ITEM_EDITED


@pytest.mark.parametrize(
    "edit",
    [
        CreateItem(content=_artifact("# New", built=BUILT)),
        ReplaceItem(item_id=OTHER, content=_artifact("# Edited", built=BUILT)),
    ],
    ids=["created", "replaced"],
)
def test_no_other_write_keeps_a_built_record(edit: CreateItem | ReplaceItem) -> None:
    (checked,) = checked_maintained_edits(_stored(maintained=True), [edit], frozenset())
    assert isinstance(checked, CreateItem | ReplaceItem)
    assert isinstance(checked.content, ArtifactContent)
    assert checked.content.built is None
    assert checked.content.content == edit.content.content  # type: ignore[union-attr]
