"""A library pin moving by itself in RG's shape, under the name rule (workflow-names WN-1, WN-3b;
the orchestrator's condition of 4 Nov 08:13). At deploy, "Pin the DMW library" moves every
project's pin without a person (`LibraryUpdates`, `ProjectStartService.pin_edit`). A refusal
there would fail the deploy, so the move must not meet the rule. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import SubWorkflowUse
from dmw.content.public.project import CreateItem, DeriveItem, ProjectItemKind, ReplaceItem
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.library_derivation_support import (
    library_with_root,
    merged,
    pinning_project,
    sequence,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule


@pytest.mark.asyncio
async def test_moving_a_pin_past_a_fork_holding_a_library_name_writes_only_the_bindings(
    content_module: ContentModule,
) -> None:
    """Spec: the orchestrator's condition of 4 Nov 08:13. RG's shape: the project's own fork of
    a library Workflow holds that Workflow's name, and another of its Workflows places the
    library original. The library's next version changes that Workflow; the deploy's own pin edit
    moves the pin. It writes only the bindings artifact, so nothing is refused; the Workflow
    placing the original keeps the exact version it pins, and the project goes on offering its
    fork under that name (WN-5)."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    original = await content_module.process_items.open_workflow(library.flow)
    fork_id = ItemId.generate()
    forked = original.model_copy(update={"description": "The project's own annotation."})
    view = await merged(
        content_module,
        project,
        [DeriveItem(source=library.flow, content=forked, within=None, item_id=fork_id)],
    )
    (fork,) = (item.new for item in view.diff.items if item.item_id == fork_id)
    placing = sequence("Uses the original", {"key": "inner", "workflow": str(library.flow)})
    view = await merged(content_module, project, [CreateItem(placing)])
    uses = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Uses the original"))
    library_next = original.model_copy(update={"description": "The library's next annotation."})
    await merged(
        content_module,
        library.project,
        [ReplaceItem(library.flow.item_id, library_next, based_on=library.flow.version)],
    )

    pin = await content_module.project_starts.pin_edit(project, library.project)
    assert pin is not None
    moved = await merged(content_module, project, [pin.edit])

    assert [(item.kind, item.change) for item in moved.diff.items] == [
        (ProjectItemKind.ARTIFACT, FileChangeKind.MODIFIED)
    ]
    kept = await content_module.process_items.open_workflow(uses)
    inner = next(use for use in kept.steps if isinstance(use, SubWorkflowUse))
    assert inner.workflow == str(library.flow)
    latest = await content_module.project_content.latest_version(project)
    listing = await content_module.process_contracts.list_workflows(latest, text_filter=None)
    assert [entry.reference for entry in listing.workflows if entry.name == original.name] == [fork]
