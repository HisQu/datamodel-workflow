"""Spec (Johannes, 3 Nov 09:06, through the orchestrator: "ontology-only library pin moves are
applied automatically, and announced in the project"; ADR-0037 D3 as amended on 2 Nov, MA-C1):
where a project's rules leave system changes to its curators, a library version that changes
nothing but the library's ontology modules, its DMW basis, is applied all the same, and its
change set says so. Any other library change still waits for a curator. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.project import CheckedGraph, CreateItem, OntologyModuleContent
from dmw.content.public.reviews import no_author
from dmw.content.public.services import SystemMergeStanding
from dmw.content.services.process.library_updates import LibraryUpdate
from dmw.kernel.ids import ProjectId, UserId
from tests.content.fictional_definitions import LABELS
from tests.content.process.test_project_libraries import (
    bindings_artifact,
    fictional_library,
    merged,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = pytest.mark.asyncio

INSTALLATION: Final = UserId.generate()
TERMS: Final = OntologyModuleContent(
    kind="ontology_module",
    name="Fictional library terms",
    turtle=(
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "<https://example.invalid/fictional/terms#Office> a owl:Class .\n"
    ),
    graph=CheckedGraph.MODEL,
)


async def _for_its_curators(
    _project: ProjectId, _touched: Sequence[ItemLocation]
) -> SystemMergeStanding | None:
    """MA-C1 off: the project's rules leave system changes to its curators."""
    return None


async def _the_installation(
    _project: ProjectId, touched: Sequence[ItemLocation]
) -> SystemMergeStanding | None:
    """The installation's standing for a move of the DMW basis alone."""
    return SystemMergeStanding(covered_items=frozenset(touched), second_reviewer_required=no_author)


async def _pinning(content: ContentModule, library: ProjectId) -> ProjectId:
    """A project of its own items, pinning the library's latest version."""
    pinned = await content.project_content.latest_version(library)
    project = ProjectId.generate()
    await merged(content, project, [CreateItem(LABELS)])
    bindings = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(pinned)})
    await merged(content, project, [CreateItem(bindings)])
    return project


async def _pins(content: ContentModule, project: ProjectId, library: ProjectId) -> object:
    found = await content.project_libraries.bindings(
        await content.project_content.latest_version(project)
    )
    assert found is not None
    return found.bindings.library_versions[library]


async def _keep_current(
    content: ContentModule, project: ProjectId, library: ProjectId
) -> LibraryUpdate:
    return await content.library_updates.keep_current(
        project,
        library,
        actor=INSTALLATION,
        admission=admit_any_pins,
        standing=_for_its_curators,
        basis_standing=_the_installation,
    )


async def test_a_move_of_the_ontology_alone_is_applied_and_announced(
    content_module: ContentModule,
) -> None:
    library, _first, _step, _flow = await fictional_library(content_module)
    project = await _pinning(content_module, library)
    await merged(content_module, library, [CreateItem(TERMS)])
    latest: CollectionVersionRef = await content_module.project_content.latest_version(library)

    update = await _keep_current(content_module, project, library)

    assert update is LibraryUpdate.APPLIED
    assert await _pins(content_module, project, library) == latest
    assert await content_module.library_updates.waiting_update(project, library) is None
    (applied,) = [
        record
        for record in await content_module.project_change_sets.list_change_sets(
            project, state=None, limit=50
        )
        if record.opened_by == INSTALLATION
    ]
    assert "only the DMW basis" in applied.description


async def test_any_other_library_change_still_waits_for_a_curator(
    content_module: ContentModule,
) -> None:
    library, _first, _step, _flow = await fictional_library(content_module)
    project = await _pinning(content_module, library)
    pinned = await _pins(content_module, project, library)
    await merged(content_module, library, [CreateItem(TERMS), CreateItem(LABELS)])

    update = await _keep_current(content_module, project, library)

    assert update is LibraryUpdate.WAITING
    assert await _pins(content_module, project, library) == pinned
    assert await content_module.library_updates.waiting_update(project, library) is not None
