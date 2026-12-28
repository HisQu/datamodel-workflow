"""Settling, snoozing and pinning Threads in one person's list (F44), as T3 Code does.

A placement is the person's own: the routes check that they may read the Thread's project,
and nothing here touches the Thread or its log. Only its host settles a Run by hand; the others
hide it (`require_fitting_host`). A working Thread can't be settled or snoozed,
nor one waiting for a person's input snoozed (settling it decides nothing); that is decided
under the Thread's lock, the one work is requested under, from the folded log. The log wakes
a snooze early (Johannes, 27 Oct): work that starts after the snooze began wakes everyone's
snooze of the Thread; a person step asked for wakes only the snoozes of the people who may
answer it. A settled Thread stays settled, through work and answers, until its person brings
it back or it asks them for a new person step after they settled it. Each write is announced
afterwards (`ThreadPlacementChanged`), so the people's open lists read it again
over the live socket, whatever else arrived meanwhile.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final, overload

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.domain.answering import REVIEW_CHANGE_SET_RESPONSE, REVIEW_MEMORY_RESPONSE
from dmw.threads.domain.entries import EntryKind, HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.placements import (
    ASKS_ABOUT_ACTIVITY,
    ASKS_WHOSE_RUN,
    PlacementEvent,
    PlacementState,
    activity_of,
    listed_placements,
    pin_order_entries,
    placed,
    require_fitting_host,
    require_placeable,
    settles_by_inactivity,
)
from dmw.threads.events import ThreadPlacementChanged
from dmw.threads.services.thread_actions.placement_scopes import PlacementScopes
from dmw.threads.services.thread_log.guards import may_write
from dmw.threads.services.turns.review_subjects import reviewed_change_set

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from datetime import datetime

    from dmw.content.public.project import ItemLocation
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.placements import ListedPlacement, ThreadPlacement
    from dmw.threads.events import ApprovedTurnStarted, ThreadEntryAppended
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import QuietPosition, ThreadRecord
    from dmw.threads.ports import AutoSettlePolicies, PeoplePermissions
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.thread_actions.memory_answers import MemoryAnswering

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class WrittenPlacement:
    read: ThreadPlacement
    """The placement as read before the write."""
    placement: ThreadPlacement
    """As written."""


class PlacementChangedError(DmwError):
    """Another write changed the placement twice while it was decided: the person tries again."""

    def __init__(self) -> None:
        super().__init__(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The Thread's place in your list changed meanwhile. Try again.",
            details={"state_machine": "placement"},
        )


class SnoozeWake(StrEnum):
    """Whose snoozes an entry wakes."""

    EVERYONE = "everyone"
    """Work started: a turn was requested, by a message, an automatic step or the host's
    connector coming back to a due step."""
    ASKED = "asked"
    """A person step was asked for: the people who may answer it, whose settles it also ends
    (`thread_asked`)."""


def snooze_wake_of(entry: ThreadEntry) -> SnoozeWake | None:
    """Which snoozes `entry` wakes, if any. A turn's end wakes none: its start already did."""
    match entry.kind:
        case EntryKind.TURN_REQUESTED | EntryKind.TOOL_TURN_REQUESTED:
            return SnoozeWake.EVERYONE
        case EntryKind.HUMAN_STEP_REQUESTED:
            return SnoozeWake.ASKED
        case _:
            return None


AUTO_SETTLE_PAGE: Final = 100
"""How many quiet Threads of a project one auto-settle round reads (BA12-05)."""


