"""The person's answer a built-in effect acts on (ADR-0026-D2): "Its frozen input names the
authorizing answer". A tool turn records which entry each input was read from, so the effect
reads that entry, the person who wrote it and the step request it answers, and runs as that
person, never as the Thread's host or the server."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload, UserAuthor
from dmw.threads.preparation.step_catalogue.answered_inputs import ANSWERED_INPUTS
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOL_PERMISSIONS

if TYPE_CHECKING:
    from dmw.content.public.process import BuiltinToolRef
    from dmw.kernel.ids import UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.ports import RunPermissions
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
) -> AuthorizingAnswer | None:
    """The person's answer the input its tool acts by (`ANSWERED_INPUTS`) was read from, on the
    Thread's path; `None` if that input came from anything else."""
    answered = ANSWERED_INPUTS.get(request.run.tool)
    use = next((use for use in request.versions_used.inputs if use.input == answered), None)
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


async def require_tool_permission(
    permissions: RunPermissions | None,
    turn: TurnRecord,
    tool: BuiltinToolRef,
    actor: UserId | None,
) -> None:
    """The run-time check of a built-in step that runs under a permission: what its tool declares
    (`BUILTIN_TOOL_PERMISSIONS`), asked afresh of the person whose answer it acts on, so a right
    withdrawn since the Run started is still refused."""
    need = BUILTIN_TOOL_PERMISSIONS.get(tool)
    if need is None:
        return
    refusal = (
        {"action": need.value}
        if actor is None or permissions is None
        else await permissions.refusal(turn.project_id, actor, (need,))
    )
    if refusal is not None:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "The person who confirmed this step may not do what it does in the project.",
            details=dict(refusal),
        )
