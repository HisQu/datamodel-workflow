"""A project's derived copy replaces its library source there (process-governance.md PG-6a):
the library Workflow an active own Workflow was derived from is not offered in that project,
whatever the copy is named (`workflow_offers`), so no list or start chooser shows it. Only
while the copy is active, and only in that project: another project pinning the same library
still gets the source, and a start that names the source still runs. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_refs import GivenType
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.public.project import DeriveItem, ProjectItemKind, ReplaceItem
from tests.content.process.library_derivation_support import (
    by_kind,
    library_with_root,
    merged,
    pinning_project,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.process.workflows import WorkflowContent
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import VersionRef
    from tests.content.process.library_derivation_support import Library

DOCUMENT: Final = (GivenType(types=(BaseType.DOCUMENT.value,)),)
"""What a start from a document has at hand."""
COPY_NAME: Final = "Our own root"
"""The copy's name, unlike the source's, so the rule of one Workflow per name hides nothing."""


async def _listed(content: ContentModule, project: ProjectId) -> set[ItemId]:
    """The Workflows the project's lists offer."""
    latest = await content.project_content.latest_version(project)
    listing = await content.process_contracts.list_workflows(latest, text_filter=None)
    return {entry.reference.item_id for entry in listing.workflows}


async def _offered(content: ContentModule, project: ProjectId) -> set[ItemId]:
    """The Workflows a start from a document is offered in the project."""
    latest = await content.project_content.latest_version(project)
    eligible = await content.process_contracts.eligible_workflows(latest, DOCUMENT, None)
    return {entry.reference.item_id for entry in eligible}


async def _derived(content: ContentModule) -> tuple[Library, ProjectId, ProjectId, VersionRef]:
    """A library and two projects pinning it; the first derives the library's root under a
    name of its own. The library, both projects and the copy."""
    library, version = await library_with_root(content)
    runs = (str(library.root.item_id),)
    project = await pinning_project(content, library, version, runs=runs)
    other = await pinning_project(content, library, version, runs=runs)
    root = await content.process_items.open_workflow(library.root)
    renamed = root.model_copy(update={"name": COPY_NAME})
    view = await merged(
        content, project, [DeriveItem(source=library.root, content=renamed, within=None)]
    )
    ((_added, copy),) = by_kind(view, ProjectItemKind.WORKFLOW)
    return library, project, other, copy


@pytest.mark.asyncio
async def test_in_the_project_its_active_copy_replaces_the_library_workflow(
    content_module: ContentModule,
) -> None:
    library, project, other, copy = await _derived(content_module)

    listed = await _listed(content_module, project)
    offered = await _offered(content_module, project)

    assert copy.item_id in listed
    assert copy.item_id in offered
    assert library.root.item_id not in listed
    assert library.root.item_id not in offered
    assert library.root.item_id in await _listed(content_module, other)
    assert library.root.item_id in await _offered(content_module, other)


@pytest.mark.asyncio
async def test_the_source_is_offered_again_once_the_copy_is_deprecated(
    content_module: ContentModule,
) -> None:
    library, project, _other, copy = await _derived(content_module)
    stored: WorkflowContent = await content_module.process_items.open_workflow(copy)
    deprecated = ItemLifecycle(state=LifecycleState.DEPRECATED, replaced_by="none")
    await merged(
        content_module,
        project,
        [
            ReplaceItem(
                copy.item_id,
                stored.model_copy(update={"lifecycle": deprecated}),
                based_on=copy.version,
            )
        ],
    )

    assert library.root.item_id in await _listed(content_module, project)
    assert library.root.item_id in await _offered(content_module, project)


@pytest.mark.asyncio
async def test_a_start_that_names_the_source_still_runs_it(content_module: ContentModule) -> None:
    """The rule chooses what is offered; it refuses nothing a Run pins."""
    library, project, _other, _copy = await _derived(content_module)
    latest = await content_module.project_content.latest_version(project)

    assert await content_module.process_lifecycles.starts_new_work(library.root, latest)
