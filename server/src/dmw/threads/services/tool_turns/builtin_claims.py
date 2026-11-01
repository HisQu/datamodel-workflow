"""Claims on built-in turns: a lease and a fencing token (ADR-0026-D5).

A process runs a built-in turn only while it holds the turn's claim. Claiming a queued
turn moves it to `dispatched` with a new token and a lease of
`threads.tools.builtin_lease_seconds`; nothing waits for it. The holder renews the lease
while the tool runs, a third of the lease apart, and keeps its result on the turn's record
only while its token holds the claim. A claim another process took over is lost: the run is
cancelled and its result left to the new holder. Each step is a `Lease` command the turn's
record decides (`turn_control`); a null lease is never a claim.

Once a lease runs out, because its process stopped or stalled, the next sweep of any
process takes the turn over with a newer token. Effects carry the token, so their owner
refuses the stalled holder's late writes: module B for a merge (`ReviewService.merge`).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.structured_logging import log_fields
from dmw.threads.domain.turn_control import Lease, LeaseStep, Verdict
from dmw.threads.events import publish_state_changed

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from datetime import datetime, timedelta

    from dmw.kernel.events import EventBus
    from dmw.kernel.fencing import FencingToken
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage

_logger: Final = logging.getLogger(__name__)
_RENEWALS_PER_LEASE: Final = 3


class ClaimLost(Exception):  # noqa: N818 - a state, not a failure of the caller's
    """Another process took the turn over; this one must not write its result."""


@dataclass(frozen=True, slots=True)
class BuiltinTurnClaim:
    turn: TurnRecord
    token: FencingToken


@final
class BuiltinTurnClaims:
    __slots__ = ("_events", "_lease", "_now", "_storage")

    def __init__(
        self,
        storage: ThreadsStorage,
        events: EventBus,
        *,
        lease: timedelta,
        now: Callable[[], datetime],
    ) -> None:
        self._storage = storage
        self._events = events
        self._lease = lease
        self._now = now

    async def claim_queued(self, turn: TurnRecord) -> BuiltinTurnClaim | None:
        """Claim a queued built-in turn; `None` if another task or process did first, or its
        result was decided (a cancel)."""
        claim = await self._claimed(turn, LeaseStep.CLAIM)
        if claim is not None:
            await publish_state_changed(self._events, self._storage.threads, turn.thread_id)
        return claim

    async def expired(self) -> list[TurnRecord]:
        """Built-in turns whose lease has run out, to take over one at a time."""
        return await self._storage.turns.expired_claims(self._now())

    async def take_over(self, turn: TurnRecord) -> BuiltinTurnClaim | None:
        """Claim `turn`, read as expired, with a newer token; `None` if another process
        took it first, or its result is kept (to be delivered, never run). Take a turn over
        only when it can be recovered at once, so that its holder renews the new lease from
        the start."""
        claim = await self._claimed(turn, LeaseStep.TAKE_OVER)
        if claim is not None:
            _logger.warning(
                "Took over a built-in turn whose lease ran out",
                extra=log_fields(turn_id=str(turn.turn_id), fencing_token=claim.token.value),
            )
        return claim

    async def confirm(self, claim: BuiltinTurnClaim) -> TurnRecord | None:
        """Renew the lease for one more period and return the turn as it is now; `None` if
        another claim holds the turn or its result is kept."""
        now = self._now()
        renew = Lease(LeaseStep.RENEW, claim.token, now + self._lease)
        decision = await self._storage.turns.apply(claim.turn.turn_id, renew, now=now)
        return decision.record if decision.verdict is Verdict.APPLIED else None

    async def _claimed(self, turn: TurnRecord, step: LeaseStep) -> BuiltinTurnClaim | None:
        token = await self._storage.turns.next_fencing_token()
        now = self._now()
        lease = Lease(step, token, now + self._lease)
        decision = await self._storage.turns.apply(turn.turn_id, lease, now=now)
        if decision.verdict is not Verdict.APPLIED:
            return None
        return BuiltinTurnClaim(decision.record, token)

    @contextlib.asynccontextmanager
    async def held(self, claim: BuiltinTurnClaim) -> AsyncIterator[None]:
        """Keep the lease while the body runs. If the claim is lost meanwhile, the body is
        cancelled at its next await and `ClaimLost` raised; an outside cancellation wins. A
        renewal that fails for a database error is tried again at the next interval; the
        lease lasts until then."""
        body = asyncio.current_task()
        lost = asyncio.Event()

        async def renew() -> None:
            while True:
                await asyncio.sleep(self._lease.total_seconds() / _RENEWALS_PER_LEASE)
                try:
                    held = await self.confirm(claim)
                except Exception:
                    _logger.exception(
                        "Could not renew a built-in turn's lease",
                        extra=log_fields(turn_id=str(claim.turn.turn_id)),
                    )
                    continue
                if held is None:
                    lost.set()
                    if body is not None:
                        body.cancel()
                    return

        renewing = asyncio.create_task(renew())
        try:
            yield
        except asyncio.CancelledError:
            if not lost.is_set():
                raise
        finally:
            renewing.cancel()
        if lost.is_set():
            # Withdraw this cancellation only, even if the body ended before it arrived; one
            # requested from outside (a shutdown) still holds and is raised.
            if body is not None and body.cancelling() and body.uncancel() > 0:
                raise asyncio.CancelledError
            raise ClaimLost
