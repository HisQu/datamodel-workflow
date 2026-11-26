"""Hand-off, both ways (threads.md T-9, FR-THREAD-6).

- **Pass the host role:** the host offers it to a participant, who accepts with one of
  their online connectors. Acceptance is a conditional append on the log the recipient
  saw, needs the same host and no open turn, closes the old host's sessions and makes the
  Thread live on the new connector; its first turn is `fresh`. Offers can be declined,
  withdrawn or expire (observed, as in module A).
- **Ask for the host role (F55, "Take over"):** a participant asks while the Thread is
  open, naming the online connector it will run on and the settings to run with; the host
  approves with one click, the same hand-off runs, and the asker's settings follow as the
  new host's. The host may decline, the asker withdraw; unanswered, it expires soon, and
  the asker is offered a fork instead. One record and state machine for both
  ways: `from_user` gives the role, `to_user` takes it.
- **Offer a fork:** the host appends `fork_offered`; the recipient forks at that entry in
  one action, and their `fork_origin` names the offer.

Whoever would become host holds what the Run's Workflow needs (`RunAdmission`): asked when
they ask, and again at every hand-off, an offer's acceptance or a request's approval.
"""

from __future__ import annotations

import contextlib
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, HostOfferId, ThreadId, UserId
from dmw.threads.capabilities.reasoning_levels import require_offered_efforts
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
from dmw.threads.preparation.preamble import check_preamble_method
from dmw.threads.protocol.server_messages import AgentSessionCloseReason
from dmw.threads.services.thread_actions.run_admission import RunAdmission
from dmw.threads.services.thread_log.guards import (
    require_host,
    require_no_open_turn,
    require_open_for_hosting,
)
from dmw.threads.services.thread_log.log import EntryDraft
from dmw.threads.services.turns.sessions import connector_report

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.kernel.ids import ProjectId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from dmw.threads.services.thread_actions.thread_starts import ThreadStarts
    from dmw.threads.services.turns.runner_parts import LoadedThread


@dataclass(frozen=True, slots=True)
class OpenHostOffer:
    """A pending host offer and the Thread it is about."""

    offer: StoredHostOffer
    thread: ThreadRecord
    taker_refusal: Mapping[str, JsonValue] | None = None
    """For a request for the actor's role: module A's refusal of the person asking as the
    Run's host (`RunAdmission.host_refusal`); None when it admits them, and for an offer."""


