"""Lexical reuse and the versioned reverse-reference projection, with fictional data."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, cast

import pytest

from dmw.content.process.discovery.index import ProcessIndexes
from dmw.content.process.discovery.ranking import DiscoverableItem, rank_items
from dmw.content.public.process import PromptContent, StepContent
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.content.fictional_definitions import new_reference, propose_annotation_workflow
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.process.catalogue import StepCatalogue
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.versioning.ports import RepositoryPath, StoredFile, VersionStore


def _item(name: str, description: str = "", **details: str) -> DiscoverableItem:
    return DiscoverableItem(
        VersionRef(ItemId.generate(), GitObjectId("1" * 40)),
        ProjectItemKind.STEP,
        name,
        description,
        dict(details),
        "digest",
        None,
    )


def test_ranking_prefers_names_then_descriptions_then_interfaces_and_is_stable() -> None:
    exact = _item("Expand abbreviations")
    name = _item("Expand abbreviations of documents")
    description = _item("Prepare text", "Expand abbreviations")
    structured = _item("Convert text", inputs="abbreviations")
    unrelated = _item("Export the graph")
    items = [unrelated, structured, description, name, exact]
    ranked = rank_items("EXPAND abbreviations", items, limit=10)
    assert [hit.item for hit in ranked] == [exact, name, description, structured]
    assert rank_items("EXPAND abbreviations", reversed(items), limit=10) == ranked
    assert rank_items("expand abbreviations", items, limit=1)[0].item == exact
    assert rank_items("...", items, limit=10) == ()
    assert rank_items("unknown", items, limit=10) == ()
    assert rank_items("", items, limit=10) == ()


def test_a_cold_version_is_indexed_while_another_one_is_still_being_built() -> None:
    """One slow version holds up no other version's index (BA10-05)."""
    indexes = ProcessIndexes()
    collection = CollectionId.generate()
    slow, cold = (CollectionVersionRef(collection, GitObjectId(digit * 40)) for digit in "12")
    started, release = threading.Event(), threading.Event()

    class EmptyTrees:
        def list_files(
            self,
            commit: GitObjectId,
            directory: RepositoryPath | None,  # noqa: ARG002 - every directory is empty
        ) -> list[StoredFile]:
            if commit == slow.commit:
                started.set()
                assert release.wait(5)
            return []

    store = cast("VersionStore", EmptyTrees())
    # An empty tree reads no item file and no step.
    codec, catalogue = cast("ItemFileCodec", None), cast("StepCatalogue", None)
    types = cast("TypeModel", None)
    with ThreadPoolExecutor(max_workers=2) as pool:
        building = pool.submit(indexes.at, slow, store, codec, catalogue, types)
        assert started.wait(5)
        reading = pool.submit(indexes.at, cold, store, codec, catalogue, types)
        try:
            assert reading.result(timeout=1).items == ()
        finally:
            release.set()
        assert building.result(5).items == ()


@pytest.mark.asyncio
async def test_search_and_usages_share_a_versioned_index(content_module: ContentModule) -> None:
    content = content_module
    project, actor = ProjectId.generate(), UserId.generate()
    view = await propose_annotation_workflow(content, project_id=project, actor=actor)
    version = CollectionVersionRef(view.record.collection_id, view.diff.head)
    discovery = content.process_discovery
    hits = await discovery.find(version, "entities", kinds=[ProjectItemKind.STEP], limit=10)
    assert len(hits) == 1
    step = hits[0].item
    assert step.name == "Annotate entities"
    assert step.description.startswith("Mark the entities")
    assert step.details["inputs"] == {}
    assert step.details["outputs"] == {"answer": ["text"], "result": ["annotations"]}
    assert "submit_annotations" in str(step.details["tools"])

    prompt = new_reference(view, ProjectItemKind.PROMPT, "Annotate entities")
    usages = await discovery.usages(version, prompt)
    assert [(use.item.name, use.path) for use in usages] == [
        ("Annotate entities", "definition.prompt")
    ]
    assert usages[0].target == prompt
    assert await discovery.usages(version, prompt.split("@")[0]) == usages
    assert await discovery.usages(version, prompt.split("@")[0] + "@" + "f" * 40) == ()
    workflow_uses = await discovery.usages(version, str(step.reference))
    assert workflow_uses[0].item.kind is ProjectItemKind.WORKFLOW
    assert workflow_uses[0].path == "steps[0].step"

    labels = new_reference(view, ProjectItemKind.LABEL_LIST, "Fictional entities")
    label_uses = await discovery.usages(version, labels)
    assert label_uses[0].path == "definition.placeholders.labels.selector.label_list.item"
    first_index = await discovery.index_at(version)
    assert await discovery.index_at(version) is first_index

    prompt_ref = VersionRef.parse(prompt)
    changed = await content.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[
            ReplaceItem(
                prompt_ref.item_id,
                PromptContent(
                    kind="prompt", name="New annotation prompt", text="{labels} {document}"
                ),
            )
        ],
        actor=actor,
        admit_pins=admit_any_pins,
    )
    newer = CollectionVersionRef(view.record.collection_id, changed.diff.head)
    assert await discovery.index_at(newer) is not first_index
    # A step still pins its old prompt after the library advances.
    assert await discovery.usages(newer, prompt) == usages
    assert (await discovery.find(version, "New annotation prompt", kinds=[ProjectItemKind.PROMPT]))[
        0
    ].item.name != "New annotation prompt"


@pytest.mark.asyncio
async def test_search_limits_are_validated(content_module: ContentModule) -> None:
    project = ProjectId.generate()
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional prompt",
        actor=UserId.generate(),
        edits=[CreateItem(PromptContent(kind="prompt", name="One", text="One"))],
        admit_pins=admit_any_pins,
    )
    version = CollectionVersionRef(view.record.collection_id, view.diff.head)
    with pytest.raises(DmwError):
        await content_module.process_discovery.find(version, "One", limit=0)


@pytest.mark.asyncio
async def test_tool_step_outputs_come_from_the_existing_catalogue(
    content_module: ContentModule,
) -> None:
    step = StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "tool",
                "name": "Check proposed content",
                "description": "Run the checks.",
                "tool": "builtin:run_checks@1",
                "inputs": {"change_set": {"source": "input", "input": "proposal"}},
                "input_slots": {"proposal": {"accepts": ["change_set"], "required": True}},
                "parameters": {},
                "propose": None,
                "requirements": [],
                "limits": None,
            },
        }
    )
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="A reusable check step",
        actor=UserId.generate(),
        edits=[CreateItem(step)],
        admit_pins=admit_any_pins,
    )
    version = CollectionVersionRef(view.record.collection_id, view.diff.head)
    (hit,) = await content_module.process_discovery.find(version, "check_report")
    assert hit.item.details["outputs"] == {"report": ["check_report"]}
    assert hit.item.details["input_slots"] == {
        "proposal": {"accepts": ["change_set"], "required": True}
    }
    assert hit.item.details["tools"] == ["builtin:run_checks@1"]
