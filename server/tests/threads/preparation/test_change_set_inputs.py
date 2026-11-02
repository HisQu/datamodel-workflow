"""What a tool on the host's PC reads of the change set it is given (workflow-design-proposal.md
0.4, "Draft the questions", G-C1): the change set at the head the Thread recorded, with each
item it changes there, by version, kind and content as `read_process_item` shows it. A change
set that moved on since is refused, so the tool never stages edits on a head it didn't read.
The project's competency questions are a tool value too: one text unit per question, named
by its version. Fictional data only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.public.process import (
    CompetencyQuestionsSelector,
    ItemValue,
    SelectorKind,
    ValueKind,
)
from dmw.content.public.project import (
    CompetencyQuestionContent,
    CompetencyQuestionVersion,
    FieldDiff,
    ItemDiff,
    ProjectItemKind,
)
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.preparation.change_set_inputs import change_set_with_items
from dmw.threads.preparation.selector_values import SelectorValueReader
from dmw.threads.preparation.step_catalogue.catalogue import SELECTORS

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import ItemSelector
    from dmw.threads.domain.settings import ThreadBindings

CHANGE_SET: Final = ChangeSetId.generate()
HEAD: Final = GitObjectId("a" * 40)
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)
ADDED: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("d" * 40))
REMOVED_ID: Final = ItemId.generate()


def _question(text: str) -> CompetencyQuestionContent:
    return CompetencyQuestionContent.model_validate(
        {
            "kind": "competency_question",
            "question": text,
            "sparql": None,
            "example_answer": None,
            "expected_result": None,
            "tags": [],
        }
    )


def _diff(
    kind: ProjectItemKind, item_id: ItemId, change: FileChangeKind, new: VersionRef | None
) -> ItemDiff:
    return ItemDiff(
        kind=kind,
        item_id=item_id,
        change=change,
        name="A fictional question",
        old=None,
        new=new,
        content=FieldDiff(changed_fields=()),
    )


def _content(head: GitObjectId = HEAD) -> ContentModule:
    async def change_set_view(change_set_id: ChangeSetId) -> SimpleNamespace:
        assert change_set_id == CHANGE_SET
        items = (
            _diff(ProjectItemKind.COMPETENCY_QUESTION, ADDED.item_id, FileChangeKind.ADDED, ADDED),
            _diff(ProjectItemKind.COMPETENCY_QUESTION, REMOVED_ID, FileChangeKind.REMOVED, None),
        )
        return SimpleNamespace(diff=SimpleNamespace(head=head, items=items))

    async def item_value(version: CollectionVersionRef, selector: ItemSelector) -> ItemValue:
        assert version == CONTENT_VERSION
        assert getattr(selector, "version", None) == str(ADDED)
        return ItemValue(
            ref=str(ADDED),
            kind=ProjectItemKind.COMPETENCY_QUESTION,
            content=_question("Who petitions?").model_dump(mode="json"),
        )

    return cast(
        "ContentModule",
        SimpleNamespace(
            project_change_sets=SimpleNamespace(change_set_view=change_set_view),
            process_items=SimpleNamespace(item_value=item_value),
        ),
    )


def _given() -> dict[str, JsonValue]:
    return {"change_set_id": str(CHANGE_SET), "head": str(HEAD), "collection": "project_content"}


@pytest.mark.asyncio
async def test_a_given_change_set_carries_its_items_at_the_recorded_head() -> None:
    value = await change_set_with_items(_content(), CONTENT_VERSION, _given())

    expected: dict[str, JsonValue] = {
        **_given(),
        "items": [
            {
                "item_id": str(ADDED.item_id),
                "kind": "competency_question",
                "change": "added",
                "ref": str(ADDED),
                "content": _question("Who petitions?").model_dump(mode="json"),
            },
            {
                "item_id": str(REMOVED_ID),
                "kind": "competency_question",
                "change": "removed",
                "ref": None,
                "content": None,
            },
        ],
    }
    assert value == expected


@pytest.mark.asyncio
async def test_a_change_set_that_moved_on_is_refused() -> None:
    with pytest.raises(DmwError) as refused:
        await change_set_with_items(_content(head=GitObjectId("e" * 40)), CONTENT_VERSION, _given())

    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT


@pytest.mark.asyncio
async def test_the_competency_questions_are_a_tool_value_one_unit_each() -> None:
    first = VersionRef(item_id=ItemId.generate(), version=GitObjectId("1" * 40))
    second = VersionRef(item_id=ItemId.generate(), version=GitObjectId("2" * 40))
    questions = {first: _question("Who petitions?"), second: _question("Where?")}

    async def iter_items(version: CollectionVersionRef) -> AsyncIterator[SimpleNamespace]:
        assert version == CONTENT_VERSION
        for reference in questions:
            yield SimpleNamespace(kind=ProjectItemKind.COMPETENCY_QUESTION, reference=reference)

    async def open_item(reference: VersionRef) -> CompetencyQuestionVersion:
        return CompetencyQuestionVersion(reference=reference, content=questions[reference])

    content = cast(
        "ContentModule",
        SimpleNamespace(
            project_content=SimpleNamespace(iter_items=iter_items, open_item=open_item)
        ),
    )
    selector = CompetencyQuestionsSelector(
        kind="competency_questions", version=1, tags=(), include_sparql=True
    )

    rendered = await SelectorValueReader(content).render(
        selector,
        cast("ThreadBindings", SimpleNamespace(content_version=str(CONTENT_VERSION))),
        None,
        project_id=ProjectId.generate(),
    )

    assert SELECTORS[(SelectorKind.COMPETENCY_QUESTIONS, 1)].value_kind is ValueKind.TEXT_UNITS
    assert rendered.kind is ValueKind.TEXT_UNITS
    assert isinstance(rendered.value, list)
    units = [unit for unit in rendered.value if isinstance(unit, dict)]
    assert [(unit["unit"], unit["text"]) for unit in units] == [
        (str(first), "Who petitions?"),
        (str(second), "Where?"),
    ]
    assert rendered.references_read == (str(first), str(second))
