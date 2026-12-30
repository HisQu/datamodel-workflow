"""A Thread's path as a run, folded into module D's `RunFacts` (K-3, extended).
Pure: entries in, facts out; no model text enters.

Each step run is one request on the path that names a step: an agent turn, a tool turn, or
a request to a person, with the entry that ended it. A run without a step (a chat turn, an
agent's own `run_tool` call) is part of no step and is left out, and so is a request to a
person that a later request withdrew (`supersedes`). Entry numbers are read on the path, so
a fork's run names its parent's entries in the parent Thread; the parent's step runs before
the fork are the parent's run, not the fork's. Each step run names the host at its request.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final

from dmw.data import (
    GeneratedValue,
    RecordedFile,
    RecordedToolCall,
    RunFacts,
    StepRunFacts,
    UsedValue,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VERSION_SEPARATOR
from dmw.threads.domain.entries import (
    ForkOriginPayload,
    HostChangedPayload,
    HostingChangedPayload,
    HumanInputPayload,
    HumanStepRequestedPayload,
    SettingsChangedPayload,
    ThreadStartedPayload,
    UserAuthor,
)
from dmw.threads.domain.path_rules import superseded_requests
from dmw.threads.domain.path_view import with_one_start
from dmw.threads.domain.tool_turn_entries import (
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import (
    StepOutputPayload,
    ToolCallPayload,
    ToolValueOutput,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.knowledge_recording.facts import (
    data_output_at,
    recorded_agent,
    recorded_placement,
    recorded_route,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.data import RecordedPlacement
    from dmw.threads.domain.entries import EntryPayload, ThreadEntry
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.domain.tool_turn_entries import ToolInputFile
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.protocol.tool_turns import ToolValue

_ANSWERED: Final = "answered"
_WORKSPACE_FILE: Final = "workspace_file"


def run_facts(
    path: Sequence[ThreadEntry],
    thread_id: str,
    tool_placements: Mapping[str, RecordedPlacement],
) -> RunFacts:
    """The run of the Thread `thread_id`, whose path (its own entries after its parent's) is
    `path`. A tool turn's request records no placement, so `tool_placements` gives it by the
    request (`<thread>#<entry>`), from the Workflow version's flattened plan."""
    index = _PathIndex.of(path)
    start: ThreadEntry | None = None
    project_id: str | None = None
    workflow: str | None = None
    host: str | None = None  # the host now
    first_host: str | None = None  # the host at the run's start
    started_by: str | None = None
    collections: set[str] = set()
    step_runs: list[StepRunFacts] = []
    for entry in with_one_start(path):
        match entry.payload:
            case ThreadStartedPayload() as started:
                start, workflow, host = start or entry, started.workflow, started.host
                first_host = host
                project_id = started.project_id
                started_by = _user(start) or started.host
                collections.clear()
            case ForkOriginPayload() as fork:
                # The fork is a run of its own, hosted by whoever forked, in its parent's
                # project; the parent's step runs are the parent's run.
                start, workflow, started_by, host = entry, fork.workflow, fork.by, fork.by
                first_host = host
                collections.clear()
                step_runs.clear()
            case WorkflowEventPayload(event=WorkflowEventKind.STARTED, workflow=str() as chosen):
                workflow = chosen
            case HostChangedPayload(to_user=to_user):
                host = to_user
            case TurnRequestedPayload(step_key=str()) as requested if host is not None:
                step_runs.append(_agent_step(entry, requested, host, index))
            case ToolTurnRequestedPayload(step_key=str()) as requested if host is not None:
                placement = tool_placements.get(_text(entry))
                step_runs.append(_tool_step(entry, requested, placement, host, index))
            case HumanStepRequestedPayload() as requested if (
                host is not None and entry.number not in index.superseded
            ):
                step_runs.append(_person_step(entry, requested, host, index))
            case _:
                pass
        if (bindings := _bindings_of(entry.payload)) is not None:
            collections.update(_binding_collections(bindings))
    if start is None or project_id is None or first_host is None or started_by is None:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "The Thread's path has no start.")
    collections.update(_step_collections(step_runs))
    return RunFacts(
        project_id=project_id,
        thread_id=thread_id,
        host=first_host,
        started_by=started_by,
        started_at=start.at,
        workflow=workflow,
        collections=tuple(sorted(collections)),
        step_runs=tuple(step_runs),
    )


