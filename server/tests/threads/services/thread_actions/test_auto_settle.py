"""F69: a person's inactive Threads settle themselves in their own list after the time they
chose, as T3 Code's "Auto-settle inactive threads" does; pinned, snoozed, woken and working
Threads keep their place. The rule is pure; the sweep runs over fakes of its storage, and
the page it reads once on the disposable test MongoDB."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import timedelta
from itertools import chain, repeat
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId, TurnId, UserId
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.placements import (
    PlacementEvent,
    PlacementState,
    ThreadActivity,
    active_placement,
    placed,
    settles_by_inactivity,
)
from dmw.threads.persistence.storage import ThreadsStorage
from dmw.threads.persistence.thread_records import QuietPosition, StoredThread
from dmw.threads.ports import AutoSettlePolicy
from dmw.threads.services.run_visibility import RunVisibility
from dmw.threads.services.thread_actions import placement_scopes
from dmw.threads.services.thread_actions.auto_settle import AUTO_SETTLE_PAGE, AutoSettle
from dmw.threads.services.thread_log.log import ThreadLog
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.threads.fictional_threads import NO_SCREENING
from tests.threads.services.thread_actions.placement_support import IDLE, NOW, placement_runner

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Sequence
    from datetime import datetime
    from pathlib import Path

    from dmw.kernel.events import EventBus
    from dmw.threads.domain.placements import ThreadPlacement
    from dmw.threads.ports import AutoSettlePolicies, PeoplePermissions
    from dmw.threads.services.dependencies import ServiceContext

CUTOFF: Final = NOW - timedelta(days=3)
OLD: Final = CUTOFF - timedelta(hours=1)
PROJECT: Final = ProjectId.generate()


def test_only_an_idle_unpinned_thread_in_the_active_list_settles_once_quiet_long_enough() -> None:
    thread = ThreadId.generate()
    active = active_placement(thread)

    def settles(placement: ThreadPlacement | None, activity: ThreadActivity = IDLE) -> bool:
        return settles_by_inactivity(placement, activity, last_entry_at=OLD, cutoff=CUTOFF)

    assert settles(None)
    assert settles(active)
    assert not settles_by_inactivity(None, IDLE, last_entry_at=NOW, cutoff=CUTOFF)
    assert not settles(None, ThreadActivity(working=True, asks_for_input=False))
    assert not settles(None, ThreadActivity(working=False, asks_for_input=True))
    assert not settles(placed(active, PlacementEvent.PIN, now=OLD, snoozed_until=None))
    snoozed = placed(active, PlacementEvent.SNOOZE, now=OLD, snoozed_until=NOW)
    assert not settles(snoozed)
    assert not settles(placed(snoozed, PlacementEvent.THREAD_WOKE, now=OLD, snoozed_until=None))
    # Brought back to the list by the person after the cutoff: it counts as fresh.
    settled = placed(active, PlacementEvent.SETTLE, now=OLD, snoozed_until=None)
    assert not settles(placed(settled, PlacementEvent.UNSETTLE, now=NOW, snoozed_until=None))


def test_auto_settle_takes_only_an_active_unpinned_placement_while_a_persons_settle_unpins() -> (
    None
):
    """BA12-01: the state machine itself refuses auto-settle on a pin, a snooze or a woken
    Thread; the person's own Settle still takes a pinned Thread and unpins it."""
    active = active_placement(ThreadId.generate())
    pinned = placed(active, PlacementEvent.PIN, now=OLD, snoozed_until=None)
    snoozed = placed(active, PlacementEvent.SNOOZE, now=OLD, snoozed_until=NOW)
    woken = placed(snoozed, PlacementEvent.THREAD_WOKE, now=OLD, snoozed_until=None)
    for kept in (pinned, snoozed, woken):
        with pytest.raises(DmwError) as refused:
            placed(kept, PlacementEvent.AUTO_SETTLE, now=NOW, snoozed_until=None)
        assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    auto = placed(active, PlacementEvent.AUTO_SETTLE, now=NOW, snoozed_until=None)
    assert (auto.state, auto.settled_at) == (PlacementState.SETTLED, NOW)
    by_hand = placed(pinned, PlacementEvent.SETTLE, now=NOW, snoozed_until=None)
    assert (by_hand.state, by_hand.pinned_at) == (PlacementState.SETTLED, None)


