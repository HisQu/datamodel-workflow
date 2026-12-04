"""Mapping a recorded Thread onto this server: pure functions (Thread import).

- **IDs.** Every UUID or 40-digit hexadecimal ID in the recording that is local to the
  recording server (project, users, Thread, turns, collections and their versions,
  documents, change sets and their heads) is replaced by this server's, in every text of
  every entry. Item versions are blob-level and stay: they must resolve here as they are.
- **Digests.** A turn's `input_digest`, a tool value's `digest` and a tool run's
  `run_digest` are checked against the recorded values first, so a recording that was
  edited by hand is refused, then computed again over the mapped values.
- **Sequence.** Entries are numbered 1 … n without a gap; entry 1 starts the Thread.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import ThreadEntry, ThreadStartedPayload
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    StepOutputPayload,
    ToolValueOutput,
    TurnRequestedPayload,
)
from dmw.threads.protocol.codec import turn_input_digest
from dmw.threads.protocol.tool_turns import (
    ToolRuntimeRoute,
    tool_run_digest,
    tool_value_digest,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.threads.domain.recordings import RecordedThread

_UUID: Final = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_HEX_ID: Final = r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])"
LOCAL_ID: Final = re.compile(rf"{_UUID}|{_HEX_ID}")
VERSION_REFERENCE: Final = re.compile(rf"(?P<id>{_UUID})@(?P<version>[0-9a-f]{{40}})(?![0-9a-f])")
"""An item, document or collection version: `<id>@<blob or commit>`."""
TURN_ID_FIELD: Final = "turn_id"


class RecordingRefusal(StrEnum):
    """Why a recording is not imported; `details.rule` of the `INVALID_VALUE` problem."""

    ENTRIES_NOT_GAP_FREE = "entries_not_gap_free"
    NOT_FROM_THE_START = "not_from_the_start"
    ENTRY_NOT_AN_OBJECT = "entry_not_an_object"
    CONTENT_VERSION_OF_ANOTHER_PROJECT = "content_version_of_another_project"
    CORPUS_VERSION_MISSING = "corpus_version_missing"
    CORPUS_OF_ANOTHER_PROJECT = "corpus_of_another_project"
    DOCUMENT_NOT_MAPPED = "document_not_mapped"
    DOCUMENT_DIFFERS = "document_differs"
    CHANGE_SET_NOT_MAPPED = "change_set_not_mapped"
    CHANGE_SET_OF_ANOTHER_PROJECT = "change_set_of_another_project"
    STARTED_IN_ANOTHER_PROJECT = "started_in_another_project"
    NOT_SAVED = "not_saved"


REFUSAL_MESSAGES: Final = {
    RecordingRefusal.ENTRIES_NOT_GAP_FREE: "The recorded entries are not numbered 1 to n.",
    RecordingRefusal.NOT_FROM_THE_START: (
        "A recording starts with the Thread's start; forks are not imported."
    ),
    RecordingRefusal.ENTRY_NOT_AN_OBJECT: "A recorded author or payload is not an object.",
    RecordingRefusal.CONTENT_VERSION_OF_ANOTHER_PROJECT: (
        "The content version is not this project's."
    ),
    RecordingRefusal.CORPUS_VERSION_MISSING: (
        "The recording names a corpus; name the corpus version it is imported against."
    ),
    RecordingRefusal.CORPUS_OF_ANOTHER_PROJECT: "The corpus is not this project's.",
    RecordingRefusal.DOCUMENT_NOT_MAPPED: "A recorded document is mapped to no version here.",
    RecordingRefusal.DOCUMENT_DIFFERS: (
        "A recorded document is mapped to a version with another key, text or corpus version."
    ),
    RecordingRefusal.CHANGE_SET_NOT_MAPPED: (
        "A change set the recording names is mapped to no change set here."
    ),
    RecordingRefusal.CHANGE_SET_OF_ANOTHER_PROJECT: (
        "A recorded change set is mapped to another project's change set."
    ),
    RecordingRefusal.STARTED_IN_ANOTHER_PROJECT: "The recording starts in another project.",
    RecordingRefusal.NOT_SAVED: (
        "The recording ends live or with an open turn; save the Thread before recording it."
    ),
}


def refusal(rule: RecordingRefusal, subject: str | None = None) -> DmwError:
    """`INVALID_VALUE` for one refusal; `subject` names what it is about, if anything."""
    details: dict[str, JsonValue] = {"field": "recording", "rule": rule.value}
    if subject is not None:
        details["subject"] = subject
    return DmwError(ErrorCode.INVALID_VALUE, REFUSAL_MESSAGES[rule], details=details)


def require_gap_free_start(recording: RecordedThread) -> None:
    """`INVALID_VALUE` unless the entries are 1 … n and entry 1 starts the Thread: a fork
    is not imported on its own."""
    numbers = [entry.number for entry in recording.entries]
    if numbers != list(range(1, len(numbers) + 1)):
        raise refusal(RecordingRefusal.ENTRIES_NOT_GAP_FREE)
    if recording.entries[0].payload.get("kind") != "thread_started":
        raise refusal(RecordingRefusal.NOT_FROM_THE_START)


def recorded_turn_ids(recording: RecordedThread) -> frozenset[str]:
    return frozenset(
        str(entry.payload[TURN_ID_FIELD])
        for entry in recording.entries
        if isinstance(entry.payload.get(TURN_ID_FIELD), str)
    )


def mapped_value(value: JsonValue, replacements: Mapping[str, str]) -> JsonValue:
    """`value` with every recorded ID in `replacements` replaced, in keys and texts."""

    def mapped_text(text: str) -> str:
        return LOCAL_ID.sub(lambda match: replacements.get(match.group(0), match.group(0)), text)

    if isinstance(value, str):
        return mapped_text(value)
    if isinstance(value, list):
        return [mapped_value(member, replacements) for member in value]
    if isinstance(value, dict):
        return {
            mapped_text(key): mapped_value(member, replacements) for key, member in value.items()
        }
    return value


def entries_as_recorded(recording: RecordedThread) -> tuple[ThreadEntry, ...]:
    """The recorded entries as entries of the recorded Thread; `INVALID_VALUE` naming the
    first that is not a valid entry."""
    return tuple(
        _entry(recording.recorded.thread_id, entry.number, entry.at, entry.author, entry.payload)
        for entry in recording.entries
    )


def mapped_entries(
    recording: RecordedThread, thread_id: str, replacements: Mapping[str, str]
) -> tuple[ThreadEntry, ...]:
    """The entries with this server's IDs and digests computed over the mapped values."""
    return tuple(
        with_current_digests(
            _entry(
                thread_id,
                entry.number,
                entry.at,
                _object(mapped_value(entry.author, replacements)),
                _object(mapped_value(entry.payload, replacements)),
            )
        )
        for entry in recording.entries
    )