@dataclass(frozen=True, slots=True)
class _PathIndex:
    """The path read once: entries by number, each turn's end, what an agent turn's tool
    calls read, each request's last answer, and the requests withdrawn."""

    by_number: Mapping[int, ThreadEntry]
    ended: Mapping[str, ThreadEntry]
    read: Mapping[str, frozenset[str]]
    tool_calls: Mapping[str, tuple[RecordedToolCall, ...]]
    answers: Mapping[int, ThreadEntry]
    superseded: frozenset[int]
    extraction_results: frozenset[int]

    @classmethod
    def of(cls, path: Sequence[ThreadEntry]) -> _PathIndex:
        ended: dict[str, ThreadEntry] = {}
        read: dict[str, set[str]] = {}
        tool_calls: dict[str, list[RecordedToolCall]] = {}
        answers: dict[int, ThreadEntry] = {}
        extraction_results: set[int] = set()
        for entry in path:
            match entry.payload:
                case TurnFinishedPayload(turn_id=turn) | ToolTurnFinishedPayload(turn_id=turn):
                    ended.setdefault(turn, entry)
                case ToolCallPayload(turn_id=turn) as called:
                    read.setdefault(turn, set()).update(called.references_read)
                    tool_calls.setdefault(turn, []).append(
                        RecordedToolCall(
                            entry=_text(entry),
                            tool=called.tool,
                            outcome=called.outcome,
                            started_at=_tool_started_at(called.started_at, entry.at),
                            references_read=tuple(sorted(set(called.references_read))),
                        )
                    )
                case HumanInputPayload(answers_entry=number):
                    answers[number] = entry
                    if data_output_at(path, entry.number) is not None:
                        extraction_results.add(entry.number)
                case StepOutputPayload():
                    if data_output_at(path, entry.number) is not None:
                        extraction_results.add(entry.number)
                case _:
                    pass
        return cls(
            by_number={entry.number: entry for entry in path},
            ended=ended,
            read={turn: frozenset(references) for turn, references in read.items()},
            tool_calls={turn: tuple(calls) for turn, calls in tool_calls.items()},
            answers=answers,
            superseded=superseded_requests(path),
            extraction_results=frozenset(extraction_results),
        )

    def end[Payload: TurnFinishedPayload | ToolTurnFinishedPayload](
        self, turn_id: str, kind: type[Payload]
    ) -> tuple[ThreadEntry, Payload] | tuple[None, None]:
        """The entry that ended the turn, with its payload."""
        entry = self.ended.get(turn_id)
        if entry is not None and isinstance(entry.payload, kind):
            return entry, entry.payload
        return None, None


def _agent_step(
    request: ThreadEntry, requested: TurnRequestedPayload, host: str, index: _PathIndex
) -> StepRunFacts:
    by_number = index.by_number
    finished, result = index.end(requested.turn_id, TurnFinishedPayload)
    versions = requested.versions_used
    read = index.read.get(requested.turn_id, frozenset())
    used = [
        UsedValue(
            input=use.placeholder,
            entry=_ref(by_number, use.input_entry),
            references_read=tuple(sorted(set(use.references_read))),
            source=use.source,
            file=_entry_file(by_number, use.input_entry),
        )
        for use in sorted(versions.placeholders, key=lambda use: use.placeholder)
    ]
    named = {use.input_entry for use in versions.placeholders}
    used.extend(
        UsedValue(
            input=f"input_{number}",
            entry=_ref(by_number, number),
            file=_entry_file(by_number, number),
        )
        for number in versions.input_entries
        if number not in named
    )
    output = by_number.get(result.output_entry) if result and result.output_entry else None
    return StepRunFacts(
        kind="agent",
        step_key=requested.step_key or "",
        request=_text(request),
        result=_text(finished) if finished is not None else None,
        outcome=result.outcome.value if result is not None else None,
        placement=recorded_placement(versions.placement),
        step=requested.step,
        versions_used=_versions(
            versions.workflow,
            versions.prompt,
            versions.agent_instructions,
            versions.step_instructions,
            *(skill.skill for skill in requested.skills),
            *requested.item_tools,
            *read,
        ),
        content_version=versions.content_version,
        corpus_version=versions.corpus_version,
        subject=versions.subject,
        used=tuple(used),
        generated=_outputs((output,) if output is not None else (), index.extraction_results),
        tool_calls=index.tool_calls.get(requested.turn_id, ()),
        server_version=versions.server_version,
        route=recorded_route(requested.route),
        ran=recorded_agent(result) if result is not None else None,
        connector_id=result.connector_id if result is not None else None,
        requested_by=requested.requested_by,
        host=host,
        requested_at=request.at,
        ended_at=finished.at if finished is not None else None,
    )


