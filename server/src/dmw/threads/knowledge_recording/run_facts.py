"""A Thread's path as a run, folded into module D's `RunFacts` (K-3, extended; built
provisionally, awaiting acceptance). Pure: entries in, facts out; no model text enters.

Each step run is one request on the path that names a step: an agent turn, a tool turn, or
a request to a person, with the entry that ended it. A run without a step (a chat turn, an
agent's own `run_tool` call) is part of no step and is left out. Entry numbers are read on
the path, so a fork's run names its parent's entries in the parent Thread.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Final

from dmw.data import (
    GeneratedValue,
    RecordedFile,
    RunFacts,
    StepRunFacts,
    UsedValue,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import (
    ForkOriginPayload,
    HostChangedPayload,
    HumanInputPayload,
    HumanStepRequestedPayload,
    ThreadStartedPayload,
    UserAuthor,
)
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
    recorded_agent,
    recorded_placement,
    recorded_route,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.data import RecordedPlacement
    from dmw.threads.domain.entries import ThreadEntry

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
    by_number = {entry.number: entry for entry in path}
    start: ThreadEntry | None = None
    project_id: str | None = None
    workflow: str | None = None
    host: str | None = None
    started_by: str | None = None
    step_runs: list[StepRunFacts] = []
    for entry in path:
        match entry.payload:
            case ThreadStartedPayload() as started:
                start, workflow, host = entry, started.workflow, started.host
                project_id = started.project_id
                started_by = _user(entry) or started.host
            case ForkOriginPayload() as fork:
                start, workflow, started_by = entry, fork.workflow, fork.by
                project_id = fork.project_id
                host = host or fork.by
            case WorkflowEventPayload(event=WorkflowEventKind.STARTED, workflow=str() as chosen):
                workflow = chosen
            case HostChangedPayload(to_user=to_user):
                host = to_user
            case TurnRequestedPayload(step_key=str()) as requested:
                step_runs.append(_agent_step(entry, requested, path, by_number))
            case ToolTurnRequestedPayload(step_key=str()) as requested:
                placement = tool_placements.get(_text(entry))
                step_runs.append(_tool_step(entry, requested, placement, path, by_number))
            case HumanStepRequestedPayload() as requested:
                step_runs.append(_person_step(entry, requested, path, by_number))
            case _:
                pass
    if start is None or project_id is None or host is None or started_by is None:
        raise DmwError(ErrorCode.THREAD_LOG_INVALID, "The Thread's path has no start.")
    return RunFacts(
        project_id=project_id,
        thread_id=thread_id,
        host=host,
        started_by=started_by,
        started_at=start.at,
        workflow=workflow,
        step_runs=tuple(step_runs),
    )


def _agent_step(
    request: ThreadEntry,
    requested: TurnRequestedPayload,
    path: Sequence[ThreadEntry],
    by_number: Mapping[int, ThreadEntry],
) -> StepRunFacts:
    ended = _ended(path, requested.turn_id, TurnFinishedPayload)
    finished, result = ended if ended is not None else (None, None)
    versions = requested.versions_used
    read = {
        reference
        for entry in path
        if isinstance(entry.payload, ToolCallPayload) and entry.payload.turn_id == requested.turn_id
        for reference in entry.payload.references_read
    }
    used = [
        UsedValue(
            input=use.placeholder,
            entry=_ref(by_number, use.input_entry),
            references_read=tuple(sorted(set(use.references_read))),
        )
        for use in sorted(versions.placeholders, key=lambda use: use.placeholder)
    ]
    named = {use.input_entry for use in versions.placeholders}
    used.extend(
        UsedValue(input=f"input_{number}", entry=_ref(by_number, number))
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
            versions.content_version,
            versions.corpus_version,
            versions.subject,
            versions.agent_instructions,
            versions.step_instructions,
            *(skill.skill for skill in requested.skills),
            *requested.item_tools,
            *read,
        ),
        used=tuple(used),
        generated=_outputs((output,) if output is not None else ()),
        route=recorded_route(requested.route),
        ran=recorded_agent(result) if result is not None else None,
        connector_id=result.connector_id if result is not None else None,
        requested_by=requested.requested_by,
        requested_at=request.at,
        started_at=_time(result.started_at) if result is not None else None,
        ended_at=_time(result.finished_at) if result is not None else None,
    )


def _tool_step(
    request: ThreadEntry,
    requested: ToolTurnRequestedPayload,
    placement: RecordedPlacement | None,
    path: Sequence[ThreadEntry],
    by_number: Mapping[int, ThreadEntry],
) -> StepRunFacts:
    ended = _ended(path, requested.turn_id, ToolTurnFinishedPayload)
    finished, result = ended if ended is not None else (None, None)
    versions = requested.versions_used
    files = result.input_files if result is not None else {}
    used = tuple(
        UsedValue(
            input=use.input,
            entry=_ref(by_number, use.input_entry),
            references_read=tuple(sorted(set(use.references_read))),
            file=(
                RecordedFile(
                    path=file.path,
                    sha256=file.sha256.removeprefix("sha256:"),
                    size_bytes=file.size_bytes,
                )
                if (file := files.get(use.input)) is not None
                else None
            ),
        )
        for use in sorted(versions.inputs, key=lambda use: use.input)
    )
    outputs = (
        tuple(by_number[number] for number in result.output_entries if number in by_number)
        if result is not None
        else ()
    )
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
            versions.tool if not versions.tool.startswith("builtin:") else None,
            versions.content_version,
            versions.corpus_version,
            versions.subject,
            versions.source_version,
        ),
        used=used,
        generated=_outputs(outputs),
        connector_id=result.connector_id if result is not None else None,
        requested_by=requested.requested_by,
        requested_at=request.at,
        started_at=_time(result.started_at) if result is not None else None,
        ended_at=_time(result.finished_at) if result is not None else None,
    )


def _person_step(
    request: ThreadEntry,
    requested: HumanStepRequestedPayload,
    path: Sequence[ThreadEntry],
    by_number: Mapping[int, ThreadEntry],
) -> StepRunFacts:
    found = next(
        (
            (entry, entry.payload)
            for entry in reversed(path)
            if isinstance(entry.payload, HumanInputPayload)
            and entry.payload.answers_entry == request.number
        ),
        None,
    )
    answer, answered = found if found is not None else (None, None)
    generated: tuple[GeneratedValue, ...] = ()
    if answer is not None and answered is not None:
        part = (
            "result" if answered.result is not None else "choice" if answered.chosen else "comment"
        )
        generated = (GeneratedValue(entry=_text(answer), part=part),)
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
            UsedValue(input=shown.slot, entry=_ref(by_number, shown.from_entry))
            for shown in sorted(requested.inputs, key=lambda shown: shown.slot)
        ),
        generated=generated,
        performed_by=_user(answer) if answer is not None else None,
        requested_at=request.at,
        ended_at=answer.at if answer is not None else None,
    )


def _outputs(entries: Sequence[ThreadEntry]) -> tuple[GeneratedValue, ...]:
    generated: list[GeneratedValue] = []
    for entry in entries:
        if not isinstance(entry.payload, StepOutputPayload):
            continue
        output = entry.payload.output
        file = None
        if isinstance(output, ToolValueOutput) and output.value_kind.value == _WORKSPACE_FILE:
            value = output.value
            path = value.get("path") if isinstance(value, dict) else None
            file = path if isinstance(path, str) else None
        generated.append(GeneratedValue(entry=_text(entry), part=entry.payload.part, file=file))
    return tuple(generated)


def _ended[Payload: TurnFinishedPayload | ToolTurnFinishedPayload](
    path: Sequence[ThreadEntry], turn_id: str, kind: type[Payload]
) -> tuple[ThreadEntry, Payload] | None:
    """The entry that ended the turn, with its payload."""
    for entry in path:
        payload = entry.payload
        if isinstance(payload, kind) and payload.turn_id == turn_id:
            return entry, payload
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


def _time(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text is not None else None
