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

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.declarations.input_types import held_item_kinds
from dmw.content.process.declarations.model import InputDeclaration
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

PROJECT: Final = ProjectId.generate()
CHANGE_SET: Final = ChangeSetId.generate()
HEAD: Final = GitObjectId("a" * 40)
CONTENT_VERSION: Final = CollectionVersionRef(
    collection_id=CollectionId.generate(), commit=GitObjectId("c" * 40)
)
ADDED: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("d" * 40))
REMOVED_ID: Final = ItemId.generate()
REMOVED_BEFORE: Final = VersionRef(item_id=REMOVED_ID, version=GitObjectId("f" * 40))
MODULE: Final = VersionRef(item_id=ItemId.generate(), version=GitObjectId("a" * 40))
MODULE_CONTENT: Final[dict[str, JsonValue]] = {
    "kind": "ontology_module",
    "name": "Fictional module",
    "turtle": "<urn:fictional:Petition> a <http://www.w3.org/2002/07/owl#Class> .",
}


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
    kind: ProjectItemKind,
    item_id: ItemId,
    change: FileChangeKind,
    *,
    old: VersionRef | None = None,
    new: VersionRef | None = None,
) -> ItemDiff:
    return ItemDiff(
        kind=kind,
        item_id=item_id,
        change=change,
        name="A fictional item",
        old=old,
        new=new,
        content=FieldDiff(changed_fields=()),
    )


def _content(head: GitObjectId = HEAD) -> ContentModule:
    question = ProjectItemKind.COMPETENCY_QUESTION
    values: dict[str, tuple[ProjectItemKind, JsonValue]] = {
        str(ADDED): (question, _question("Who petitions?").model_dump(mode="json")),
        str(REMOVED_BEFORE): (question, _question("Which canon?").model_dump(mode="json")),
        str(MODULE): (ProjectItemKind.ONTOLOGY_MODULE, MODULE_CONTENT),
    }

    async def change_set(change_set_id: ChangeSetId) -> SimpleNamespace:
        assert change_set_id == CHANGE_SET
        items = (
            _diff(question, ADDED.item_id, FileChangeKind.ADDED, new=ADDED),
            _diff(question, REMOVED_ID, FileChangeKind.REMOVED, old=REMOVED_BEFORE),
            _diff(
                ProjectItemKind.ONTOLOGY_MODULE, MODULE.item_id, FileChangeKind.MODIFIED, new=MODULE
            ),
        )
        return SimpleNamespace(diff=SimpleNamespace(head=head, items=items))

    def reads_for(project_id: ProjectId) -> SimpleNamespace:
        assert project_id == PROJECT
        return SimpleNamespace(change_set=change_set)

    async def item_value(version: CollectionVersionRef, selector: ItemSelector) -> ItemValue:
        assert version == CONTENT_VERSION
        reference = str(getattr(selector, "version", ""))
        kind, content = values[reference]
        return ItemValue(ref=reference, kind=kind, content=content)

    return cast(
        "ContentModule",
        SimpleNamespace(
            reads_for=reads_for,
            process_items=SimpleNamespace(item_value=item_value),
        ),
    )


def _given() -> dict[str, JsonValue]:
    return {"change_set_id": str(CHANGE_SET), "head": str(HEAD), "collection": "project_content"}


ADDED_ITEM: Final[dict[str, JsonValue]] = {
    "item_id": str(ADDED.item_id),
    "kind": "competency_question",
    "change": "added",
    "ref": str(ADDED),
    "content": _question("Who petitions?").model_dump(mode="json"),
}
REMOVED_ITEM: Final[dict[str, JsonValue]] = {
    "item_id": str(REMOVED_ID),
    "kind": "competency_question",
    "change": "removed",
    "ref": None,
    "content": _question("Which canon?").model_dump(mode="json"),
}


@pytest.mark.asyncio
async def test_a_given_change_set_carries_its_items_at_the_recorded_head() -> None:
    """Spec: helper C, 2 Nov: a removed item keeps the content it had before it was removed,
    so a report can say which question was dropped."""
    value = await change_set_with_items(
        _content(), CONTENT_VERSION, _given(), project_id=PROJECT, kinds=None
    )

    expected: dict[str, JsonValue] = {
        **_given(),
        "items": [
            ADDED_ITEM,
            REMOVED_ITEM,
            {
                "item_id": str(MODULE.item_id),
                "kind": "ontology_module",
                "change": "modified",
                "ref": str(MODULE),
                "content": MODULE_CONTENT,
            },
        ],
    }
    assert value == expected


@pytest.mark.asyncio
async def test_only_the_kinds_the_input_holds_are_sent() -> None:
    """Spec: helper C, 2 Nov: a Modelling change set also holds whole ontology modules, which
    would pass the inline input bound; an input that holds questions gets only those."""
    value = await change_set_with_items(
        _content(),
        CONTENT_VERSION,
        _given(),
        project_id=PROJECT,
        kinds=frozenset({ProjectItemKind.COMPETENCY_QUESTION}),
    )

    assert isinstance(value, dict)
    assert value["items"] == [ADDED_ITEM, REMOVED_ITEM]


def test_a_change_set_input_names_the_kinds_it_holds_by_their_classes() -> None:
    def declaration(holds: list[str]) -> InputDeclaration:
        accepted: dict[str, JsonValue] = {"type": BaseType.CHANGE_SET.value}
        if holds:
            accepted["holds"] = list(holds)
        return InputDeclaration.model_validate(
            {
                "name": "candidates",
                "accepts": [accepted],
                "required": True,
                "label": "Candidates",
                "description": "The drafted questions.",
            }
        )

    questions = item_class(ProjectItemKind.COMPETENCY_QUESTION)
    assert held_item_kinds(declaration([questions]), core_types()) == frozenset(
        {ProjectItemKind.COMPETENCY_QUESTION}
    )
    assert held_item_kinds(declaration([]), core_types()) is None


@pytest.mark.asyncio
async def test_a_change_set_that_moved_on_is_refused() -> None:
    with pytest.raises(DmwError) as refused:
        await change_set_with_items(
            _content(head=GitObjectId("e" * 40)),
            CONTENT_VERSION,
            _given(),
            project_id=PROJECT,
            kinds=None,
        )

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
