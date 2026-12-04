"""Spec: ADR-0044 and Johannes, 3 Nov 09:42 ("update all the parts that depend on ontology
together"). A change that leaves an artifact out of date, which a tool step builds but the
project doesn't keep up to date yet, offers to keep it up to date; taking the offer declares it
in this change set, so its rebuild joins the change set and the merge waits for it. An artifact
no step builds gets no offer, and a step that can't keep it up to date says why. Fictional
content (`maintained_support.py`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import OntologyModuleContent, ReplaceItem
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.content.process.maintained_support import (
    AUTHOR,
    EXTRA_MODULE,
    commit_edits,
    fictional_world,
    properties_artifact,
)
from tests.fictional_ontologies import CORE_TURTLE, PREFIXES

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from tests.content.process.maintained_support import World

pytestmark = pytest.mark.asyncio


async def _module_changed(world: World) -> ChangeSetView:
    return await world.propose(
        [
            ReplaceItem(
                world.items["module"],
                OntologyModuleContent(
                    kind="ontology_module",
                    name="Core",
                    turtle=CORE_TURTLE + EXTRA_MODULE[len(PREFIXES) :],
                ),
            )
        ]
    )


async def test_taking_the_offer_rebuilds_the_artifact_in_this_change_set(
    content_module: ContentModule,
) -> None:
    world = await fictional_world(content_module, maintained=False)
    view = await _module_changed(world)
    guideline = world.items["guideline"]

    (offer,) = await content_module.maintain_offers.offers(
        view.record.change_set_id, [guideline], head=view.diff.head
    )
    assert (offer.role, offer.declaration.step, offer.problem) == (
        "annotation_guideline",
        world.step,
        None,
    )
    assert await content_module.maintained_items.rebuild_due(view.record.change_set_id) is None

    kept = await content_module.maintain_offers.keep_up_to_date(
        view.record.change_set_id, guideline, expected_head=view.diff.head, actor=AUTHOR
    )

    after = await content_module.maintained_items.at(await world.head(kept))
    (verdict,) = after.verdicts
    assert (verdict.item_id, verdict.declaration.step) == (guideline, world.step)
    due = await content_module.maintained_items.rebuild_due(view.record.change_set_id)
    assert due is not None, "the rebuild joins this change set"
    assert [item.item_id for item in due.items] == [guideline]
    assert not await content_module.maintain_offers.offers(
        view.record.change_set_id, [guideline], head=kept.diff.head
    ), "kept up to date now: nothing more to offer"


async def test_an_artifact_no_step_builds_gets_no_offer_and_cannot_be_kept(
    content_module: ContentModule,
) -> None:
    world = await fictional_world(content_module, maintained=False)
    view = await _module_changed(world)
    properties = world.items["properties"]

    assert not await content_module.maintain_offers.offers(
        view.record.change_set_id, [properties], head=view.diff.head
    )
    with pytest.raises(DmwError) as refused:
        await content_module.maintain_offers.keep_up_to_date(
            view.record.change_set_id, properties, expected_head=view.diff.head, actor=AUTHOR
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_a_step_that_cannot_keep_it_up_to_date_says_why_and_is_refused(
    content_module: ContentModule,
) -> None:
    """Its tool and step are not merged yet (P-5): only reviewed versions rebuild."""
    world = await fictional_world(
        content_module, maintained=False, producer_merged=False, rebuilt=False
    )
    guideline = world.items["guideline"]
    view = world.setup

    (offer,) = await content_module.maintain_offers.offers(
        view.record.change_set_id, [guideline], head=view.diff.head
    )
    assert offer.problem is not None
    assert "not merged yet" in offer.problem
    with pytest.raises(DmwError) as refused:
        await content_module.maintain_offers.keep_up_to_date(
            view.record.change_set_id, guideline, expected_head=view.diff.head, actor=AUTHOR
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE


async def test_taking_the_offer_on_a_head_that_moved_is_a_version_conflict(
    content_module: ContentModule,
) -> None:
    """The offer is taken at the head the review showed; a newer head is read again first."""
    world = await fictional_world(content_module, maintained=False)
    view = await _module_changed(world)
    moved = await commit_edits(
        content_module,
        view,
        [ReplaceItem(world.items["properties"], properties_artifact("http://example.invalid/p"))],
    )
    assert moved.diff.head != view.diff.head

    with pytest.raises(DmwError) as refused:
        await content_module.maintain_offers.keep_up_to_date(
            view.record.change_set_id,
            world.items["guideline"],
            expected_head=view.diff.head,
            actor=AUTHOR,
        )
    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