@final
class Offers:
    __slots__ = ("_context", "_hosting", "_starts")

    def __init__(self, context: ServiceContext, starts: ThreadStarts, hosting: Hosting) -> None:
        self._context = context
        self._starts = starts
        self._hosting = hosting

    async def offer_host(
        self, thread_id: ThreadId, to_user: UserId, actor: UserId
    ) -> StoredHostOffer:
        loaded = await self._context.runner.load(thread_id)
        require_host(loaded.view, actor)
        require_open_for_hosting(loaded.view)
        if to_user == actor:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Offer the host role to another participant.",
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
        settings: ThreadSettings | None = None,
    ) -> LoadedThread:
        """The taker accepts on `connector_id`, with `settings` (`None`: as they are) set in
        the same step, so no turn starts on the previous host's route and profile."""
        offer = await self._own_offer(offer_id, actor)
        if settings is not None:
            thread = (await self._context.runner.load(self._thread_of(offer))).thread
            await self._check_settings(thread.project_id, settings)
        return await self._hand_off(
            offer,
            HostOfferEvent.ACCEPT,
            connector_id=connector_id,
            expected_last_entry=expected_last_entry,
            actor=actor,
            settings=settings,
        )

    async def request_host(
        self,
        thread_id: ThreadId,
        *,
        connector_id: ConnectorId,
        settings: ThreadSettings | None,
        actor: UserId,
    ) -> StoredHostOffer:
        """Ask the host for their role, to run the Thread on `connector_id` with `settings`
        (`None`: as they are). Any open Thread: a saved one's host may still be around to
        approve; the web app also offers a fork there. Asking again while a request is open
        returns that request."""
        context = self._context
        loaded = await context.runner.load(thread_id)
        host = loaded.view.host
        if host == str(actor):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "You host this Thread already.",
                details={"field": "thread_id"},
            )
        require_open_for_hosting(loaded.view)
        await RunAdmission(context.run_permissions).require_taking_part(loaded, actor)
        if settings is not None:
            await self._check_settings(loaded.thread.project_id, settings)
        self._require_online(
            connector_id, actor, "Ask with one of your connectors while it is online."
        )
        now = context.now()
        for open_offer in await context.storage.offers.open_of_thread(thread_id, now):
            if (
                open_offer.stored_state is HostOfferState.REQUESTED
                and open_offer.to_user == actor.value
            ):
                return open_offer
        request = StoredHostOffer(
            offer_id=HostOfferId.generate().value,
            thread_id=thread_id.value,
            from_user=uuid.UUID(host),
            to_user=actor.value,
            stored_state=HostOfferState.REQUESTED,
            created_at=now,
            expires_at=now + context.policy.host_request_lifetime,
            decided_at=None,
            connector_id=connector_id.value,
            settings=settings,
        )
        await context.storage.offers.insert(request)
        return request

    async def approve(
        self, offer_id: HostOfferId, *, expected_last_entry: int, actor: UserId
    ) -> LoadedThread:
        """The host approves a request for their role: the asker takes it, on the connector
        named in the request, which must still be online."""
        offer = await self._offer(offer_id)
        if offer.from_user != actor.value or offer.connector_id is None:
            raise _offer_not_found(offer_id)
        return await self._hand_off(
            offer,
            HostOfferEvent.APPROVE,
            connector_id=ConnectorId(offer.connector_id),
            expected_last_entry=expected_last_entry,
            actor=actor,
            settings=offer.settings,
        )

    async def _hand_off(  # noqa: PLR0913 - keyword-only facts of one hand-off
        self,
        offer: StoredHostOffer,
        event: HostOfferEvent,
        *,
        connector_id: ConnectorId,
        expected_last_entry: int,
        actor: UserId,
        settings: ThreadSettings | None,
    ) -> LoadedThread:
        """T-9's hand-off: the same host and no open turn, the taker's connector online;
        `host_changed` is appended on the log `actor` saw, the old host's sessions close, the
        taker's `settings` (a request's) follow as the new host's change before anything runs,
        and the Thread is live on the taker's connector. If the log moved on, nothing was
        written: the decision is undone and the old host's sessions stay, so it can be decided
        again."""
        context = self._context
        loaded = await context.runner.load(self._thread_of(offer))
        if loaded.view.host != str(offer.from_user):
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The Thread has another host than when this was offered.",
                details={"offer_id": str(offer.offer_id)},
            )
        require_no_open_turn(loaded.view)
        THREAD_STATE_MACHINE.apply(loaded.view.state, ThreadEvent.HAND_OFF_ACCEPTED)
        taker = UserId(offer.to_user)
        await RunAdmission(context.run_permissions).require_host(loaded, taker)
        self._require_online(connector_id, taker, "The connector that would run it is not online.")
        if settings is not None:  # refused before the hand-off writes anything
            stored = await connector_report(context.storage, str(connector_id))
            require_offered_efforts(
                loaded.view.settings, settings, None if stored is None else stored.report
            )
        source = offer.observed_state(context.now())
        decided = await self._decide(offer, event, connector_id)
        previous_thread = loaded.thread.thread_id
        changes = settings is not None and settings != loaded.view.settings
        # With the taker's settings, held, so no woken advance decides between the host change
        # and them: no turn runs on the old host's route and profile (Sol r2 R2-1, F162).
        locks = context.runner.locks
        async with locks.held(previous_thread) if changes else contextlib.nullcontext():
            try:
                appended = await context.log.append(
                    loaded.thread,
                    EntryDraft(
                        author=user_author(actor),
                        payload=HostChangedPayload(
                            kind="host_changed",
                            from_user=str(offer.from_user),
                            to_user=str(taker),
                            connector_id=str(connector_id),
                            offer_id=str(offer.offer_id),
                        ),
                    ),
                    expected_last=expected_last_entry,
                )
            except DmwError as error:
                # Only a conflict is sure to have written nothing; anything else leaves it
                # decided.
                if error.code is ErrorCode.THREAD_LOG_CONFLICT:
                    await context.storage.offers.reopen(
                        HostOfferId(offer.offer_id), decided=decided.stored_state, source=source
                    )
                raise
            await context.require_hub().close_thread_sessions(
                previous_thread, AgentSessionCloseReason.HOST_CHANGED
            )
            if changes and settings is not None:
                await self._set_takers_settings(
                    previous_thread, settings, after=appended.entry.number, taker=taker
                )
        await context.runner.advance(previous_thread)
        return await context.runner.load(previous_thread)

    async def _set_takers_settings(
        self, thread_id: ThreadId, settings: ThreadSettings, *, after: int, taker: UserId
    ) -> None:
        """The taker's settings as their change after the hand-off. An entry appended
        meanwhile (a message) moves the log on: set them once more on the log as it is, as
        the web app's settings change does, so they are never lost. Written while the
        hand-off holds the Thread, so they advance nothing: it advances once it lets go."""
        bindings = (await self._context.runner.load(thread_id)).view.bindings
        try:
            await self._hosting.change_settings(
                thread_id,
                expected_last_entry=after,
                settings=settings,
                bindings=bindings,
                actor=taker,
                advance=False,
                efforts_checked=True,  # before the hand-off wrote anything
            )
        except DmwError as error:
            if error.code is not ErrorCode.THREAD_LOG_CONFLICT:
                raise
            now = (await self._context.runner.load(thread_id)).view
            await self._hosting.change_settings(
                thread_id,
                expected_last_entry=now.last_number,
                settings=settings,
                bindings=now.bindings,
                actor=taker,
                advance=False,
                efforts_checked=True,  # before the hand-off wrote anything
            )

    async def _check_settings(self, project_id: ProjectId, settings: ThreadSettings) -> None:
        """What a taker's settings must pass before they are kept or applied."""
        check_preamble_method(settings.history_preamble)
        await self._starts.check_references(project_id, settings=settings)

    def _require_online(self, connector_id: ConnectorId, owner: UserId, message: str) -> None:
        online = self._context.presence.online(connector_id)
        if online is None or online.user_id != owner:
            raise DmwError(
                ErrorCode.CONNECTOR_OFFLINE, message, details={"connector_id": str(connector_id)}
            )

    async def open_offers_to(self, actor: UserId) -> list[OpenHostOffer]:
        """What waits for `actor` to decide, with its Thread: offers made to them, and
        requests for their role (F55), oldest first; none on a closed Run, which takes no
        hand-off (the orchestrator's walk 4 on 07cdaf562); the API drops those in
        projects the actor can no longer read (Q-60). A request carries module A's decision on
        the person asking as the Run's host, which the hand-over would refuse (Sol on 09cfe156d,
        P2 3)."""
        context = self._context
        now = context.now()
        offers = sorted(
            [
                *await context.storage.offers.pending_to(actor, now),
                *await context.storage.offers.requested_from(actor, now),
            ],
            key=lambda offer: offer.created_at,
        )
        threads = {
            record.thread_id: record
            for record in await context.storage.threads.find_many(
                list({self._thread_of(offer) for offer in offers})
            )
        }
        admission = RunAdmission(context.run_permissions)
        opened: list[OpenHostOffer] = []
        for offer in offers:
            record = threads.get(self._thread_of(offer))
            if record is None or record.state is ThreadState.CLOSED:
                continue
            refusal = None
            if offer.stored_state is HostOfferState.REQUESTED:
                loaded = await context.runner.load(record.thread_id)
                refusal = await admission.host_refusal(loaded, UserId(offer.to_user))
            opened.append(OpenHostOffer(offer=offer, thread=record, taker_refusal=refusal))
        return opened

    async def open_offers_of_thread(
        self, thread_id: ThreadId, actor: UserId
    ) -> list[StoredHostOffer]:
        """The open offers and requests `actor` made in this Thread, so they can withdraw
        one after a reload; none for anyone else."""
        offers = await self._context.storage.offers.open_of_thread(thread_id, self._context.now())
        return [offer for offer in offers if _opener(offer) == actor.value]

    async def offer_for(self, offer_id: HostOfferId, actor: UserId) -> StoredHostOffer:
        """An offer or request `actor` decides: one made to them, or one for their role; not
        found for anyone else."""
        offer = await self._offer(offer_id)
        if _decider(offer) != actor.value:
            raise _offer_not_found(offer_id)
        return offer

    async def decline(self, offer_id: HostOfferId, actor: UserId) -> StoredHostOffer:
        """The taker declines an offer; the host declines a request."""
        offer = await self._offer(offer_id)
        if _decider(offer) != actor.value:
            raise _offer_not_found(offer_id)
        return await self._decide(offer, HostOfferEvent.DECLINE, None)

    async def withdraw(self, offer_id: HostOfferId, actor: UserId) -> StoredHostOffer:
        """The host withdraws an offer; the asker withdraws a request."""
        offer = await self._offer(offer_id)
        if _opener(offer) != actor.value:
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
        source = offer.observed_state(now)
        target = HOST_OFFER_STATE_MACHINE.apply(source, event)
        offer_id = HostOfferId(offer.offer_id)
        storage = self._context.storage
        if not await storage.offers.decide(
            offer_id, source=source, target=target, now=now, connector_id=connector_id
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


def _opener(offer: StoredHostOffer) -> uuid.UUID:
    """Who opened it, and may withdraw it: the host for an offer, the asker for a request."""
    return offer.to_user if offer.stored_state is HostOfferState.REQUESTED else offer.from_user


def _decider(offer: StoredHostOffer) -> uuid.UUID:
    """Who decides it: the taker for an offer, the host for a request."""
    return offer.from_user if offer.stored_state is HostOfferState.REQUESTED else offer.to_user


def _offer_not_found(offer_id: HostOfferId) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No offer of yours has this ID.",
        details={"resource_kind": "host_offer", "offer_id": str(offer_id)},
    )
