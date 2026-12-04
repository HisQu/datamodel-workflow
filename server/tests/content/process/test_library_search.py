"""The search behind a reference walks the pinned libraries one at a time, nearest first
(process-governance.md PG-5). A library that cannot be read is its own cause: a problem at
the reference when a definition is checked, `dependency_unavailable` when a run resolves,
never "no such item". A disposable MongoDB holds the records; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem, ShapesContent
from dmw.content.services.process import version_catalog
from dmw.content.versioning.pygit2_store import Pygit2VersionStoreProvider
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_definitions import LABELS, REVIEW_STEP
from tests.content.process.test_project_libraries import (
    AUTHOR,
    bindings_artifact,
    fictional_library,
    merged,
    pinning_project,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import CollectionId

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_explicit_shapes_kind_finds_shapes_but_the_default_finds_only_process_items(
    mongo_content: ContentModule,
) -> None:
    """Spec: PK-9 / FR-THREAD-9: authoring agents discover the shapes they edit."""
    project = ProjectId.generate()
    view = await merged(
        mongo_content,
        project,
        [CreateItem(ShapesContent(kind="shapes", name="Fictional shapes", turtle=""))],
    )
    version = CollectionVersionRef(view.record.collection_id, view.diff.head)
    discovery = mongo_content.process_discovery
    assert await discovery.find(version, "Fictional shapes") == ()
    (hit,) = await discovery.find(version, "Fictional shapes", kinds=[ProjectItemKind.SHAPES])
    assert hit.item.name == "Fictional shapes"
    assert hit.item.kind is ProjectItemKind.SHAPES


async def test_a_library_step_shows_its_library_consumers_and_is_derived_not_replaced(
    mongo_content: ContentModule,
) -> None:
    """Spec: B5 / TB1-03, ADR-0037 D7: a project sees which Workflows of a library it pins use
    a library step, and an edit that would replace that step in the project names the
    library's project and says to derive it."""
    library, version, step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    latest = await mongo_content.project_content.latest_version(project)
    step_id = VersionRef.parse(step).item_id

    # Sol R1 S1, R2: an item of a project this one doesn't pin, or one the library made after
    # the pinned version, names no project.
    unpinned = await merged(mongo_content, ProjectId.generate(), [CreateItem(REVIEW_STEP)])
    (unrelated,) = unpinned.diff.items
    after_the_pin = await merged(mongo_content, library, [CreateItem(REVIEW_STEP)])
    (newer,) = after_the_pin.diff.items

    async def replace(item_id: ItemId) -> DmwError:
        with pytest.raises(DmwError) as refused:
            await mongo_content.project_change_sets.propose_change_set(
                project_id=project,
                title="Fictional edit of another project's step",
                edits=[ReplaceItem(item_id=item_id, content=REVIEW_STEP)],
                actor=AUTHOR,
                admit_pins=admit_any_pins,
            )
        return refused.value

    usages = await mongo_content.process_discovery.usages(latest, str(step_id))
    of_the_library = await replace(step_id)
    unnamed = [await replace(unrelated.item_id), await replace(newer.item_id)]

    assert [(str(usage.item.reference), usage.library) for usage in usages] == [(flow, library)]
    assert of_the_library.code is ErrorCode.RESOURCE_NOT_FOUND
    assert of_the_library.details["owning_project_id"] == str(library)
    # The web's one presenter says it by this reason, with the library's name (J2-09).
    assert of_the_library.details["reason"] == "held_by_library"
    assert "Derive it" in of_the_library.message
    for refused in unnamed:
        assert refused.code is ErrorCode.RESOURCE_NOT_FOUND
        assert "owning_project_id" not in refused.details
        assert "reason" not in refused.details


def _unavailable(
    monkeypatch: pytest.MonkeyPatch, library: CollectionVersionRef, code: ErrorCode
) -> None:
    """Opening the library's repository fails with `code` from now on."""
    opened = Pygit2VersionStoreProvider.open

    def open_store(provider: Pygit2VersionStoreProvider, collection: CollectionId) -> VersionStore:
        if collection == library.collection_id:
            raise DmwError(code, "The fictional library repository cannot be opened.")
        return opened(provider, collection)

    monkeypatch.setattr(Pygit2VersionStoreProvider, "open", open_store)