def _tool_step(
    request: ThreadEntry,
    requested: ToolTurnRequestedPayload,
    placement: RecordedPlacement | None,
    host: str,
    index: _PathIndex,
) -> StepRunFacts:
    by_number = index.by_number
    finished, result = index.end(requested.turn_id, ToolTurnFinishedPayload)
    versions = requested.versions_used
    read = result.input_files if result is not None else {}
    used = tuple(
        UsedValue(
            input=use.input,
            entry=_ref(by_number, use.input_entry),
            references_read=tuple(sorted(set(use.references_read))),
            source=use.source,
            file=_read_file(requested.run.inputs.get(use.input), read.get(use.input)),
        )
        for use in sorted(versions.inputs, key=lambda use: use.input)
    )
    outputs = (
        tuple(by_number[number] for number in result.output_entries if number in by_number)
        if result is not None
        else ()
    )
    builtin = versions.tool if versions.tool.startswith("builtin:") else None
    return StepRunFacts(
        kind="tool",
        step_key=requested.step_key or "",
        request=_text(request),
        result=_text(finished) if finished is not None else None,
        outcome=result.outcome.value if result is not None else None,
        placement=placement,
        step=requested.step,
        versions_used=_versions(
            versions.workflow,
            None if builtin is not None else versions.tool,
        ),
        builtin_tool=builtin,
        content_version=versions.content_version,
        corpus_version=versions.corpus_version,
        source_version=versions.source_version,
        subject=versions.subject,
        used=used,
        generated=_outputs(outputs, index.extraction_results),
        server_version=versions.server_version,
        connector_id=result.connector_id if result is not None else None,
        requested_by=requested.requested_by,
        host=host,
        requested_at=request.at,
        ended_at=finished.at if finished is not None else None,
    )


def _person_step(
    request: ThreadEntry,
    requested: HumanStepRequestedPayload,
    host: str,
    index: _PathIndex,
) -> StepRunFacts:
    by_number = index.by_number
    answer = index.answers.get(request.number)
    answered = (
        answer.payload
        if answer is not None and isinstance(answer.payload, HumanInputPayload)
        else None
    )
    generated: tuple[GeneratedValue, ...] = ()
    if answer is not None and answered is not None:
        part = (
            "result" if answered.result is not None else "choice" if answered.chosen else "comment"
        )
        file = _output_file(answered.result)
        generated = (
            GeneratedValue(
                entry=_text(answer),
                part=part,
                file=file,
                extraction_result=answer.number in index.extraction_results,
            ),
        )
    return StepRunFacts(
        kind="person",
        step_key=requested.step_key,
        request=_text(request),
        result=_text(answer) if answer is not None else None,
        outcome=_ANSWERED if answer is not None else None,
        placement=recorded_placement(requested.placement),
        step=requested.step,
        versions_used=(),
        used=tuple(
            UsedValue(
                input=shown.slot,
                entry=_ref(by_number, shown.from_entry),
                file=_entry_file(by_number, shown.from_entry),
            )
            for shown in sorted(requested.inputs, key=lambda shown: shown.slot)
        ),
        generated=generated,
        performed_by=_user(answer) if answer is not None else None,
        host=host,
        requested_at=request.at,
        ended_at=answer.at if answer is not None else None,
    )


