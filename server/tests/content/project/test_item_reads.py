"""Spec: process-governance.md, "Reference scope" (M-3, JD-2), and content.md, `reads_for`: an item
version a caller names for a Run is opened if the Run's project holds it: a version of its own
content, or one in the tree or history of a library version its `main` pins. Every other reference
gets one `resource_not_found` naming only what was sent, and nothing of it is opened.
Real services over real repositories, records in memory; fictional content only."""

from __future__ import annotations

from types import MappingProxyType, SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest
import pytest_asyncio

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import (
    AgentStepDefinition,
    FewShotExamplesSelector,
    InputDeclaration,
    TypeRef,
    ValueKind,
    core_types,
)
from dmw.content.public.project import (
    CreateItem,
    FewShotExampleContent,
    ProcessItemVersion,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.services.project.project_content import ProjectContentService
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.preparation.few_shot_examples import FewShotExampleReader, Ranking
from dmw.threads.preparation.picked_values import picked_values_read
from dmw.threads.preparation.prompt_filling import PromptFiller
from dmw.threads.preparation.selector_reads import SelectorReader
from dmw.threads.preparation.turn_builder import TurnPlan
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged
from tests.content.project.library_shelf import Shelf, drafted_change, guide, library_shelf
from tests.threads.fictional_threads import annotation_step

if TYPE_CHECKING:
    from collections.abc import Awaitable, Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.public.project import ProjectItemVersion
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import CollectionId
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.preparation.turn_builder import SessionChooser
    from dmw.threads.preparation.turn_policy import PreparationPolicy

pytestmark = pytest.mark.asyncio

ITEM: Final = TypeRef.of_stored(ValueKind.ITEM)
TEXT: Final = TypeRef.of_stored(ValueKind.TEXT)


@pytest_asyncio.fixture
async def shelf(content_module: ContentModule) -> Shelf:
    return await library_shelf(content_module)


@pytest.fixture
def opened(shelf: Shelf, monkeypatch: pytest.MonkeyPatch) -> list[VersionRef]:
    """Each item version opened once the projects stand."""
    assert shelf.own != shelf.own_older
    seen: list[VersionRef] = []
    real = ProjectContentService.open_item

    async def opening(service: ProjectContentService, reference: VersionRef) -> ProjectItemVersion:
        seen.append(reference)
        return await real(service, reference)

    monkeypatch.setattr(ProjectContentService, "open_item", opening)
    return seen


async def _refusal(reading: Awaitable[object]) -> tuple[ErrorCode, str, Mapping[str, JsonValue]]:
    with pytest.raises(DmwError) as refused:
        await reading
    return refused.value.code, refused.value.message, refused.value.details


def _miss(reference: VersionRef) -> tuple[ErrorCode, str, Mapping[str, JsonValue]]:
    details = {"resource_kind": "version_reference", "reference": str(reference)}
    return ErrorCode.RESOURCE_NOT_FOUND, "Nothing in this project has this reference.", details


async def test_every_item_the_project_does_not_hold_gets_one_answer(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    reads = shelf.content.reads_for(shelf.project)
    for reference in shelf.outside():
        assert await _refusal(reads.item(reference)) == _miss(reference)
        assert await _refusal(reads.picked_items([reference], shelf.run)) == _miss(reference)
    assert opened == []

    own_never = VersionRef(shelf.own.item_id, GitObjectId("e" * 40))
    for reference in (own_never, shelf.document):
        assert await _refusal(reads.item(reference)) == _miss(reference)
        assert await _refusal(reads.picked_items([reference], shelf.run)) == _miss(reference)


async def test_the_versions_a_project_holds_open_its_older_ones_too(shelf: Shelf) -> None:
    reads = shelf.content.reads_for(shelf.project)
    held = {
        shelf.own: "Own words",
        shelf.own_older: "Own older words",
        shelf.pinned: "Pinned words",
        shelf.older: "Older words",
    }

    picked = await reads.picked_items(held, shelf.run)

    assert list(picked) == list(held)
    for reference, text in held.items():
        item = await reads.item(reference)
        assert isinstance(item, ProcessItemVersion)
        assert (item.reference, item.content) == (reference, guide(text))
        assert picked[reference].model_dump(mode="json") == {
            "ref": str(reference),
            "kind": "prompt",
            "content": guide(text).model_dump(mode="json"),
        }


async def test_what_main_pins_decides_whichever_version_the_run_is_bound_to(shelf: Shelf) -> None:
    """A Run on a change set that moves the pin gets the newer library version's items once the
    change set is merged; a Run bound to the content before it picks them from then on, where its
    own version has the item."""
    reads = shelf.content.reads_for(shelf.project)
    moved = bindings_artifact(ModuleKind.PROJECT, libraries={str(shelf.library): str(shelf.newest)})
    change = await drafted_change(
        shelf.content, shelf.project, [ReplaceItem(shelf.bindings, moved)]
    )
    head = CollectionVersionRef(shelf.run.collection_id, change.diff.head)

    for reference in (shelf.later, shelf.added_later):
        assert await _refusal(reads.picked_items([reference], head)) == _miss(reference)
    assert list(await reads.picked_items([shelf.pinned], head)) == [shelf.pinned]

    await shelf.content.change_sets.merge_change_set(
        change.record.change_set_id, reviewed_head=change.diff.head, actor=AUTHOR, reason="Moved."
    )

    assert list(await reads.picked_items([shelf.later], shelf.run)) == [shelf.later]
    assert (await reads.item(shelf.added_later)).reference == shelf.added_later
    absent = await _refusal(reads.picked_items([shelf.added_later], shelf.run))
    assert absent == _miss(shelf.added_later), "the Run's version has no such item"
    assert await _refusal(reads.item(shelf.draft)) == _miss(shelf.draft)


async def test_a_run_bound_to_no_version_of_the_project_is_told_so(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    reads = shelf.content.reads_for(shelf.project)
    missing = CollectionVersionRef(shelf.run.collection_id, GitObjectId("e" * 40))
    for version in (shelf.newest, missing):
        code, _, details = await _refusal(reads.picked_items([shelf.own], version))
        assert code is ErrorCode.RESOURCE_NOT_FOUND
        assert details == {"resource_kind": "collection_version", "reference": str(version)}
    assert opened == []


async def test_a_library_that_cannot_be_read_is_no_missing_item(
    shelf: Shelf, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Pygit2VersionStoreProvider.open

    def opening(provider: Pygit2VersionStoreProvider, collection_id: CollectionId) -> VersionStore:
        if collection_id == shelf.newest.collection_id:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No repository.", details={})
        return real(provider, collection_id)

    monkeypatch.setattr(Pygit2VersionStoreProvider, "open", opening)
    reads = shelf.content.reads_for(shelf.project)

    code, _, _ = await _refusal(reads.picked_items([shelf.pinned], shelf.run))

    assert code is ErrorCode.DEPENDENCY_UNAVAILABLE


def _input(name: str, *accepts: TypeRef) -> InputDeclaration:
    return InputDeclaration(
        name=name, accepts=accepts, required=False, label=name.capitalize(), description=""
    )


def _step(shelf: Shelf, *declared: InputDeclaration) -> AgentStepDefinition:
    """A step whose prompt reads the project's own guide unless the Run gives another version."""
    selector = {"kind": "item", "version": 1, "item": {"item": str(shelf.own.item_id)}}
    annotating = annotation_step(str(shelf.own), str(shelf.own.item_id), required=False)
    return AgentStepDefinition.model_validate(
        {
            **annotating.definition.model_dump(mode="json"),
            "placeholders": {"guide": {"source": "selector", "selector": selector}},
            "output": {"kind": "text"},
            "context_compaction": {"method": "none", "version": 1, "parameters": {}},
            "declared_inputs": [each.model_dump(mode="json") for each in declared],
        }
    )


def _filler(shelf: Shelf) -> PromptFiller:
    policy = cast("PreparationPolicy", SimpleNamespace(characters_per_token=4))
    return PromptFiller(shelf.content, SelectorReader(shelf.content), policy)


def _run(shelf: Shelf, values: Mapping[str, JsonValue]) -> tuple[PathView, TurnPlan]:
    view = SimpleNamespace(
        bindings=ThreadBindings(content_version=str(shelf.run), corpus_version=None, subject=None),
        host=str(AUTHOR),
        workflow=None,
        outputs={},
        step_progress={},
        start_values={},
        handed_on={},
        carried={},
    )
    plan = TurnPlan(
        turn_id="fictional",
        project_id=shelf.project,
        turn_kind=TurnKind.STEP,
        step_key="follow",
        step=shelf.own,
        covers=(),
        input_entries={},
        requested_by=str(UserId.generate()),
        choose_session=cast("SessionChooser", None),
        input_values=MappingProxyType(dict(values)),
    )
    return cast("PathView", view), plan


async def _values_read(
    shelf: Shelf, values: Mapping[str, JsonValue], *inputs: InputDeclaration
) -> Mapping[str, JsonValue]:
    view, plan = _run(shelf, values)
    return await picked_values_read(
        shelf.content, _step(shelf), inputs, plan, view=view, types=core_types()
    )


def _value(reference: VersionRef, text: str) -> JsonValue:
    return {
        "ref": str(reference),
        "kind": "prompt",
        "content": guide(text).model_dump(mode="json"),
    }


ONE: Final = _input("one", ITEM)
MANY: Final = _input("many", ITEM.model_copy(update={"many": True}))
EITHER: Final = _input("either", TEXT, ITEM)


async def test_every_way_of_naming_an_item_is_read_as_the_projects_own_version(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    """A text, an item value (whose claimed content is not taken) and a list, in their places;
    what names nothing stays as given, and one version named three times is opened once."""
    pinned, own = str(shelf.pinned), str(shelf.own_older)
    unnamed: JsonValue = {"ref": None, "kind": "prompt", "content": "Typed here"}

    read = await _values_read(
        shelf,
        {
            "one": pinned,
            "many": [own, unnamed, pinned],
            "either": {"ref": pinned, "kind": "prompt", "content": "Claimed words"},
            "unknown": pinned,
        },
        ONE,
        MANY,
        EITHER,
    )

    words = _value(shelf.pinned, "Pinned words")
    assert read == {
        "one": words,
        "many": [_value(shelf.own_older, "Own older words"), unnamed, words],
        "either": words,
        "unknown": pinned,
    }
    assert sorted(map(str, opened)) == sorted([pinned, own])


async def test_an_item_outside_the_project_is_refused_however_it_is_named(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    for reference in (shelf.draft, shelf.later, shelf.foreign):
        named: JsonValue = {"ref": str(reference), "kind": "prompt", "content": "Claimed"}
        given: tuple[dict[str, JsonValue], ...] = (
            {"one": str(reference)},
            {"one": named},
            {"either": named},
            {"many": [str(reference)]},
            {"many": [named]},
        )
        for values in given:
            reading = _values_read(shelf, values, ONE, MANY, EITHER)
            assert await _refusal(reading) == _miss(reference), values
    assert opened == []


async def test_a_text_for_an_input_that_takes_text_stays_text_whatever_it_spells(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    for text in (str(shelf.foreign), str(shelf.pinned), "Only words"):
        assert await _values_read(shelf, {"either": text}, EITHER) == {"either": text}
    assert opened == []


async def test_a_prompt_part_reads_only_an_item_the_project_holds_from_a_typed_text(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    """The part reads the version a Run's value names (ADR-0032 amendment 2), also where the step
    declares that its input takes text: the preview shows and the turn sends the same answer."""
    step = _step(shelf, _input("guide", TEXT, ITEM))
    filler = _filler(shelf)

    for reference in (shelf.foreign, shelf.draft, shelf.later):
        view, plan = _run(shelf, {"guide": str(reference)})
        (part,) = (await filler.parts(view, None, (), plan, step)).parts
        assert part.text is None
        assert part.problem is not None
        _, _, details = _miss(reference)
        assert (part.problem.code, part.problem.details) == ("resource_not_found", details)
        assert await _refusal(filler.fill(view, None, (), plan, step)) == _miss(reference)
    assert opened == []

    for reference, text in ((shelf.own_older, "Own older words"), (shelf.pinned, "Pinned words")):
        view, plan = _run(shelf, {"guide": str(reference)})
        (part,) = (await filler.parts(view, None, (), plan, step)).parts
        assert part.text is not None
        assert text in part.text
        assert part.use.references_read == (str(reference),)
        types, declared = core_types(), step.declared_inputs or ()
        kept = await picked_values_read(shelf.content, step, declared, plan, view=view, types=types)
        assert kept == {"guide": str(reference)}, "the value stays as it was typed"


async def test_a_value_for_a_part_the_step_declares_no_input_for_is_not_read(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    filler = _filler(shelf)
    view, plan = _run(shelf, {"guide": str(shelf.foreign)})

    shown = await filler.parts(view, None, (), plan, _step(shelf))

    assert shown.prompt is None, "the value names no input of the step"
    assert "Own words" in str(shown.parts[0].text), "the part reads the step's own item"
    assert opened == [shelf.own]


def _example(name: str) -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name=name,
        input_text=f"{name}: a fictional petition.",
        source=None,
        output_turtle="@prefix ex: <http://example.invalid/shelf#> .\nex:one a ex:Petition .\n",
        notes="",
        tags=(),
    )


async def test_a_ranking_reads_only_the_examples_the_project_holds(
    shelf: Shelf, opened: list[VersionRef]
) -> None:
    """Spec: vector-search.md V-7: a ranking names exact example versions, best first; each is
    asked for before anything resolves or opens it."""
    content = shelf.content
    kind = ProjectItemKind.FEW_SHOT_EXAMPLE
    theirs = await merged(content, shelf.library, [CreateItem(_example("Library example"))])
    newest = await content.project_content.latest_version(shelf.library)
    pins = bindings_artifact(ModuleKind.PROJECT, libraries={str(shelf.library): str(newest)})
    own = await merged(
        content,
        shelf.project,
        [ReplaceItem(shelf.bindings, pins), CreateItem(_example("Own example"))],
    )
    pinned = VersionRef.parse(new_reference(theirs, kind, "Library example"))
    held = [pinned, VersionRef.parse(new_reference(own, kind, "Own example"))]
    revised: list[ItemEdit] = [ReplaceItem(pinned.item_id, _example("Draft example"))]
    draft = VersionRef.parse(
        new_reference(await drafted_change(content, shelf.library, revised), kind, "Draft example")
    )
    selector = FewShotExamplesSelector.model_validate(
        {
            "kind": "few_shot_examples",
            "version": 1,
            "examples": {"source": "ranking", "input": "similar"},
            "maximum_examples": 2,
            "include_notes": False,
        }
    )

    async def ranked(*references: VersionRef) -> list[VersionRef]:
        hits: JsonValue = [{"ref": str(each), "score": 0.5} for each in references]
        ranking = Ranking(ValueKind.ITEM_REFS, hits, 3, shelf.project)
        examples = await FewShotExampleReader(content).examples(shelf.run, selector, ranking)
        return [example.reference for example in examples]

    opened.clear()
    for outside in (draft, shelf.foreign):
        assert await _refusal(ranked(outside)) == _miss(outside)
    assert opened == []
    assert await _refusal(ranked(held[0], draft)) == _miss(draft)
    assert await ranked(held[0], *held, draft) == held, "each once, at most the maximum"
    assert draft not in opened