async def _two_libraries(
    content: ContentModule,
) -> tuple[ProjectId, tuple[CollectionVersionRef, str], tuple[CollectionVersionRef, str]]:
    """A project pinning two libraries; each as its version and its annotation step. The
    first sorts first (project IDs are time-ordered), so it is searched first."""
    first, first_version, first_step, _first_flow = await fictional_library(content)
    second, second_version, second_step, _second_flow = await fictional_library(content)
    assert str(first) < str(second)
    project = ProjectId.generate()
    pins = {str(first): str(first_version), str(second): str(second_version)}
    await merged(
        content,
        project,
        [CreateItem(LABELS), CreateItem(bindings_artifact(ModuleKind.PROJECT, libraries=pins))],
    )
    return project, (first_version, first_step), (second_version, second_step)


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        (ErrorCode.RESOURCE_NOT_FOUND, "its repository does not exist"),
        (ErrorCode.CONTENT_STORE_FAILED, "its repository cannot be opened"),
    ],
)
async def test_an_unreadable_library_is_reported_at_the_reference(
    mongo_content: ContentModule, monkeypatch: pytest.MonkeyPatch, code: ErrorCode, reason: str
) -> None:
    library, version, step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    reference = VersionRef.parse(flow)
    workflow = await mongo_content.process_items.open_workflow(reference)
    draft: JsonValue = workflow.model_dump(mode="json", by_alias=True)
    latest = await mongo_content.project_content.latest_version(project)
    _unavailable(monkeypatch, version, code)

    problems = await mongo_content.process_items.validate_definition(
        project, reference.item_id, draft
    )
    with pytest.raises(DmwError) as saving:
        await merged(mongo_content, project, [CreateItem(workflow)])
    with pytest.raises(DmwError) as running:
        await mongo_content.process_items.resolve_item(
            latest, PinnedItemSelector(version=step), ProjectItemKind.STEP
        )
    with pytest.raises(DmwError) as flattening:
        await mongo_content.process_items.flatten_workflow(reference, latest)

    assert {problem.path for problem in problems} == {
        f"content.steps.{index}.step" for index in range(3)
    }
    assert all(str(library) in problem.message for problem in problems)
    assert all(reason in problem.message for problem in problems)
    assert saving.value.code is ErrorCode.DEFINITION_INVALID
    assert reason in str(saving.value.details["problems"])
    for failed in (running.value, flattening.value):
        assert failed.code is ErrorCode.DEPENDENCY_UNAVAILABLE
        assert failed.details["resource_kind"] == "library"
        assert failed.details["library"] == str(library)


async def test_a_hit_in_the_project_opens_no_library(
    mongo_content: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    library, version, _step, _flow = await fictional_library(mongo_content)
    project, labels = await pinning_project(mongo_content, library, version)
    latest = await mongo_content.project_content.latest_version(project)
    _unavailable(monkeypatch, version, ErrorCode.CONTENT_STORE_FAILED)

    resolved = await mongo_content.process_items.resolve_item(
        latest, PinnedItemSelector(version=labels), ProjectItemKind.LABEL_LIST
    )

    assert str(resolved) == labels


async def test_a_nearer_library_answers_before_a_later_one_is_opened(
    mongo_content: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, (_first_version, first_step), (second_version, second_step) = await _two_libraries(
        mongo_content
    )
    latest = await mongo_content.project_content.latest_version(project)
    _unavailable(monkeypatch, second_version, ErrorCode.CONTENT_STORE_FAILED)

    found = await mongo_content.process_items.resolve_item(
        latest, PinnedItemSelector(version=first_step), ProjectItemKind.STEP
    )
    with pytest.raises(DmwError) as later:
        await mongo_content.process_items.resolve_item(
            latest, PinnedItemSelector(version=second_step), ProjectItemKind.STEP
        )

    assert str(found) == first_step
    assert later.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE


async def test_one_search_opens_a_bounded_number_of_libraries(
    mongo_content: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    project, (_first_version, first_step), (_second_version, second_step) = await _two_libraries(
        mongo_content
    )
    latest = await mongo_content.project_content.latest_version(project)
    absent = _absent_version(first_step)
    with pytest.raises(DmwError) as searched_all:
        await mongo_content.process_items.resolve_item(
            latest, PinnedItemSelector(version=absent), ProjectItemKind.STEP
        )
    monkeypatch.setattr(version_catalog, "MAXIMUM_LIBRARY_OPENS", 1)

    within = await mongo_content.process_items.resolve_item(
        latest, PinnedItemSelector(version=first_step), ProjectItemKind.STEP
    )
    with pytest.raises(DmwError) as beyond:
        await mongo_content.process_items.resolve_item(
            latest, PinnedItemSelector(version=second_step), ProjectItemKind.STEP
        )
    with pytest.raises(DmwError) as nowhere:
        await mongo_content.process_items.resolve_item(
            latest, PinnedItemSelector(version=absent), ProjectItemKind.STEP
        )

    assert searched_all.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert str(within) == first_step
    assert beyond.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert "at most 1 library repositories" in beyond.value.message
    assert nowhere.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE


def _absent_version(reference: str) -> str:
    """The same item at a version no repository holds."""
    return f"{VersionRef.parse(reference).item_id}@{'1' * 40}"
