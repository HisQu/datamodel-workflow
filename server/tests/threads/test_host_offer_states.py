"""T-9's hand-off both ways as one state machine: an offer the taker decides, a request
(F55, "Take over") the host decides; both expire unanswered, observed when read. No
database: the machine and the stored record's observed state. Fictional people only."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.domain.lifecycles import HOST_OFFER_STATE_MACHINE, HostOfferEvent, HostOfferState
from dmw.threads.persistence.sessions_offers import StoredHostOffer

CREATED = datetime(2026, 10, 27, 12, 0, tzinfo=UTC)


def _record(state: HostOfferState, lifetime: timedelta) -> StoredHostOffer:
    return StoredHostOffer(
        offer_id=uuid.uuid4(),
        thread_id=uuid.uuid4(),
        from_user=uuid.uuid4(),
        to_user=uuid.uuid4(),
        stored_state=state,
        created_at=CREATED,
        expires_at=CREATED + lifetime,
        decided_at=None,
        connector_id=uuid.uuid4() if state is HostOfferState.REQUESTED else None,
    )


@pytest.mark.parametrize(
    ("state", "event", "target"),
    [
        (HostOfferState.REQUESTED, HostOfferEvent.APPROVE, HostOfferState.ACCEPTED),
        (HostOfferState.REQUESTED, HostOfferEvent.DECLINE, HostOfferState.DECLINED),
        (HostOfferState.REQUESTED, HostOfferEvent.WITHDRAW, HostOfferState.WITHDRAWN),
        (HostOfferState.REQUESTED, HostOfferEvent.EXPIRE, HostOfferState.EXPIRED),
        # Only the host approves a request, and only the taker accepts an offer.
        (HostOfferState.REQUESTED, HostOfferEvent.ACCEPT, None),
        (HostOfferState.PENDING, HostOfferEvent.APPROVE, None),
    ],
)
def test_only_the_host_approves_a_request_and_only_the_taker_accepts_an_offer(
    state: HostOfferState, event: HostOfferEvent, target: HostOfferState | None
) -> None:
    if target is None:
        with pytest.raises(IllegalStateTransitionError):
            HOST_OFFER_STATE_MACHINE.apply(state, event)
    else:
        assert HOST_OFFER_STATE_MACHINE.apply(state, event) is target


@pytest.mark.parametrize(
    ("state", "lifetime"),
    [
        (HostOfferState.PENDING, timedelta(hours=24)),
        (HostOfferState.REQUESTED, timedelta(minutes=10)),
    ],
)
def test_an_open_offer_or_request_reads_as_expired_from_its_expiry(
    state: HostOfferState, lifetime: timedelta
) -> None:
    record = _record(state, lifetime)
    assert record.observed_state(CREATED + lifetime - timedelta(seconds=1)) is state
    assert record.observed_state(CREATED + lifetime) is HostOfferState.EXPIRED
