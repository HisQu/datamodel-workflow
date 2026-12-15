"""Threads as their project's list shows them (Q-61): one line per Thread from the stored
projection and the open turns' records, plus one query for the waiting turns, never by
folding a log.

The projection's status fields are current after every entry that can change them
(`persistence/threads.py`), and its newest entry number after every append. The status
itself is the same projection the overview and the live state carry (W-22).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.ids import ThreadId, TurnId
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.placements import can_settle, is_idle
from dmw.threads.domain.status_projection import thread_projection
from dmw.threads.domain.thread_status import WaitKind
from dmw.threads.live.messages import ThreadListing

if TYPE_CHECKING:
    import uuid
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.thread_records import ThreadRecord


def closed_of(records: Sequence[ThreadRecord]) -> frozenset[ThreadId]:
    """The closed ones among `records`: a closed Run asks no one for anything until it is
    reopened (the orchestrator, 15 Dec, on Johannes's 1 Dec 13:07 and 15 Dec words)."""
    return frozenset(record.thread_id for record in records if record.state is ThreadState.CLOSED)


async def listings_of(
    storage: ThreadsStorage, records: Sequence[ThreadRecord]
) -> list[ThreadListing]:
    """The list lines of `records`, in their order."""
    open_turns = [TurnId(record.open_turn_id) for record in records if record.open_turn_id]
    turns = {turn.turn_id.value: turn for turn in await storage.turns.find_many(open_turns)}
    waiting: dict[ThreadId, list[TurnRecord]] = {}
    for turn in await storage.turns.list_waiting([record.thread_id for record in records]):
        waiting.setdefault(turn.thread_id, []).append(turn)
    return [thread_listing(record, turns, waiting.get(record.thread_id, [])) for record in records]


def thread_listing(
    record: ThreadRecord, turns: Mapping[uuid.UUID, TurnRecord], waiting: Sequence[TurnRecord]
) -> ThreadListing:
    open_turn = record.open_turn_id
    turn = turns.get(open_turn) if open_turn is not None else None
    awaits_approval = any(
        candidate.turn_id.value == open_turn
        and (wait := candidate.wait) is not None
        and wait.kind is WaitKind.APPROVAL
        for candidate in waiting
    )
    activity = record.activity(turn_awaits_approval=awaits_approval)
    return ThreadListing(
        thread_id=str(record.thread_id),
        project_id=str(record.project_id),
        title=record.title,
        subject=record.subject,
        parent=str(record.parent) if record.parent is not None else None,
        state=record.state,
        host=str(record.host),
        attached_connector=str(record.attached_connector) if record.attached_connector else None,
        created_at=record.created_at,
        last_entry_number=record.last_entry_number,
        last_entry_at=record.last_entry_at,
        latest_turn_requested_at=record.latest_turn_requested_at,
        latest_turn_finished_at=record.latest_turn_finished_at,
        latest_person_written_at=record.latest_person_written_at,
        projection=thread_projection(
            record.folded,
            revision=record.revision,
            open_turn_state=turn.state if turn is not None else None,
            open_turn_on_server=turn is not None and turn.runs_on_server,
            waits=[wait for candidate in waiting if (wait := candidate.wait) is not None],
        ),
        can_settle=can_settle(activity),
        can_snooze=is_idle(activity),
        edited_item=record.edited_item,
    )