@final
class ThreadPlacements:
    __slots__ = (
        "_auto_settle",
        "_context",
        "_events",
        "_memory_answers",
        "_permissions",
        "_quiet_positions",
        "_scopes",
    )

    def __init__(
        self,
        context: ServiceContext,
        events: EventBus,
        *,
        permissions: PeoplePermissions | None = None,
        memory_answers: MemoryAnswering | None = None,
        auto_settle: AutoSettlePolicies | None = None,
    ) -> None:
        self._context = context
        self._events = events
        self._permissions = permissions
        self._scopes = PlacementScopes(context, permissions)
        self._memory_answers = memory_answers
        self._auto_settle = auto_settle
        self._quiet_positions: dict[ProjectId, QuietPosition] = {}
        """Where each project's next auto-settle page starts; none, from its oldest."""

    async def of_project(self, user_id: UserId, project_id: ProjectId) -> list[ListedPlacement]:
        """The person's placed Threads in the project that they read now, their pins with their
        places; the others are active and unpinned. A place in a Run they stopped reading stays
        stored, and is listed again once they read it."""
        storage = self._context.storage
        runs = await self._scopes.read_now(user_id, project_id)
        placements = await storage.placements.of_project(user_id, project_id)
        return listed_placements(
            [place for place in placements if runs.covers(project_id, place.thread_id)],
            await storage.pin_orders.find(user_id, project_id),
        )

    async def settled_runs(self, user_id: UserId, project_id: ProjectId) -> frozenset[ThreadId]:
        """The Runs the person settled, read now or not: what waits in one stays set aside until
        it asks them again. To decide by, never to name to them."""
        placements = await self._context.storage.placements.of_project(user_id, project_id)
        return frozenset(
            place.thread_id for place in placements if place.state is PlacementState.SETTLED
        )

    async def place(
        self,
        user_id: UserId,
        thread: ThreadRecord,
        event: PlacementEvent,
        *,
        snoozed_until: datetime | None,
    ) -> ThreadPlacement:
        runner = self._context.runner
        # Under the lock turns are requested under, from the folded log (Sol S4): no turn can
        # start between the check and the write, and a turn requested after it wakes the snooze.
        async with runner.locks.held(thread.thread_id):
            # Read again under the lock: the Thread may have gone meanwhile (an imported Run's
            # retirement removes it under this lock), and `load` then refuses.
            loaded = await runner.load(thread.thread_id)
            if event in ASKS_ABOUT_ACTIVITY:
                waits = await _turn_awaits_approval(self._context.storage, loaded.view)
                require_placeable(event, activity_of(loaded.view, turn_awaits_approval=waits))
            if event in ASKS_WHOSE_RUN:
                require_fitting_host(event, host=loaded.view.host, person=str(user_id))

            def moved(current: ThreadPlacement) -> ThreadPlacement:
                return placed(current, event, now=self._context.now(), snoozed_until=snoozed_until)

            written = await self._write(user_id, thread, moved)
        await self._events.publish(
            ThreadPlacementChanged(project_id=thread.project_id, user_ids=(user_id,))
        )
        return written.placement

    async def of_thread(self, user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        return await self._context.storage.placements.find(user_id, thread_id)

    async def undo_settle(
        self, user_id: UserId, thread: ThreadRecord, settled: ThreadPlacement
    ) -> None:
        """Take the Thread out of the person's Settled while it is there by the settle `settled`
        was read with: whatever they or the Thread did since, a newer settle too, stands."""

        def back(current: ThreadPlacement) -> ThreadPlacement | None:
            if current.state is not PlacementState.SETTLED or current != settled:
                return None
            return placed(
                current, PlacementEvent.UNSETTLE, now=self._context.now(), snoozed_until=None
            )

        try:
            written = await self._write(user_id, thread, back)
        except PlacementChangedError:
            return  # changed twice meanwhile: the person's or the Thread's writes stand
        if written is not None:
            await self._events.publish(
                ThreadPlacementChanged(project_id=thread.project_id, user_ids=(user_id,))
            )

    async def settle_inactive(self) -> None:
        """Settle, in each person's own list, the Threads their auto-settle time has passed
        for (F69). Each round reads one page of each project's quiet, idle Threads, oldest
        first, from where the last round's page ended, and shares it among everyone listing
        the project; after the last page it starts over. What the page shows only proposes a
        settle, of the Runs the person reads: `_settle_if_inactive` decides it when it writes."""
        if self._auto_settle is None:
            return
        self._scopes.forget_old()
        storage = self._context.storage
        now = self._context.now()
        cutoffs: dict[ProjectId, dict[UserId, datetime]] = {}
        for policy in await self._auto_settle.auto_settling():
            for project_id in policy.project_ids:
                cutoffs.setdefault(project_id, {})[policy.user_id] = now - policy.inactive_for
        positions: dict[ProjectId, QuietPosition] = {}
        for project_id, people in cutoffs.items():
            page = await storage.threads.quiet_page(
                project_id,
                before=max(people.values()),
                after=self._quiet_positions.get(project_id),
                limit=AUTO_SETTLE_PAGE,
            )
            if len(page) == AUTO_SETTLE_PAGE:
                positions[project_id] = page[-1].quiet_position
            for user_id, cutoff in people.items():
                await self._settle_page(user_id, project_id, page, cutoff)
        self._quiet_positions = positions

    async def _settle_page(
        self,
        user_id: UserId,
        project_id: ProjectId,
        page: Sequence[ThreadRecord],
        cutoff: datetime,
    ) -> None:
        quiet = [record for record in page if record.last_entry_at < cutoff]
        if not quiet:
            return
        storage = self._context.storage
        placements = {
            placement.thread_id: placement
            for placement in await storage.placements.of_threads(
                user_id, [record.thread_id for record in quiet]
            )
        }
        open_turns = [TurnId(record.open_turn_id) for record in quiet if record.open_turn_id]
        waiting = (
            {
                turn.turn_id.value
                for turn in await storage.turns.find_many(open_turns)
                if turn.awaiting_approval
            }
            if open_turns
            else set()
        )
        proposed = [
            record
            for record in quiet
            if settles_by_inactivity(
                placements.get(record.thread_id),
                record.activity(turn_awaits_approval=record.open_turn_id in waiting),
                last_entry_at=record.last_entry_at,
                cutoff=cutoff,
            )
        ]
        if not proposed:
            return  # most rounds: whose Runs the person reads is asked only to settle some
        runs = await self._scopes.read_lately(user_id, project_id)
        for record in proposed:
            if runs.covers(project_id, record.thread_id):
                await self._settle_if_inactive(user_id, record, cutoff)

    async def _settle_if_inactive(
        self, user_id: UserId, thread: ThreadRecord, cutoff: datetime
    ) -> None:
        """Auto-settle, decided when it writes (BA12-01): under the Thread's lock, the one the
        person's own placements are written under, from the folded log and the placement as
        they are now. A pin, snooze or return made since the page was read, or new work,
        keeps the Thread where it is. Most entries are appended outside the lock (a turn's;
        a person's message takes it), so the log is read again after the write: one appended
        meanwhile puts the placement back (Sol round 1, S1); one appended later is activity
        after the settle."""
        runner = self._context.runner
        async with runner.locks.held(thread.thread_id):
            loaded = await runner.load(thread.thread_id)
            activity = activity_of(
                loaded.view,
                turn_awaits_approval=await _turn_awaits_approval(
                    self._context.storage, loaded.view
                ),
            )

            def settled(current: ThreadPlacement) -> ThreadPlacement | None:
                if not settles_by_inactivity(
                    current, activity, last_entry_at=loaded.path[-1].at, cutoff=cutoff
                ):
                    return None
                return placed(
                    current, PlacementEvent.AUTO_SETTLE, now=self._context.now(), snoozed_until=None
                )

            try:
                written = await self._write(user_id, thread, settled)
            except PlacementChangedError:
                return  # changed twice meanwhile: the person's or the Thread's writes stand
            if written is None:
                return
            if await self._context.log.last_number(loaded.thread) != loaded.view.last_number:
                # Announced too, so a list that read the settle meanwhile reads it again; a
                # write since the settle stands.
                await self._context.storage.placements.save(
                    user_id, thread.project_id, written.read, replacing=written.placement
                )
        await self._events.publish(
            ThreadPlacementChanged(project_id=thread.project_id, user_ids=(user_id,))
        )

    @overload
    async def _write(
        self,
        user_id: UserId,
        thread: ThreadRecord,
        decide: Callable[[ThreadPlacement], ThreadPlacement],
    ) -> WrittenPlacement: ...

    @overload
    async def _write(
        self,
        user_id: UserId,
        thread: ThreadRecord,
        decide: Callable[[ThreadPlacement], ThreadPlacement | None],
    ) -> WrittenPlacement | None: ...

    async def _write(
        self,
        user_id: UserId,
        thread: ThreadRecord,
        decide: Callable[[ThreadPlacement], ThreadPlacement | None],
    ) -> WrittenPlacement | None:
        """Read the person's placement of the Thread, `decide` what it becomes, and write that
        in its place unless another write (a wake) changed it meanwhile; then read again and
        decide anew, once (a lost update otherwise, Sol r5). `None` when `decide` leaves it."""
        repository = self._context.storage.placements
        for _attempt in range(2):
            current = await repository.find(user_id, thread.thread_id)
            placement = decide(current)
            if placement is None:
                return None
            if await repository.save(user_id, thread.project_id, placement, replacing=current):
                return WrittenPlacement(read=current, placement=placement)
        raise PlacementChangedError

    async def order_pins(
        self, user_id: UserId, project_id: ProjectId, order: Sequence[ThreadId]
    ) -> None:
        """The person's new pin order, as one write of its own (Sol, 27 Oct): it writes no
        placement, and of two orders sent at once one wins entirely. Each entry names the pin
        it orders, as read now; a pin removed or replaced meanwhile doesn't take the place."""
        storage = self._context.storage
        entries = pin_order_entries(order, await storage.placements.of_project(user_id, project_id))
        await storage.pin_orders.save(user_id, project_id, entries)
        await self._events.publish(
            ThreadPlacementChanged(project_id=project_id, user_ids=(user_id,))
        )

    async def on_entry_appended(self, event: ThreadEntryAppended) -> None:
        """Work starting, or a person step asked for, wakes snoozes begun before the entry; a
        person step also brings the Thread back to the asked people who settled it before."""
        if event.imported_example:
            return
        stored = await self._context.storage.entries.find(event.thread_id, event.number)
        if stored is None:
            return
        entry = stored.entry()
        repository = self._context.storage.placements
        only: frozenset[UserId] | None = None
        match snooze_wake_of(entry):
            case None:
                return
            case SnoozeWake.EVERYONE:
                only = None
            case SnoozeWake.ASKED:
                set_aside = await repository.set_aside(event.thread_id, stored.at)
                if not set_aside:
                    return
                loaded = await self._context.runner.load(event.thread_id)
                only = await self._asked(event.project_id, loaded.view, entry, set_aside)
                if not only:
                    return
        woken = await repository.wake_snoozed(event.thread_id, stored.at, only=only)
        if only is not None:
            woken += await repository.return_settled(event.thread_id, stored.at, only=only)
        if woken:
            await self._events.publish(
                ThreadPlacementChanged(project_id=event.project_id, user_ids=tuple(woken))
            )

    async def on_approved_turn_started(self, event: ApprovedTurnStarted) -> None:
        """A turn that waited for its tool's approval started (TR-B1-01): work starting wakes
        everyone's snoozes begun before it, as a requested turn's entry does. Its start time
        was taken under the lock placements are written under, so a snooze written while it
        waited began before it and one written later, however late this runs, after it. A
        placement write read before the wake (an unpin) can't put the snooze back: it writes
        only over the row as it read it (`PlacementRepository.save`)."""
        storage = self._context.storage
        thread = await storage.threads.find(event.thread_id)
        if thread is None:
            return
        # MongoDB keeps milliseconds: a snooze written in the start's one still began before.
        began_before = event.at + timedelta(milliseconds=1)
        woken = await storage.placements.wake_snoozed(event.thread_id, began_before)
        if woken:
            await self._events.publish(
                ThreadPlacementChanged(project_id=thread.project_id, user_ids=tuple(woken))
            )

    async def _asked(
        self, project_id: ProjectId, view: PathView, entry: ThreadEntry, snoozing: Sequence[UserId]
    ) -> frozenset[UserId]:
        """Who among `snoozing` may answer the person step `entry` asks for, by the rules its
        answer is checked by (Sol S1): nobody in a closed Thread; for a change set review, its
        curators; for a memory review, whoever may confirm or discard it, also while saved;
        otherwise the Thread's writers (only its host while saved) who may comment. Without
        module A's answers connected (some tests build module C alone), the Thread's rule
        alone decides."""
        request = entry.payload
        if view.state is ThreadState.CLOSED or not isinstance(request, HumanStepRequestedPayload):
            return frozenset()
        kind = request.response.get("kind")
        if kind == REVIEW_CHANGE_SET_RESPONSE:
            return await self._curators(project_id, request, snoozing)
        if kind == REVIEW_MEMORY_RESPONSE:
            return await self._memory_reviewers(project_id, request, snoozing)
        return await self._writers_who_comment(project_id, view, snoozing)

    async def _curators(
        self, project_id: ProjectId, request: HumanStepRequestedPayload, people: Sequence[UserId]
    ) -> frozenset[UserId]:
        items = await self._reviewed_items(project_id, request)
        if self._permissions is None:
            return frozenset(people)
        return await self._permissions.curating(project_id, people, items)

    async def _memory_reviewers(
        self, project_id: ProjectId, request: HumanStepRequestedPayload, people: Sequence[UserId]
    ) -> frozenset[UserId]:
        if self._memory_answers is None:
            return frozenset(people)
        return await self._memory_answers.reviewers_among(project_id, request, people)

    async def _writers_who_comment(
        self, project_id: ProjectId, view: PathView, people: Sequence[UserId]
    ) -> frozenset[UserId]:
        writers = [person for person in people if may_write(view, person)]
        if not writers or self._permissions is None:
            return frozenset(writers)
        return await self._permissions.may_comment(project_id, writers)

    async def _reviewed_items(
        self, project_id: ProjectId, request: HumanStepRequestedPayload
    ) -> Sequence[ItemLocation]:
        """The items the change set under review touches; none if it names no project one."""
        reviewed = request.reviewed_input()
        content = self._context.content
        try:
            change_set_id = await reviewed_change_set(
                content, project_id, reviewed.value if reviewed is not None else None
            )
        except DmwError:
            # The review shows no project change set (its own step reports that); nobody
            # curates anything in it, so nobody is asked.
            _logger.info("A review step names no project change set; no snooze wakes for it")
            return ()
        return await content.project_change_sets.touched_items(change_set_id)


async def _turn_awaits_approval(storage: ThreadsStorage, view: PathView) -> bool:
    """Whether the Thread's open turn waits for its tool's approval on the host's PC."""
    if view.open_turn is None:
        return False
    turn = await storage.turns.find(TurnId.parse(view.open_turn.turn_id))
    return turn is not None and turn.awaiting_approval
