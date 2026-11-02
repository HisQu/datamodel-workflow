"""A turn's record beside its request entry (threads.md T-11): the request entry is written
first, then the record; a record the server stopped before writing is made on the next
round, for the open turn and for each unfinished run an agent's `run_tool` call asked for
(W2-6)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from dmw.kernel.ids import AgentSessionKey, TurnId
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.tool_turn_entries import BuiltinToolRoute, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.persistence.turns import StoredTurn
from dmw.threads.protocol.turns import AgentSessionMode

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.services.turns.runner_parts import LoadedThread


async def create_turn_record(
    storage: ThreadsStorage,
    loaded: LoadedThread,
    number: int,
    payload: TurnRequestedPayload | ToolTurnRequestedPayload,
    *,
    now: datetime,
) -> TurnRecord:
    """A tool turn has no agent session; a built-in one is never sent to a connector."""
    session = payload.session if isinstance(payload, TurnRequestedPayload) else None
    return await storage.turns.insert(
        StoredTurn(
            turn_id=uuid.UUID(payload.turn_id),
            thread_id=loaded.thread.thread_id.value,
            project_id=loaded.thread.project_id.value,
            request_entry=number,
            host=uuid.UUID(loaded.view.host),
            state=TurnState.QUEUED,
            attempt=1,
            connector_id=None,
            session_key=AgentSessionKey.parse(session.key).value if session is not None else None,
            session_mode=AgentSessionMode(session.mode) if session is not None else None,
            runs_on_server=isinstance(payload, ToolTurnRequestedPayload)
            and isinstance(payload.route, BuiltinToolRoute),
            created_at=now,
            dispatched_at=None,
            accepted_at=None,
            finished_entry=None,
            cancel_reason=None,
            updated_at=now,
        )
    )


async def ensure_turn_records(
    storage: ThreadsStorage, loaded: LoadedThread, *, now: datetime
) -> None:
    """Every turn of the loaded path whose request entry exists has its record."""
    view = loaded.view
    requests = {turn_id: run.request_entry for turn_id, run in view.open_called_runs.items()}
    if view.open_turn is not None:
        requests[view.open_turn.turn_id] = view.open_turn.request_entry
    for turn_id, request_entry in requests.items():
        if await storage.turns.find(TurnId.parse(turn_id)) is not None:
            continue
        request = next((entry for entry in loaded.path if entry.number == request_entry), None)
        if request is not None and isinstance(
            request.payload, TurnRequestedPayload | ToolTurnRequestedPayload
        ):
            await create_turn_record(storage, loaded, request.number, request.payload, now=now)
