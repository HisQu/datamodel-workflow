"""Hand-off, both ways (threads.md T-9, FR-THREAD-6).

- **Pass the host role:** the host offers it to a participant, who accepts with one of
  their online connectors. Acceptance is a conditional append on the log the recipient
  saw, needs the same host and no open turn, closes the old host's sessions and makes the
  Thread live on the new connector; its first turn is `fresh`. Offers can be declined,
  withdrawn or expire (observed, as in module A).
- **Offer a fork:** the host appends `fork_offered`; the recipient forks at that entry in
  one action, and their `fork_origin` names the offer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import HostOfferId, ThreadId
from dmw.threads.domain.entries import (
    ForkOfferedPayload,
    HostChangedPayload,
    user_author,
)
from dmw.threads.domain.lifecycles import (
    HOST_OFFER_STATE_MACHINE,
    THREAD_STATE_MACHINE,
    HostOfferEvent,
    HostOfferState,
    ThreadEvent,
    ThreadState,
)
from dmw.threads.persistence.sessions_offers import StoredHostOffer
from dmw.threads.protocol.server_messages import AgentSessionCloseReason
from dmw.threads.services.thread_log.guards import require_host, require_no_open_turn
from dmw.threads.services.thread_log.log import EntryDraft

if TYPE_CHECKING:
    from dmw.kernel.ids import ConnectorId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.runner_parts import LoadedThread


@dataclass(frozen=True, slots=True)
class OpenHostOffer:
    """A pending host offer and the Thread it is about."""

    offer: StoredHostOffer
    thread: ThreadRecord


@final
class Offers:
    __slots__ = ("_context", "_starts")

    def __init__(self, context: ServiceContext, starts: ThreadStarts) -> None:
        self._context = context
        self._starts = starts

    async def offer_host(
        self, thread_id: ThreadId, to_user: UserId, actor: UserId
    ) -> StoredHostOffer:
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        if loaded.view.state is ThreadState.CLOSED or to_user == actor:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Offer the host role of an open Thread to another participant.",
                details={"field": "to_user"},
            )
        now = self._context.now()
        offer = StoredHostOffer(
            offer_id=HostOfferId.generate().value,
            thread_id=thread_id.value,
            from_user=actor.value,
            to_user=to_user.value,
            stored_state=HostOfferState.PENDING,
            created_at=now,
            expires_at=now + self._context.policy.host_offer_lifetime,
            decided_at=None,
            connector_id=None,
        )
        await self._context.storage.offers.insert(offer)
        return offer

    async def accept(
        self,
        offer_id: HostOfferId,
        *,
        connector_id: ConnectorId,
        expected_last_entry: int,
        actor: UserId,
    ) -> LoadedThread:
        context = self._context
        offer = await self._own_offer(offer_id, actor)
        loaded = await context.runner.load(self._thread_of(offer))
        if loaded.view.host != str(offer.from_user):
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The Thread has another host than when this was offered.",
                details={"offer_id": str(offer_id)},
            )
        require_no_open_turn(loaded.view)
        THREAD_STATE_MACHINE.apply(loaded.view.state, ThreadEvent.HAND_OFF_ACCEPTED)
        online = context.presence.online(connector_id)
        if online is None or online.user_id != actor:
            raise DmwError(
                ErrorCode.CONNECTOR_OFFLINE,
                "Accept with one of your connectors while it is online.",
                details={"connector_id": str(connector_id)},
            )
        await self._decide(offer, HostOfferEvent.ACCEPT, connector_id)
        previous_thread = loaded.thread.thread_id
        await context.require_hub().close_thread_sessions(
            previous_thread, AgentSessionCloseReason.HOST_CHANGED
        )
        await context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=HostChangedPayload(
                    kind="host_changed",
                    from_user=str(offer.from_user),
                    to_user=str(actor),
                    connector_id=str(connector_id),
                    offer_id=str(offer_id),
                ),
            ),
            expected_last=expected_last_entry,
        )
        await context.runner.advance(previous_thread)
        return await context.runner.load(previous_thread)

    async def open_offers_to(self, actor: UserId) -> list[OpenHostOffer]:
        """Offers made to `actor` that can still be accepted, with their Threads; the
        API drops those in projects the actor can no longer read (Q-60)."""
        context = self._context
        offers = await context.storage.offers.pending_to(actor, context.now())
        threads = {
            record.thread_id: record
            for record in await context.storage.threads.find_many(
                list({self._thread_of(offer) for offer in offers})
            )
        }
        return [
            OpenHostOffer(offer=offer, thread=threads[self._thread_of(offer)])
            for offer in offers
            if self._thread_of(offer) in threads
        ]

    async def open_offers_of_thread(
        self, thread_id: ThreadId, actor: UserId
    ) -> list[StoredHostOffer]:
        """The pending offers `actor` made in this Thread, so the host can withdraw one
        after a reload; none for anyone else."""
        offers = await self._context.storage.offers.pending_of_thread(
            thread_id, self._context.now()
        )
        return [offer for offer in offers if offer.from_user == actor.value]

    async def offer_for(self, offer_id: HostOfferId, actor: UserId) -> StoredHostOffer:
        """An offer made to `actor`; not found for anyone else."""
        return await self._own_offer(offer_id, actor)

    async def decline(self, offer_id: HostOfferId, actor: UserId) -> StoredHostOffer:
        offer = await self._own_offer(offer_id, actor)
        return await self._decide(offer, HostOfferEvent.DECLINE, None)

    async def withdraw(self, offer_id: HostOfferId, actor: UserId) -> StoredHostOffer:
        offer = await self._offer(offer_id)
        if offer.from_user != actor.value:
            raise _offer_not_found(offer_id)
        return await self._decide(offer, HostOfferEvent.WITHDRAW, None)

    async def offer_fork(
        self, thread_id: ThreadId, *, to_user: UserId, at_entry: int, actor: UserId
    ) -> ThreadEntry:
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        if not 1 <= at_entry <= loaded.view.last_number:
            raise DmwError(
                ErrorCode.INVALID_FORK_POINT,
                "The offered fork point is not an entry of this Thread.",
                details={"entry_number": at_entry},
            )
        appended = await self._context.log.append(
            loaded.thread,
            EntryDraft(
                author=user_author(actor),
                payload=ForkOfferedPayload(
                    kind="fork_offered", to_user=str(to_user), at_entry=at_entry
                ),
            ),
            expected_last=None,
        )
        return appended.entry

    async def accept_fork_offer(
        self, thread_id: ThreadId, *, offer_entry: int, title: str, actor: UserId, client_key: str
    ) -> LoadedThread:
        """Fork at the offered entry in one action; the fork names the offer."""
        loaded = await self._context.runner.load(thread_id)
        entry = next((item for item in loaded.path if item.number == offer_entry), None)
        if (
            entry is None
            or not isinstance(entry.payload, ForkOfferedPayload)
            or entry.payload.to_user != str(actor)
        ):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This Thread has no fork offer for you at this entry.",
                details={"resource_kind": "entry", "entry_number": offer_entry},
            )
        return await self._starts.fork(
            thread_id,
            at_entry=entry.payload.at_entry,
            title=title,
            bindings=None,
            workflow=None,
            continue_with_step=None,
            actor=actor,
            client_key=client_key,
            offer_entry=offer_entry,
        )

    async def _decide(
        self, offer: StoredHostOffer, event: HostOfferEvent, connector_id: ConnectorId | None
    ) -> StoredHostOffer:
        now = self._context.now()
        target = HOST_OFFER_STATE_MACHINE.apply(offer.observed_state(now), event)
        offer_id = HostOfferId(offer.offer_id)
        storage = self._context.storage
        if not await storage.offers.decide(
            offer_id, target=target, now=now, connector_id=connector_id
        ):
            current = await self._offer(offer_id)
            HOST_OFFER_STATE_MACHINE.apply(current.observed_state(now), event)
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The offer was decided meanwhile; read it again.",
                details={"offer_id": str(offer_id)},
            )
        return await self._offer(offer_id)

    async def _offer(self, offer_id: HostOfferId) -> StoredHostOffer:
        offer = await self._context.storage.offers.find(offer_id)
        if offer is None:
            raise _offer_not_found(offer_id)
        return offer

    async def _own_offer(self, offer_id: HostOfferId, actor: UserId) -> StoredHostOffer:
        offer = await self._offer(offer_id)
        if offer.to_user != actor.value:
            raise _offer_not_found(offer_id)
        return offer

    @staticmethod
    def _thread_of(offer: StoredHostOffer) -> ThreadId:
        return ThreadId(offer.thread_id)


def _offer_not_found(offer_id: HostOfferId) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No offer of yours has this ID.",
        details={"resource_kind": "host_offer", "offer_id": str(offer_id)},
    )
