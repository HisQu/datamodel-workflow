"""The MongoDB adapter of review subjects (ADR-0026-D3): one per change set, the first claim
wins, also when two claims race, and every later claim reads it."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.public.reviews import ReviewSubject
from dmw.kernel.ids import ChangeSetId, ThreadId
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _subject(change_set_id: ChangeSetId) -> ReviewSubject:
    now = datetime.now(UTC)
    return ReviewSubject(
        change_set_id=change_set_id,
        thread_id=ThreadId.generate(),
        step_key="review",
        claimed_at=now.replace(microsecond=now.microsecond // 1000 * 1000),
    )


async def test_the_first_claim_of_a_change_sets_review_wins(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        change_set_id = ChangeSetId.generate()
        assert await records.review_subjects.find(change_set_id) is None

        first, second = _subject(change_set_id), _subject(change_set_id)
        claimed = await asyncio.gather(
            records.review_subjects.claim(first), records.review_subjects.claim(second)
        )

        winner = await records.review_subjects.find(change_set_id)
        assert winner in {first, second}
        assert list(claimed) == [winner, winner]
        assert await records.review_subjects.claim(_subject(change_set_id)) == winner
