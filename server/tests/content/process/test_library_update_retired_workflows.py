"""Spec: ADR-0037 D3 as amended on 2 Nov, F144, and bindings.md's `workflows` (process-
governance.md PG-5): the library update pins the latest version keeping every other pin,
role and Workflow. A library Workflow the new version no longer holds (retired, as the
library seed's `retired` does) cannot stay named: it has no version there, so the library
shapes would hold the update for the project's curators. The update stops naming it and
its note says which. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.bindings import ModuleKind
from dmw.content.public.project import CreateItem, ProjectItemKind, RemoveItem
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.test_project_libraries import (
    ROLE,
    bindings_artifact,
    fictional_library,
    merged,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.project.item_kinds import ItemLocation
    from dmw.content.services.reviews.system_changes import SystemMergeStanding

pytestmark = pytest.mark.asyncio

INSTALLATION: Final = UserId.generate()


async def _for_its_curators(
    _project: ProjectId, _touched: Sequence[ItemLocation]
) -> SystemMergeStanding | None:
    """MA-C1 off: the update waits as the project's offer, so its note can be read."""
    return None


async def test_the_update_stops_naming_a_library_workflow_its_new_version_retired(
    content_module: ContentModule,
) -> None:
    library, first, _, retired_reference = await fictional_library(content_module)
    retired = VersionRef.parse(retired_reference)
    kept_workflow = await _another_workflow(content_module, library, retired)
    pinned = await content_module.project_content.latest_version(library)
    project = await _project_running(content_module, library, pinned, [retired, kept_workflow])
    await merged(
        content_module,
        library,
        [RemoveItem(kind=ProjectItemKind.WORKFLOW, item_id=retired.item_id)],
    )
    assert first != pinned

    await content_module.library_updates.keep_current(
        project,
        library,
        actor=INSTALLATION,
        admission=admit_any_pins,
        standing=_for_its_curators,
        basis_standing=_for_its_curators,
    )

    waiting = await content_module.library_updates.waiting_update(project, library)
    assert waiting is not None
    view = await content_module.project_change_sets.change_set_view(waiting)
    found = await content_module.project_libraries.bindings(
        CollectionVersionRef(view.record.collection_id, view.diff.head)
    )
    assert found is not None
    assert found.bindings.workflows == (str(kept_workflow.item_id),)
    assert found.bindings.library_versions[library] == (
        await content_module.project_content.latest_version(library)
    )
    assert "Annotate and model" in view.record.description


async def _another_workflow(
    content_module: ContentModule, library: ProjectId, like: VersionRef
) -> VersionRef:
    """A second library Workflow, which the new version keeps."""
    current = await content_module.project_content.open_item(like)
    assert isinstance(current, ProcessItemVersion)
    renamed = current.content.model_copy(update={"name": "Annotate again"})
    view = await merged(content_module, library, [CreateItem(renamed)])
    return VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Annotate again"))


async def _project_running(
    content_module: ContentModule,
    library: ProjectId,
    pinned: CollectionVersionRef,
    workflows: Sequence[VersionRef],
) -> ProjectId:
    """A project with its own label list, pinning `pinned` and naming `workflows` by hand."""
    project = ProjectId.generate()
    view = await merged(content_module, project, [CreateItem(LABELS)])
    labels = ItemId.parse(
        new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name).split("@")[0]
    )
    bindings = bindings_artifact(
        ModuleKind.PROJECT, libraries={str(library): str(pinned)}, roles={ROLE: str(labels)}
    )
    assert isinstance(bindings.content, dict)
    named = bindings.model_copy(
        update={"content": {**bindings.content, "workflows": [str(w.item_id) for w in workflows]}}
    )
    await merged(content_module, project, [CreateItem(named)])
    return project
