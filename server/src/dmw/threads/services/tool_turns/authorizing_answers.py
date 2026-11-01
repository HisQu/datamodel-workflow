"""The person's answer a built-in effect acts on (ADR-0026-D2): "Its frozen input names the
authorizing answer". A tool turn records which entry each input was read from, so the effect
reads that entry, the person who wrote it and the step request it answers, and runs as that
person, never as the Thread's host or the server."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload, UserAuthor

if TYPE_CHECKING:
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.services.thread_log.log import ThreadLog


@dataclass(frozen=True, slots=True)
class AuthorizingAnswer:
    answer: HumanInputPayload
    author: UserAuthor
    request: HumanStepRequestedPayload
    """The step request the answer answers, with its step key and response definition."""


async def authorizing_answer(
    storage: ThreadsStorage,
    log: ThreadLog,
    turn: TurnRecord,
    request: ToolTurnRequestedPayload,
    input_name: str,
) -> AuthorizingAnswer | None:
    """The person's answer the turn's input `input_name` was read from, on the Thread's
    path; `None` if that input came from anything else."""
    use = next((use for use in request.versions_used.inputs if use.input == input_name), None)
    thread = await storage.threads.find(turn.thread_id)
    if thread is None or use is None or use.input_entry is None:
        return None
    entry: ThreadEntry | None = await log.entry_on_path(thread, use.input_entry)
    payload = entry.payload if entry is not None else None
    if entry is None or not isinstance(payload, HumanInputPayload):
        return None
    request_entry = await log.entry_on_path(thread, payload.answers_entry)
    if (
        not isinstance(entry.author, UserAuthor)
        or request_entry is None
        or not isinstance(request_entry.payload, HumanStepRequestedPayload)
    ):
        return None
    return AuthorizingAnswer(answer=payload, author=entry.author, request=request_entry.payload)
