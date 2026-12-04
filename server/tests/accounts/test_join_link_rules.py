"""A join link's state and terms (#192.2): what it admits at a given time, and the bounds a new
link must keep. Pure, no database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from dmw.accounts.domain.identifiers import GroupId, JoinLinkId
from dmw.accounts.domain.join_links import (
    MAXIMUM_JOIN_LINK_USES,
    JoinLink,
    JoinLinkState,
    JoinLinkTerms,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId

MADE = datetime(2026, 11, 15, 9, 0, tzinfo=UTC)


def _link(*, uses: int = 0, revoked: bool = False) -> JoinLink:
    return JoinLink(
        id=JoinLinkId.generate(),
        project_id=ProjectId.generate(),
        group_id=GroupId.generate(),
        made_by=UserId.generate(),
        made_at=MADE,
        expires_at=MADE + timedelta(days=7),
        maximum_uses=3,
        uses=uses,
        revoked_by=UserId.generate() if revoked else None,
        revoked_at=MADE if revoked else None,
    )


def test_a_link_admits_until_it_expires_is_used_up_or_is_revoked() -> None:
    before_expiry = MADE + timedelta(days=7) - timedelta(seconds=1)

    assert _link(uses=2).observed_state(before_expiry) is JoinLinkState.ACTIVE
    assert _link().observed_state(MADE + timedelta(days=7)) is JoinLinkState.EXPIRED
    assert _link(uses=3).observed_state(MADE) is JoinLinkState.USED_UP
    # Revoked says revoked, whatever else holds; a used-up link past its expiry says expired.
    assert _link(uses=3, revoked=True).observed_state(MADE + timedelta(days=8)) is (
        JoinLinkState.REVOKED
    )
    assert _link(uses=3).observed_state(MADE + timedelta(days=8)) is JoinLinkState.EXPIRED


@pytest.mark.parametrize(
    ("lifetime", "uses"),
    [
        (timedelta(minutes=59), 1),
        (timedelta(days=90, seconds=1), 1),
        (timedelta(days=1), 0),
        (timedelta(days=1), MAXIMUM_JOIN_LINK_USES + 1),
    ],
)
def test_a_new_link_holds_one_hour_to_90_days_for_1_to_1000_people(
    lifetime: timedelta, uses: int
) -> None:
    with pytest.raises(DmwError) as refused:
        JoinLinkTerms(group_id=GroupId.generate(), lifetime=lifetime, maximum_uses=uses)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    JoinLinkTerms(group_id=GroupId.generate(), lifetime=timedelta(days=90), maximum_uses=1000)
