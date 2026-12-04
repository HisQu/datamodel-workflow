"""History preambles, the pending-messages block and the Thread's reference: pure renderings
of the path (threads.md T-5, T-6).

A fresh agent session starts with the Thread so far, rendered from the log by the
Thread's preamble method. This is how forks, hand-offs and connector restarts continue
with any provider; there is no provider-native fork (Q-6).

- `full_history@1`: every conversation entry on the path.
- `recent_entries@1`: the last `RECENT_ENTRY_COUNT` of them.

Conversation entries are messages, agent answers, human steps and answers, structured
outputs and Workflow events. Tool calls, settings and hosting are left out.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepRequestedPayload,
    UserAuthor,
)
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.turn_entries import StepOutputPayload, TurnFinishedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventPayload
from dmw.threads.preparation.rendering import structured_output_text
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.answering import UncoveredMessage
    from dmw.threads.domain.entries import ThreadEntry

FULL_HISTORY: Final = "full_history@1"
RECENT_ENTRIES: Final = "recent_entries@1"
PREAMBLE_METHODS: Final = frozenset({FULL_HISTORY, RECENT_ENTRIES})
RECENT_ENTRY_COUNT: Final = 30
UNKNOWN_PARTICIPANT: Final = "a participant"


def check_preamble_method(method: str) -> str:
    if method not in PREAMBLE_METHODS:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The history preamble method '{method}' is unknown.",
            details={"field": "history_preamble", "allowed": ", ".join(sorted(PREAMBLE_METHODS))},
        )
    return method


def history_preamble(
    method: str,
    entries: Sequence[ThreadEntry],
    *,
    excluded: frozenset[int],
    names: Mapping[str, str],
) -> str:
    """The path before this turn, without the messages it hands over (`excluded`)."""
    lines = [
        line
        for entry in entries
        if entry.number not in excluded
        for line in [_conversation_line(entry, names)]
        if line is not None
    ]
    if check_preamble_method(method) == RECENT_ENTRIES:
        lines = lines[-RECENT_ENTRY_COUNT:]
    if not lines:
        return "This Thread has no earlier conversation."
    return "The Thread so far, one entry per paragraph:\n\n" + "\n\n".join(lines)


def thread_reference_line(thread_id: str, path: Sequence[ThreadEntry]) -> str:
    """Which Thread `#N` counts in, and on a fork which Threads its first entries come from,
    so an agent reads any entry it sees by number (`read_thread_entries`, SA-07)."""
    line = (
        f"This is DMW Thread {thread_id}; #N is entry N on its path. read_thread_entries reads "
        "it as `#N`, or as `<thread id>#N` for another Thread."
    )
    earlier = [
        f"#{first} to #{last} are Thread {owner}'s"
        for owner, first, last in _segments(path)
        if owner != thread_id
    ]
    if earlier:
        line += f" It continues another Thread: entries {'; '.join(earlier)}."
    return line


def subject_reference_line(subject: str) -> str:
    """The bound subject in the exact form `read_source_text` accepts."""
    return f"This Thread's subject is `{subject}`. Pass it as `reference` to read_source_text."


def _segments(path: Sequence[ThreadEntry]) -> list[tuple[str, int, int]]:
    """The path's runs of entries by the Thread that owns them: (Thread, first, last)."""
    segments: list[tuple[str, int, int]] = []
    for entry in path:
        if segments and segments[-1][0] == entry.thread_id:
            owner, first, _ = segments[-1]
            segments[-1] = (owner, first, entry.number)
        else:
            segments.append((entry.thread_id, entry.number, entry.number))
    return segments


def pending_messages_block(messages: Sequence[UncoveredMessage], names: Mapping[str, str]) -> str:
    """The messages a turn hands over, each with its entry number and author."""
    return "Messages for you:\n\n" + "\n\n".join(
        f"#{message.number} {names.get(message.author_user_id, UNKNOWN_PARTICIPANT)}: "
        f"{message.text}"
        for message in messages
    )


def _conversation_line(  # noqa: PLR0911 - one case per entry kind
    entry: ThreadEntry, names: Mapping[str, str]
) -> str | None:
    payload = entry.payload
    match payload:
        case MessagePayload() if isinstance(entry.author, UserAuthor):
            name = names.get(entry.author.user_id, UNKNOWN_PARTICIPANT)
            return f"#{entry.number} {name}: {payload.text}"
        case TurnFinishedPayload() if payload.outcome is TurnOutcome.COMPLETED:
            answer = payload.agent_messages[-1] if payload.agent_messages else ""
            return f"#{entry.number} Agent: {answer}" if answer else None
        case TurnFinishedPayload():
            return f"#{entry.number} The agent's turn ended {payload.outcome.value}."
        case StepOutputPayload():
            return f"#{entry.number} Agent submitted: {structured_output_text(payload.output)}"
        case HumanStepRequestedPayload():
            return f"#{entry.number} Step '{payload.step_key}' asks: {payload.instructions}"
        case HumanInputPayload():
            parts = [part for part in (payload.chosen, payload.comment) if part]
            if payload.result is not None:
                parts.append(structured_output_text(payload.result))
            name = (
                names.get(entry.author.user_id, UNKNOWN_PARTICIPANT)
                if isinstance(entry.author, UserAuthor)
                else UNKNOWN_PARTICIPANT
            )
            return f"#{entry.number} {name} answered: {' '.join(parts)}"
        case WorkflowEventPayload():
            step = f" step '{payload.step_key}'" if payload.step_key else ""
            return f"#{entry.number} Workflow{step}: {payload.event.value}."
        case _:
            return None
