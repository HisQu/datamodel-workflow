"""Threads as their project's list shows them (Q-61): one line per Thread from the stored
projection and the open turns' records, plus one query for waiting approvals, never by
folding a log.

The projection's status fields are current after every entry that can change them
(`persistence/threads.py`), and its newest entry number after every append.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.ids import ThreadId, TurnId
from dmw.threads.domain.placements import can_settle_or_snooze
from dmw.threads.live.messages import ListedApproval, ListedOpenTurn, ThreadListing

if TYPE_CHECKING:
    import uuid
    from collections.abc import Mapping, Sequence

    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.persistence.threads import ThreadRecord
    from dmw.threads.persistence.turns import TurnRecord


async def listings_of(
    storage: ThreadsStorage, records: Sequence[ThreadRecord]
) -> list[ThreadListing]:
    """The list lines of `records`, in their order."""
    open_turns = [TurnId(record.open_turn_id) for record in records if record.open_turn_id]
    turns = {turn.turn_id.value: turn for turn in await storage.turns.find_many(open_turns)}
    waiting: dict[ThreadId, list[TurnRecord]] = {}
    for turn in await storage.turns.list_awaiting_approval(
        [record.thread_id for record in records]
    ):
        waiting.setdefault(turn.thread_id, []).append(turn)
    return [thread_listing(record, turns, waiting.get(record.thread_id, [])) for record in records]


def thread_listing(
    record: ThreadRecord, turns: Mapping[uuid.UUID, TurnRecord], waiting: Sequence[TurnRecord]
) -> ThreadListing:
    open_turn = record.open_turn_id
    turn = turns.get(open_turn) if open_turn is not None else None
    waits = any(candidate.turn_id.value == open_turn for candidate in waiting)
    return ThreadListing(
        thread_id=str(record.thread_id),
        project_id=str(record.project_id),
        title=record.title,
        subject=record.subject,
        parent=str(record.parent) if record.parent is not None else None,
        state=record.state,
        host=str(record.host),
        attached_connector=str(record.attached_connector) if record.attached_connector else None,
        awaiting_approvals=[
            ListedApproval(tool_name=pending.tool.tool_name, request_id=pending.request_id)
            for candidate in waiting
            if (pending := candidate.pending_approval) is not None
        ],
        created_at=record.created_at,
        last_entry_number=record.last_entry_number,
        last_entry_at=record.last_entry_at,
        latest_turn_requested_at=record.latest_turn_requested_at,
        latest_turn_finished_at=record.latest_turn_finished_at,
        latest_person_written_at=record.latest_person_written_at,
        open_turn=(
            ListedOpenTurn(
                turn_id=str(open_turn),
                state=turn.state if turn else None,
                awaiting_approval=waits,
                waiting_for_slot_since=turn.waiting_for_slot_since if turn else None,
            )
            if open_turn is not None
            else None
        ),
        open_human_step_entry=record.open_human_step_entry,
        last_turn_failed=record.last_turn_failed,
        workflow_step_failed=record.workflow_step_failed,
        can_settle_or_snooze=can_settle_or_snooze(record.activity(turn_awaits_approval=waits)),
        edited_item=record.edited_item,
    )
