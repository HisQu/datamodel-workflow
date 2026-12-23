"""A merge an inconsistency blocks names its cause (reviews.md R-3): the items the change set
leaves as they are that state the individuals in contradiction, so the person revises or
retires those, not the change. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import ProjectItemKind, ReplaceItem
from dmw.kernel.ids import UserId
from tests.content.conflicts.test_conflict_check import CORE, EX, _core, _merged_base
from tests.support import admit_any_pins, in_a_strict_team

if TYPE_CHECKING:
    from dmw.content import ContentModule

PROPOSER: Final = UserId.generate()


@pytest.mark.asyncio
async def test_a_blocked_merge_names_the_unchanged_items_that_state_the_contradiction(
    content_module: ContentModule,
) -> None:
    # The base's example states that the fictional Gerold is a monk; the new core makes monks
    # no persons, though a monk is one: Gerold contradicts the change through the example.
    project, core = await _merged_base(content_module)
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Monks are no persons",
        edits=[
            ReplaceItem(
                item_id=core, content=_core(CORE + "ex:Monk owl:disjointWith ex:Person .\n")
            )
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    reviewed = await content_module.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset(),
        second_reviewer_required=in_a_strict_team,
    )

    blocks = reviewed.merge_blocks
    assert blocks is not None
    assert blocks.inconsistency_check_ids
    # The example, not the changed core nor the question, which states no individual.
    assert [(entry.item.kind, entry.item.name) for entry in blocks.contradicting_items] == [
        (ProjectItemKind.FEW_SHOT_EXAMPLE, "Monk in an abbey")
    ]
    [example] = blocks.contradicting_items
    # What in it contradicts: findings about Gerold, whom it states.
    assert example.findings
    assert all(finding.focus == f"<{EX}gerold>" for finding in example.findings)
    # No pin names it, so the change set may remove it as it stands.
    assert example.retirable


@pytest.mark.asyncio
async def test_a_consistent_head_names_no_contradicting_items(
    content_module: ContentModule,
) -> None:
    project, core = await _merged_base(content_module)
    view = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Abbeys are no persons",
        edits=[
            ReplaceItem(
                item_id=core, content=_core(CORE + "ex:Monastery owl:disjointWith ex:Person .\n")
            )
        ],
        actor=PROPOSER,
        admit_pins=admit_any_pins,
    )

    reviewed = await content_module.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset(),
        second_reviewer_required=in_a_strict_team,
    )

    assert reviewed.merge_blocks is not None
    assert not reviewed.merge_blocks.inconsistency_check_ids
    assert reviewed.merge_blocks.contradicting_items == ()