def _outputs(
    entries: Sequence[ThreadEntry], extraction_results: frozenset[int]
) -> tuple[GeneratedValue, ...]:
    return tuple(
        GeneratedValue(
            entry=_text(entry),
            part=entry.payload.part,
            file=_output_file(entry.payload.output),
            extraction_result=entry.number in extraction_results,
        )
        for entry in entries
        if isinstance(entry.payload, StepOutputPayload)
    )


def _file(kind: str, value: JsonValue, read: ToolInputFile | None = None) -> RecordedFile | None:
    """A `workspace_file` value as module D records it: its path and the metadata stated with
    it, and the digest the connector read when a tool run read the file."""
    if kind != _WORKSPACE_FILE or not isinstance(value, dict):
        return None
    path, given = value.get("path"), value.get("metadata")
    if not isinstance(path, str):
        return None
    metadata = (
        {key: text for key, text in given.items() if isinstance(text, str)}
        if isinstance(given, dict)
        else {}
    )
    return RecordedFile(
        path=path,
        sha256=read.sha256.removeprefix("sha256:") if read is not None else None,
        size_bytes=read.size_bytes if read is not None else None,
        metadata=metadata,
    )


def _read_file(value: ToolValue | None, read: ToolInputFile | None) -> RecordedFile | None:
    """A tool input's file: its value with the digest the connector read, or, without a
    `workspace_file` value, the file the connector reports it read."""
    given = _file(value.kind.value, value.value, read) if value is not None else None
    if given is not None or read is None:
        return given
    return RecordedFile(
        path=read.path, sha256=read.sha256.removeprefix("sha256:"), size_bytes=read.size_bytes
    )


def _output_file(output: StructuredOutput | None) -> RecordedFile | None:
    if not isinstance(output, ToolValueOutput):
        return None
    return _file(output.value_kind.value, output.value)


def _entry_file(by_number: Mapping[int, ThreadEntry], number: int | None) -> RecordedFile | None:
    """The workspace file an earlier entry holds: a step's output or a person's answer."""
    entry = by_number.get(number) if number is not None else None
    match entry.payload if entry is not None else None:
        case StepOutputPayload(output=output):
            return _output_file(output)
        case HumanInputPayload(result=output):
            return _output_file(output)
        case _:
            return None


def _versions(*references: str | None) -> tuple[str, ...]:
    return tuple(sorted({reference for reference in references if reference}))


def _ref(by_number: Mapping[int, ThreadEntry], number: int | None) -> str | None:
    entry = by_number.get(number) if number is not None else None
    return _text(entry) if entry is not None else None


def _text(entry: ThreadEntry) -> str:
    return f"{entry.thread_id}#{entry.number}"


def _user(entry: ThreadEntry) -> str | None:
    return entry.author.user_id if isinstance(entry.author, UserAuthor) else None


def _bindings_of(payload: EntryPayload) -> ThreadBindings | None:
    match payload:
        case (
            ThreadStartedPayload(bindings=bindings)
            | ForkOriginPayload(bindings=bindings)
            | SettingsChangedPayload(bindings=bindings)
        ):
            return bindings
        case HostChangedPayload(settings=carried) | HostingChangedPayload(settings=carried):
            return carried.bindings if carried is not None else None
        case _:
            return None


def _binding_collections(bindings: ThreadBindings) -> set[str]:
    references = (bindings.content_version, bindings.corpus_version, bindings.source_version)
    return {_collection_id(reference) for reference in references if reference is not None}


def _step_collections(step_runs: Sequence[StepRunFacts]) -> set[str]:
    return {
        _collection_id(reference)
        for step in step_runs
        for reference in (step.content_version, step.corpus_version, step.source_version)
        if reference is not None
    }


def _collection_id(reference: str) -> str:
    return reference.partition(VERSION_SEPARATOR)[0]


def _tool_started_at(text: str, fallback: datetime) -> datetime:
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return fallback
    return parsed if parsed.tzinfo is not None else fallback
