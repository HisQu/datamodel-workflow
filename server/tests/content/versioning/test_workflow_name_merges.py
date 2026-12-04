"""One current Workflow per name where trees combine (workflow-names WN-1; Sol r1 S2; the
orchestrator, 4 Nov 08:53: refuse the second merge, as a unique index refuses a second row).
Fictional texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from tests.content.project.test_exact_item_proposals import CHECK_STEP, _workflow
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

pytestmark = pytest.mark.asyncio

AUTHOR: Final = UserId.generate()


async def _proposed(
    content: ContentModule, project: ProjectId, edit: CreateItem, *, exact: bool = False
) -> ChangeSetView:
    return await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional proposal",
        edits=[edit],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
        exact_items=exact,
    )


async def _merge(content: ContentModule, view: ChangeSetView) -> None:
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )


async def test_a_second_open_change_set_adding_a_workflow_under_a_name_merged_since_is_refused(
    content_module: ContentModule,
) -> None:
    """Spec: WN-1 at merge admission (the orchestrator's option 2 of 4 Nov 08:53). Two change
    sets open at once each add a Workflow named "Check" (case and spaces aside); neither tree
    holds the name when proposed, so the rule converts nothing. The first merges; the second is
    refused, naming the Workflow merged since: rename yours, or edit that one."""
    project = ProjectId.generate()
    step = await _proposed(content_module, project, CreateItem(CHECK_STEP))
    await _merge(content_module, step)
    pinned = str(step.diff.items[0].new)
    first = await _proposed(content_module, project, CreateItem(_workflow("Check", pinned)))
    second = await _proposed(content_module, project, CreateItem(_workflow("check", pinned)))
    await _merge(content_module, first)
    merged = next(item for item in first.diff.items if item.kind is ProjectItemKind.WORKFLOW)

    with pytest.raises(DmwError) as refused:
        await _merge(content_module, second)

    assert refused.value.code is ErrorCode.CHANGE_SET_MERGE_CONFLICT
    assert refused.value.message == (
        "A Workflow named “Check” was merged since this change set was proposed: rename yours, "
        "or edit that one."
    )
    assert refused.value.details["workflow"] == str(merged.new)


async def test_a_change_set_updated_from_main_since_still_may_not_add_a_second_workflow(
    content_module: ContentModule,
) -> None:
    """Spec: as above, after the second change set takes in `main` (`update_from_main`): the
    Workflow merged since is now in both trees' common base, but it took the name after the
    change set was proposed, so the second merge is still refused."""
    project = ProjectId.generate()
    step = await _proposed(content_module, project, CreateItem(CHECK_STEP))
    await _merge(content_module, step)
    pinned = str(step.diff.items[0].new)
    first = await _proposed(content_module, project, CreateItem(_workflow("Check", pinned)))
    second = await _proposed(content_module, project, CreateItem(_workflow("check", pinned)))
    await _merge(content_module, first)
    updated = await content_module.project_change_sets.update_from_main(
        second.record.change_set_id, expected_head=second.diff.head, actor=AUTHOR
    )

    with pytest.raises(DmwError) as refused:
        await _merge(content_module, updated)

    assert refused.value.code is ErrorCode.CHANGE_SET_MERGE_CONFLICT


async def test_a_replay_that_keeps_a_held_names_second_workflow_as_recorded_still_merges(
    content_module: ContentModule,
) -> None:
    """Spec: WN-3f with the design lead's change A: a replay reproduces the past exactly, and its
    recorded states may hold two Workflows under one name (the library's states 21 to 25). Such a
    change set is proposed with `exact_items` over a tree that already held the name, so nothing
    was merged since under it, and the merge stands."""
    project = ProjectId.generate()
    step = await _proposed(content_module, project, CreateItem(CHECK_STEP))
    await _merge(content_module, step)
    pinned = str(step.diff.items[0].new)
    await _merge(
        content_module,
        await _proposed(content_module, project, CreateItem(_workflow("Check", pinned))),
    )
    replayed = await _proposed(
        content_module, project, CreateItem(_workflow("Check", pinned)), exact=True
    )

    await _merge(content_module, replayed)

    record = await content_module.change_sets.change_set(replayed.record.change_set_id)
    assert record.merge is not None