def _record(thread_id: ThreadId, last_entry_at: datetime = OLD) -> SimpleNamespace:
    return SimpleNamespace(
        thread_id=thread_id,
        project_id=PROJECT,
        last_entry_at=last_entry_at,
        open_turn_id=None,
        activity=lambda **_: IDLE,
        quiet_position=QuietPosition(last_entry_at=last_entry_at, thread_id=thread_id),
    )


@dataclass
class _SweepStorage:
    """The sweep's storage: a project's quiet Threads as the page read shows them, and each
    person's placements, as the scan reads them and, separately, as they are when written."""

    quiet: list[SimpleNamespace]
    scanned: dict[ThreadId, ThreadPlacement] = field(default_factory=dict)
    current: dict[ThreadId, ThreadPlacement] = field(default_factory=dict)
    pages: list[tuple[ProjectId, datetime, QuietPosition | None, int]] = field(default_factory=list)
    saved: list[tuple[UserId, ThreadId, PlacementState]] = field(default_factory=list)
    announced: list[object] = field(default_factory=list)
    own_runs: frozenset[ThreadId] | None = None
    """The Runs each person takes part in, for people who see no others'; `None`, they do."""
    asked: list[str] = field(default_factory=list)
    """What was asked about whose Runs a person reads."""

    async def quiet_page(
        self,
        project_id: ProjectId,
        *,
        before: datetime,
        after: QuietPosition | None,
        limit: int,
    ) -> list[SimpleNamespace]:
        self.pages.append((project_id, before, after, limit))
        return self.quiet

    async def of_threads(
        self, user_id: UserId, thread_ids: Sequence[ThreadId]
    ) -> list[ThreadPlacement]:
        del user_id
        return [self.scanned[thread] for thread in thread_ids if thread in self.scanned]

    async def find(self, user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        del user_id
        return self.current.get(thread_id, active_placement(thread_id))

    async def save(
        self,
        user_id: UserId,
        project_id: ProjectId,
        placement: ThreadPlacement,
        *,
        replacing: ThreadPlacement,
    ) -> bool:
        del project_id, replacing
        self.saved.append((user_id, placement.thread_id, placement.state))
        return True


def _view(
    *, open_turn: object = None, open_human_step: object = None, last_number: int = 1
) -> SimpleNamespace:
    """The folded log as auto-settle reads it."""
    return SimpleNamespace(
        state=ThreadState.SAVED,
        open_turn=open_turn,
        open_human_step=open_human_step,
        last_number=last_number,
    )


def _sweep(
    memory: _SweepStorage,
    people: Sequence[UserId],
    *,
    view: object = None,
    last_entry_at: datetime = OLD,
    own_last: int | None = 1,
    first_own_number: int = 1,
    turn_awaits_approval: bool = False,
) -> AutoSettle:
    """The sweep over fakes; the log's own last entry number is `own_last` (none in a fork
    with no entries of its own), read through the real `ThreadLog`."""

    async def publish(event: object) -> None:
        memory.announced.append(event)

    async def auto_settling() -> list[AutoSettlePolicy]:
        return [
            AutoSettlePolicy(user_id=person, inactive_for=timedelta(days=3), project_ids=(PROJECT,))
            for person in people
        ]

    async def find_turn(turn_id: object) -> SimpleNamespace:
        del turn_id
        return SimpleNamespace(awaiting_approval=turn_awaits_approval)

    def asked(
        question: str, answer: Callable[[], Collection[object]]
    ) -> Callable[[object, object], object]:
        async def answered(*_: object) -> frozenset[object]:
            memory.asked.append(question)
            return frozenset(answer())

        return answered

    storage = SimpleNamespace(
        threads=SimpleNamespace(
            quiet_page=memory.quiet_page,
            taken_part_in=asked("taken_part_in", lambda: memory.own_runs or ()),
        ),
        entries=SimpleNamespace(written_in=asked("written_in", tuple)),
        turns=SimpleNamespace(find=find_turn),
        placements=SimpleNamespace(
            of_threads=memory.of_threads, find=memory.find, save=memory.save
        ),
    )
    sees = asked("see_others_runs", lambda: people if memory.own_runs is None else ())
    folded = view if view is not None else _view()
    runner = placement_runner(
        folded, last_entry_at=last_entry_at, first_own_number=first_own_number
    )

    async def last_number(thread_id: ThreadId) -> int | None:
        del thread_id
        return own_last

    entries = SimpleNamespace(entries=SimpleNamespace(last_number=last_number))
    log = ThreadLog(
        cast("ThreadsStorage", entries),
        events=cast("EventBus", SimpleNamespace(publish=publish)),
        now=lambda: NOW,
        retry_limit=1,
    )
    context = cast(
        "ServiceContext",
        SimpleNamespace(storage=storage, now=lambda: NOW, runner=runner, log=log),
    )
    people_permissions = cast("PeoplePermissions", SimpleNamespace(see_others_runs=sees))
    return AutoSettle(
        context,
        RunVisibility(context.storage, people_permissions),
        cast("EventBus", SimpleNamespace(publish=publish)),
        cast("AutoSettlePolicies", SimpleNamespace(auto_settling=auto_settling)),
    )


@pytest.mark.asyncio
async def test_the_sweep_settles_each_persons_quiet_threads_in_their_own_list() -> None:
    person = UserId.generate()
    quiet, pinned = ThreadId.generate(), ThreadId.generate()
    pin = placed(active_placement(pinned), PlacementEvent.PIN, now=OLD, snoozed_until=None)
    memory = _SweepStorage(
        quiet=[_record(quiet), _record(pinned)],
        scanned={pinned: pin},
        current={pinned: pin},
    )

    await _sweep(memory, [person]).settle_inactive()

    assert memory.saved == [(person, quiet, PlacementState.SETTLED)]


@pytest.mark.asyncio
async def test_a_change_made_after_the_page_was_read_keeps_the_thread_where_it_is() -> None:
    """BA12-01 (Sol S4): the page shows an active, unpinned, quiet Thread; by the time the
    settle is written the person pinned, snoozed or brought it back, or the Thread worked or
    asked for input again. Each keeps the Thread, and a pin is never removed."""
    person = UserId.generate()
    thread = ThreadId.generate()
    active = active_placement(thread)
    changed_by_the_person = {
        "pinned": placed(active, PlacementEvent.PIN, now=NOW, snoozed_until=None),
        "snoozed": placed(
            active, PlacementEvent.SNOOZE, now=NOW, snoozed_until=NOW + timedelta(days=1)
        ),
        "returned": placed(
            placed(active, PlacementEvent.SETTLE, now=OLD, snoozed_until=None),
            PlacementEvent.UNSETTLE,
            now=NOW,
            snoozed_until=None,
        ),
    }
    for name, current in changed_by_the_person.items():
        memory = _SweepStorage(quiet=[_record(thread)], current={thread: current})
        await _sweep(memory, [person]).settle_inactive()
        assert memory.saved == [], name

    turn = _view(open_turn=SimpleNamespace(turn_id=str(TurnId.generate())))
    asked = _view(open_human_step=object())
    for name, view in (("working", turn), ("asks for input", asked)):
        memory = _SweepStorage(quiet=[_record(thread)])
        await _sweep(memory, [person], view=view).settle_inactive()
        assert memory.saved == [], name

    # A turn that only waits for its tool's approval on the host's PC is not work (TR-B1-01).
    memory = _SweepStorage(quiet=[_record(thread)])
    await _sweep(memory, [person], view=turn, turn_awaits_approval=True).settle_inactive()
    assert memory.saved == [(person, thread, PlacementState.SETTLED)]

    memory = _SweepStorage(quiet=[_record(thread)])
    await _sweep(memory, [person], last_entry_at=NOW).settle_inactive()
    assert memory.saved == [], "a new entry since the page was read"


@pytest.mark.asyncio
async def test_a_message_appended_while_it_settles_puts_the_thread_back() -> None:
    """Sol round 1, S1, and BA14-03: a person's message is appended without the Thread's lock,
    between the settle's read of the log and its write. The log's own last number, read after
    the write, shows it, so the person's placement is put back as it was and announced."""
    person, thread = UserId.generate(), ThreadId.generate()
    memory = _SweepStorage(quiet=[_record(thread)])
    await _sweep(memory, [person], view=_view(last_number=1), own_last=2).settle_inactive()

    assert memory.saved == [
        (person, thread, PlacementState.SETTLED),
        (person, thread, PlacementState.ACTIVE),
    ]
    assert len(memory.announced) == 1, "a list that read the settle meanwhile reads it again"


@pytest.mark.asyncio
async def test_a_fork_with_no_entries_of_its_own_stays_settled_when_nothing_was_appended() -> None:
    """BA14-03: a fork's log has no own entries until it moves on; its last number is the fork
    point's, as the folded view has it, so nothing is put back."""
    person, thread = UserId.generate(), ThreadId.generate()
    memory = _SweepStorage(quiet=[_record(thread)])
    sweep = _sweep(memory, [person], view=_view(last_number=4), own_last=None, first_own_number=5)
    await sweep.settle_inactive()

    assert memory.saved == [(person, thread, PlacementState.SETTLED)]


@pytest.mark.asyncio
async def test_a_round_reads_one_bounded_page_per_project_and_the_next_round_goes_on() -> None:
    """BA12-05: one page of at most `AUTO_SETTLE_PAGE` Threads per project and round, shared
    by everyone listing it; a full page makes the next round start after its last Thread,
    and a short one makes it start over from the oldest."""
    ada, bea = UserId.generate(), UserId.generate()
    full = [_record(ThreadId.generate()) for _ in range(AUTO_SETTLE_PAGE)]
    memory = _SweepStorage(quiet=full)
    sweep = _sweep(memory, [ada, bea])

    await sweep.settle_inactive()
    memory.quiet = full[:1]
    await sweep.settle_inactive()
    await sweep.settle_inactive()

    assert [(after, limit) for _, _, after, limit in memory.pages] == [
        (None, AUTO_SETTLE_PAGE),
        (full[-1].quiet_position, AUTO_SETTLE_PAGE),
        (None, AUTO_SETTLE_PAGE),
    ]
    assert {before for _, before, _, _ in memory.pages} == {CUTOFF}
    assert len(memory.saved) == 2 * AUTO_SETTLE_PAGE + 2 * 2


@pytest.mark.asyncio
async def test_auto_settle_asks_whose_runs_a_person_reads_once_a_minute_and_only_to_settle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The round runs every two seconds for everyone with the setting on. Others' quiet Threads
    stay on the page of someone who doesn't read them, so whose Runs they read is asked once a
    minute for each person, not once a round or a Thread; with nothing to settle, never."""
    ada, bea = UserId.generate(), UserId.generate()
    own, *others = [_record(ThreadId.generate()) for _ in range(AUTO_SETTLE_PAGE)]
    memory = _SweepStorage(quiet=[own, *others], own_runs=frozenset({own.thread_id}))
    sweep = _sweep(memory, [ada, bea])
    questions = ["see_others_runs", "taken_part_in", "written_in"]

    async def round_at(start: float, then: float | None = None) -> None:
        clock = chain([start], repeat(start if then is None else then))
        monkeypatch.setattr(placement_scopes, "monotonic", lambda: next(clock))
        await sweep.settle_inactive()

    for second in range(0, 60, 2):
        await round_at(second)
    assert set(memory.saved) == {
        (person, own.thread_id, PlacementState.SETTLED) for person in (ada, bea)
    }
    assert memory.asked == questions * 2, "once for each of the two, in thirty rounds"
    await round_at(59, then=60)
    assert memory.asked == questions * 4, "after the minute, in a round begun within it too"

    memory.asked.clear()
    pin = placed(active_placement(own.thread_id), PlacementEvent.PIN, now=NOW, snoozed_until=None)
    memory.quiet, memory.scanned = [own], {own.thread_id: pin}
    await round_at(300)
    assert memory.asked == [], "nothing to settle"


@pytest.mark.asyncio
async def test_auto_settle_places_no_others_run_once_its_person_stops_seeing_them() -> None:
    """Whoever sees others' Runs is asked in each round that settles some: when that is switched
    off, the next round, seconds later, places none, a Run imported meanwhile included."""
    ada = UserId.generate()
    memory = _SweepStorage(quiet=[_record(ThreadId.generate()) for _ in range(AUTO_SETTLE_PAGE)])
    sweep = _sweep(memory, [ada])
    await sweep.settle_inactive()
    assert (len(memory.saved), memory.asked) == (AUTO_SETTLE_PAGE, ["see_others_runs"])

    memory.own_runs = frozenset()
    memory.quiet = [_record(ThreadId.generate())]
    await sweep.settle_inactive()
    assert len(memory.saved) == AUTO_SETTLE_PAGE
    assert len(memory.announced) == AUTO_SETTLE_PAGE, "nor is anything announced to them"


def _stored_thread(
    last_entry_at: datetime,
    *,
    open_turn: bool = False,
    asks: bool = False,
    state: ThreadState = ThreadState.SAVED,
    last_entry_number: int = 1,
) -> StoredThread:
    return StoredThread(
        thread_id=ThreadId.generate().value,
        project_id=PROJECT.value,
        title="Fictional quiet Thread",
        parent=None,
        parent_thread_id=None,
        first_own_number=1,
        created_at=last_entry_at,
        created_by=UserId.generate().value,
        creation_key=None,
        projected_through=1,
        state=state,
        host=UserId.generate().value,
        attached_connector=None,
        workflow=None,
        open_turn_id=uuid.uuid4() if open_turn else None,
        open_human_step_entry=1 if asks else None,
        last_turn_failed=False,
        workflow_step_failed=False,
        last_entry_number=last_entry_number,
        last_entry_at=last_entry_at,
    )


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_quiet_page_holds_only_idle_threads_quiet_long_enough_in_a_stable_order(
    tmp_path: Path,
) -> None:
    """BA12-05 on MongoDB: the page reads Threads older than the cutoff that ask no one for
    input, oldest first, Threads with the same time by ID, and goes on after a position
    without repeating one. One with an open turn is read too: only its turn's record says
    whether it works or waits for a tool's approval (TR-B1-01), and the settle decides. A Run
    closed while its person step waited asks no one (`activity_of`), so it is read; an open
    one waiting for input is not, nor an import cut off before its first entry, which has no log
    to settle by and would otherwise end every round before the Threads after it."""
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        storage = ThreadsStorage(connection, NO_SCREENING)
        await storage.ensure_ready()
        same_time = [
            *(_stored_thread(OLD) for _ in range(2)),
            _stored_thread(OLD, open_turn=True),
            _stored_thread(OLD, asks=True, state=ThreadState.CLOSED),
        ]
        oldest = _stored_thread(OLD - timedelta(days=1))
        for stored in (
            *same_time,
            oldest,
            _stored_thread(NOW),
            _stored_thread(OLD, asks=True),
            _stored_thread(OLD - timedelta(days=2), last_entry_number=0),
        ):
            await storage.threads.insert(stored)
        expected = [oldest.thread_id, *sorted(stored.thread_id for stored in same_time)]

        first = await storage.threads.quiet_page(PROJECT, before=CUTOFF, after=None, limit=2)
        rest = await storage.threads.quiet_page(
            PROJECT, before=CUTOFF, after=first[-1].quiet_position, limit=len(expected)
        )
        other = await storage.threads.quiet_page(
            ProjectId.generate(), before=CUTOFF, after=None, limit=2
        )

        assert [record.thread_id.value for record in (*first, *rest)] == expected
        assert other == []
