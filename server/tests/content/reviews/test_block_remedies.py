"""Each merge block names what moves it on (#336, reviews.md R-3, ADR-0044): module B serves the
existing review actions per blocking group, and none of them merges past a block. Real path:
module B's rule and the review body built from the in-memory content module's own review.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.routes.content.reviews.merge_block_bodies import MergeBlocksBody
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    ReplaceItem,
    ShapesContent,
)
from dmw.content.public.reviews import BlockGroup, ReviewActionName, block_remedies
from dmw.content.public.services import NO_MAINTAINED_BLOCKS
from tests.content.conflicts.test_conflict_check import CORE, _core, _merged_base
from tests.content.reviews.test_contradicting_items import PROPOSER
from tests.content.reviews.test_shape_blocks import MONKS_HAVE_NAMES, _example, _merged, _propose
from tests.fictional_ontologies import PREFIXES
from tests.support import admit_any_pins, in_a_strict_team

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.reviews import ReviewView

SEND_BACK, CHECK = ReviewActionName.REQUEST_CHANGES, ReviewActionName.RERUN_CONFLICT_CHECK


def _remedies(review: ReviewView) -> dict[BlockGroup, list[ReviewActionName]]:
    assert review.merge_blocks is not None
    return MergeBlocksBody.of(review.merge_blocks, NO_MAINTAINED_BLOCKS).remedies


@pytest.mark.parametrize("group", list(BlockGroup))
def test_every_block_names_a_way_on_and_none_merges_or_approves_past_it(group: BlockGroup) -> None:
    # R-3: "No acknowledgement overrides it": an acknowledgement is part of a merge.
    remedies = block_remedies([group])[group]

    assert remedies
    assert ReviewActionName.MERGE not in remedies
    assert ReviewActionName.APPROVE not in remedies


@pytest.mark.asyncio
async def test_a_new_shapes_violation_is_sent_back_or_checked_again(
    content_module: ContentModule,
) -> None:
    core = PREFIXES + 'ex:Monk a owl:Class ; rdfs:label "Monk"@en .\n'
    project, _ = await _merged(
        content_module,
        [
            CreateItem(OntologyModuleContent(kind="ontology_module", name="Core", turtle=core)),
            CreateItem(
                ShapesContent(kind="shapes", name="Monks have names", turtle=MONKS_HAVE_NAMES)
            ),
        ],
    )
    _, nameless = await _propose(
        content_module, project, [CreateItem(_example("A nameless monk", "ex:anno a ex:Monk ."))]
    )

    assert _remedies(nameless) == {BlockGroup.SHAPE_VIOLATIONS: [SEND_BACK, CHECK]}


@pytest.mark.asyncio
async def test_an_inconsistency_is_sent_back_or_checked_again(
    content_module: ContentModule,
) -> None:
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
    review = await content_module.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset(),
        second_reviewer_required=in_a_strict_team,
    )

    assert _remedies(review)[BlockGroup.INCONSISTENCY] == [SEND_BACK, CHECK]
