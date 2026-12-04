"""The MongoDB adapter of review requests (curation-ui.md CU-10): a round trip, the open
requests to one person, and one winner when two people answer the same request."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.persistence.mongo import MongoContentRecords
from dmw.content.public.reviews import ReviewRequest, ReviewRequestId, ReviewRequestState
from dmw.content.reviews.requests import ReviewRequestEvent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ChangeSetId, UserId
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ADA: Final = UserId.generate()
CY: Final = UserId.generate()


def _now() -> datetime:
    now = datetime.now(UTC)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


async def test_review_requests_round_trip_and_one_answer_wins(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoContentRecords(connection)
        await records.ensure_ready()
        request = ReviewRequest(
            request_id=ReviewRequestId.generate(),
            change_set_id=ChangeSetId.generate(),
            asked_by=ADA,
            asked=CY,
            unit_keys=("term:https://example.org/fictional#Abbey",),
            note="Is Abbey a Monastery?",
            state=ReviewRequestState.OPEN,
            at=_now(),
            history=(),
            revision=1,
        )
        await records.review_requests.insert(request)
        assert await records.review_requests.find(request.request_id) == request
        assert await records.review_requests.list_open_to(CY, 10) == [request]
        assert await records.review_requests.list_for(request.change_set_id) == [request]

        declined = request.with_event(ReviewRequestEvent.DECLINE, actor=CY, at=_now(), reason="No")
        withdrawn = request.with_event(ReviewRequestEvent.WITHDRAW, actor=ADA, at=_now(), reason="")
        outcomes = await asyncio.gather(
            records.review_requests.replace(declined),
            records.review_requests.replace(withdrawn),
            return_exceptions=True,
        )

        failures = [outcome for outcome in outcomes if isinstance(outcome, DmwError)]
        assert len(failures) == 1, "two answers on one revision: exactly one wins"
        assert failures[0].code is ErrorCode.CONTENT_VERSION_CONFLICT
        assert await records.review_requests.find(request.request_id) in (declined, withdrawn)
        assert await records.review_requests.list_open_to(CY, 10) == []
