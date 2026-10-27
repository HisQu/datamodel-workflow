"""What the person merging confirmed is kept with the merge decision in MongoDB, so the label
index can be rebuilt from it (ADR-0033, built provisionally). Fictional values only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.public.reviews import ReleaseNote, ReviewDecision, ReviewDecisionKind
from dmw.content.public.versions import VersionBump
from dmw.content.reviews.model import ReviewDecisionId
from dmw.kernel.ids import ChangeSetId, ItemId, UserId
from dmw.kernel.refs import GitObjectId
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_merge_decision_keeps_the_confirmed_bumps(tmp_path: Path) -> None:
    prompt = ItemId.generate()
    now = datetime.now(UTC)
    decision = ReviewDecision(
        decision_id=ReviewDecisionId.generate(),
        change_set_id=ChangeSetId.generate(),
        reviewed_head=GitObjectId("3b18e512dba79e4c8300dd08aeb37f8e728b8dad"),
        reviewer=UserId.generate(),
        kind=ReviewDecisionKind.MERGE,
        covered_items=frozenset(),
        comment="Fine.",
        acknowledgement=None,
        at=now.replace(microsecond=now.microsecond // 1000 * 1000),
        release=ReleaseNote(
            note="Better date handling",
            version_bump=VersionBump.MINOR,
            item_bumps={prompt: VersionBump.PATCH},
        ),
    )
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        await records.review_decisions.insert(decision)
        (stored,) = await records.review_decisions.list_for(decision.change_set_id)
        assert stored.release == decision.release
