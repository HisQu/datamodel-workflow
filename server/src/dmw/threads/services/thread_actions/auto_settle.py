"""Auto-settle (F69): the Threads quiet for longer than a person chose settle themselves in that
person's own list. Module A answers whose and which projects (`AutoSettlePolicies`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import TurnId
from dmw.threads.domain.placements import (
    PlacementEvent,
    activity_of,
    placed,
    settles_by_inactivity,
)
from dmw.threads.events import ThreadPlacementChanged
from dmw.threads.services.thread_actions.placement_scopes import PlacementScopes
from dmw.threads.services.thread_actions.placement_writes import (
    PlacementChangedError,
    turn_awaits_approval,
    write_placement,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.persistence.thread_records import QuietPosition, ThreadRecord
    from dmw.threads.ports import AutoSettlePolicies
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility

AUTO_SETTLE_PAGE: Final = 100
"""How many quiet Threads of a project one auto-settle round reads (BA12-05)."""


@final
class AutoSettle:
    __slots__ = ("_context", "_events", "_policies", "_quiet_positions", "_scopes")

    def __init__(
        self,
        context: ServiceContext,
        visibility: RunVisibility,
        events: EventBus,
        policies: AutoSettlePolicies | None,
    ) -> None:
        self._context = context
        self._events = events
        self._scopes = PlacementScopes(visibility)
        self._policies = policies
        self._quiet_positions: dict[ProjectId, QuietPosition] = {}
        """Where each project's next auto-settle page starts; none, from its oldest."""

    async def settle_inactive(self) -> None:
        """Settle, in each person's own list, the Threads their auto-settle time has passed
        for (F69). Each round reads one page of each project's quiet, idle Threads, oldest
        first, from where the last round's page ended, and shares it among everyone listing
        the project; after the last page it starts over. What the page shows only proposes a
        settle, of the Runs the person reads: `_settle_if_inactive` decides it when it writes."""
        if self._policies is None:
            return
        self._scopes.forget_old()
        storage = self._context.storage
        now = self._context.now()
        cutoffs: dict[ProjectId, dict[UserId, datetime]] = {}
        for policy in await self._policies.auto_settling():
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
                turn_awaits_approval=await turn_awaits_approval(self._context.storage, loaded.view),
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
                written = await write_placement(self._context.storage, user_id, thread, settled)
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