def require_recorded_digests(entries: tuple[ThreadEntry, ...]) -> None:
    """`INVALID_VALUE` naming the entries whose digests do not match their values."""
    edited: list[JsonValue] = [
        entry.number for entry in entries if with_current_digests(entry) != entry
    ]
    if edited:
        message = "Recorded digests do not match their values; the recording was changed."
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            message,
            details={"field": "entries", "rule": "digests match", "entry_numbers": edited},
        )


def with_current_digests(entry: ThreadEntry) -> ThreadEntry:
    payload = entry.payload
    match payload:
        case TurnRequestedPayload():
            updated: object = payload.model_copy(
                update={"input_digest": turn_input_digest(payload.input)}
            )
        case StepOutputPayload(output=ToolValueOutput() as output):
            updated = payload.model_copy(
                update={
                    "output": output.model_copy(update={"digest": tool_value_digest(output.value)})
                }
            )
        case ToolTurnRequestedPayload(run=run, route=route):
            inputs = {
                name: value.model_copy(update={"digest": tool_value_digest(value.value)})
                for name, value in run.inputs.items()
            }
            runtime = route.runtime if isinstance(route, ToolRuntimeRoute) else "built_in"
            digest = tool_run_digest(
                run.tool,
                runtime,
                run.parameters,
                {name: value.digest for name, value in inputs.items()},
                model=run.model,
            )
            updated = payload.model_copy(
                update={"run": run.model_copy(update={"inputs": inputs, "run_digest": digest})}
            )
        case _:
            return entry
    return entry.model_copy(update={"payload": updated})


def started_payload(entries: tuple[ThreadEntry, ...]) -> ThreadStartedPayload:
    payload = entries[0].payload
    if not isinstance(payload, ThreadStartedPayload):
        raise refusal(RecordingRefusal.NOT_FROM_THE_START)
    return payload


def version_references(entries: tuple[ThreadEntry, ...]) -> frozenset[str]:
    """Every `<id>@<version>` text the entries hold: item, document and collection versions,
    and the document part of segment references."""
    found: set[str] = set()

    def visit(value: JsonValue) -> None:
        if isinstance(value, str):
            found.update(match.group(0) for match in VERSION_REFERENCE.finditer(value))
        elif isinstance(value, list):
            for member in value:
                visit(member)
        elif isinstance(value, dict):
            for member in value.values():
                visit(member)

    for entry in entries:
        visit(entry.payload.model_dump(mode="json"))
    return frozenset(found)


def _entry(
    thread_id: str, number: int, at: object, author: JsonValue, payload: JsonValue
) -> ThreadEntry:
    try:
        return ThreadEntry.model_validate(
            {
                "thread_id": thread_id,
                "number": number,
                "at": at,
                "author": author,
                "payload": payload,
            }
        )
    except ValueError as error:  # a ValidationError is a ValueError
        message = f"Recorded entry {number} is not a valid entry."
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            message,
            details={"field": "entries", "rule": "valid entry", "entry_number": number},
            cause=error,
        ) from error


def _object(value: JsonValue) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise refusal(RecordingRefusal.ENTRY_NOT_AN_OBJECT)
    return value
