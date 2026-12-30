"""Which entries of a Thread's path a save as a Workflow takes, read as they ran (reviews.md
R-8). Pure: the save, the entries it offers and the offer itself all read them here."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import StepStart, ToolPermissions
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload, ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    StepOutputPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import TurnKind, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.public.process import PlannedInput
    from dmw.threads.domain.entries import ThreadEntry

_PREVIEW_CHARACTERS: Final = 80


class PickedKind(StrEnum):
    STEP_TURN = "step_turn"
    REPLY_TURN = "reply_turn"
    HUMAN_STEP = "human_step"


@dataclass(frozen=True, slots=True)
class WorkflowPick:
    """One entry the participant picked, with the key and start they chose."""

    entry_number: int
    key: str | None
    start: StepStart
    keep: tuple[str, ...] = ()
    """The step's inputs whose values, as the entry's request holds them, become defaults."""


@dataclass(frozen=True, slots=True)
class PickedEntry:
    """A pick read from the path: what ran, and which entries it produced."""

    pick: WorkflowPick
    kind: PickedKind
    step: str | None
    """The pinned step version; `None` for a reply turn, whose step is created."""
    step_key: str | None
    input_entries: Mapping[str, int]
    """Per placeholder (agent) or slot (human), the entry its input came from."""
    produced: Mapping[int, str]
    """Entry number → kind of each entry this pick produced; a tool step's output by its name."""
    tool: bool = False
    """A tool step, which the list keeps under `STEP_TURN` for pages opened before it had any."""
    parts: Mapping[str, str] | None = None
    """A tool step's inputs by the part each was read from: a step output's own name, and any
    other once the runner's reading named it (`input_parts.parts_read`)."""
    covered_texts: tuple[str, ...] = ()
    dmw_tools: tuple[str, ...] = ()
    item_tools: tuple[str, ...] = ()
    """The tool versions the reply turn could run with `run_tool` (W2-6)."""


@dataclass(frozen=True, slots=True)
class OpenInput:
    """An input the saved Workflow asks for at its start while no picked entry fills it."""

    planned: PlannedInput
    filled_by: int | None
    """The listed entry whose output fills it while that entry is picked too."""


@dataclass(frozen=True, slots=True)
class GivenValue:
    """A value a person gave a picked step beyond its own defaults, as its request holds it."""

    planned: PlannedInput
    value: JsonValue
    keepable: bool
    """Whether a save may keep it as a default; where not, the saved Workflow loses it."""


@dataclass(frozen=True, slots=True)
class SaveCandidate:
    """An entry the save accepts as a step, as the save dialog lists it."""

    entry_number: int
    kind: PickedKind
    tool: bool
    step_key: str | None
    preview: str
    """The start of a reply's first message; empty for a step."""
    default_start: StepStart
    step: str | None
    """The step version it ran; `None` for a reply."""
    open_inputs: tuple[OpenInput, ...]
    given: tuple[GivenValue, ...]


@dataclass(slots=True)
class _PathIndex:
    by_number: dict[int, ThreadEntry] = field(default_factory=dict)
    turn_entries: dict[str, list[ThreadEntry]] = field(default_factory=dict)
    answers: dict[int, ThreadEntry] = field(default_factory=dict)

    def add(self, entry: ThreadEntry) -> int | None:
        """Take the path's next entry; the request it settles, if it settles one."""
        self.by_number[entry.number] = entry
        payload = entry.payload
        if isinstance(payload, StepOutputPayload | TurnFinishedPayload | ToolTurnFinishedPayload):
            self.turn_entries.setdefault(payload.turn_id, []).append(entry)
        elif isinstance(payload, HumanInputPayload):
            self.answers[payload.answers_entry] = entry
            return payload.answers_entry
        if isinstance(payload, TurnFinishedPayload | ToolTurnFinishedPayload):
            return payload.request_entry
        return None


def read_picks(
    path: Sequence[ThreadEntry], picks: Sequence[WorkflowPick], *, saved_at: int
) -> tuple[PickedEntry, ...]:
    """The picks as they ran on the path up to `saved_at`; `INVALID_VALUE` naming the first
    pick that is not a finished step, reply or answered human step, or out of order."""
    index = _PathIndex()
    for entry in path:
        if entry.number <= saved_at:
            index.add(entry)
    if saved_at not in index.by_number:
        message = "The Thread has no entry with this number on its path."
        raise invalid_save(message, field="saved_at")
    numbers = [pick.entry_number for pick in picks]
    if not picks or numbers != sorted(set(numbers)):
        message = "Pick at least one entry, each once, in path order."
        raise invalid_save(message, field="steps")
    return tuple(_picked(index, pick) for pick in picks)


def accepted_entries(path: Iterable[ThreadEntry]) -> tuple[PickedEntry, ...]:
    """Every entry of the path the save accepts as a step (R-8), in path order."""
    accepted = {read.pick.entry_number: read for read in _accepted(path)}
    return tuple(read for _, read in sorted(accepted.items()))


def save_candidate(
    read: PickedEntry, open_inputs: tuple[OpenInput, ...], given: tuple[GivenValue, ...]
) -> SaveCandidate:
    """An accepted entry as the save dialog lists it."""
    return SaveCandidate(
        entry_number=read.pick.entry_number,
        kind=read.kind,
        tool=read.tool,
        step_key=read.step_key,
        step=read.step,
        preview=next(iter(read.covered_texts), "")[:_PREVIEW_CHARACTERS],
        # A person step costs nothing, so it starts by itself unless changed (W-11).
        default_start=(
            StepStart.AUTOMATIC if read.kind is PickedKind.HUMAN_STEP else StepStart.ON_REQUEST
        ),
        open_inputs=open_inputs,
        given=given,
    )


def offers_a_save(path: Iterable[ThreadEntry]) -> bool:
    """Whether the save accepts any entry of the path, read only until the first is settled."""
    return next(_accepted(path), None) is not None


def _accepted(path: Iterable[ThreadEntry]) -> Iterator[PickedEntry]:
    """The entries the save accepts, by the reading `read_picks` refuses the others with, each
    as soon as the path settles it: no entry is accepted before its turn finished or its request
    was answered. A request answered twice comes twice."""
    index = _PathIndex()
    for entry in path:
        settled = index.add(entry)
        if settled is not None:
            read = _read(index, WorkflowPick(settled, None, StepStart.ON_REQUEST))
            if isinstance(read, PickedEntry):
                yield read


def _picked(index: _PathIndex, pick: WorkflowPick) -> PickedEntry:
    read = _read(index, pick)
    if isinstance(read, str):
        raise invalid_save(read, field="steps")
    return read


def _read(index: _PathIndex, pick: WorkflowPick) -> PickedEntry | str:
    """The entry as it ran, or why the save does not accept it as a step (R-8)."""
    entry = index.by_number.get(pick.entry_number)
    payload = entry.payload if entry is not None else None
    if isinstance(payload, TurnRequestedPayload):
        return _turn(index, pick, payload)
    if isinstance(payload, ToolTurnRequestedPayload) and payload.step is not None:
        return _tool_step(index, pick, payload)
    if isinstance(payload, HumanStepRequestedPayload):
        return _human_step(index, pick, payload)
    return f"Entry {pick.entry_number} is not a turn or a human step on the path."


def _turn(
    index: _PathIndex, pick: WorkflowPick, payload: TurnRequestedPayload
) -> PickedEntry | str:
    """A completed step turn pins its step; a completed reply turn carries its messages."""
    produced = {
        item.number: item.payload.kind for item in index.turn_entries.get(payload.turn_id, [])
    }
    finished = [
        item.payload
        for item in index.turn_entries.get(payload.turn_id, [])
        if isinstance(item.payload, TurnFinishedPayload)
    ]
    if not finished or finished[0].outcome is not TurnOutcome.COMPLETED:
        return f"Entry {pick.entry_number} is a turn that did not complete."
    if payload.turn_kind is TurnKind.REPLY:
        messages = (index.by_number.get(number) for number in payload.covers)
        covered = tuple(
            message.payload.text
            for message in messages
            if message is not None and isinstance(message.payload, MessagePayload)
        )
        if not "".join(covered).strip():
            return f"Entry {pick.entry_number} covered no message text."
        if len(payload.item_tools) > ToolPermissions.maximum:
            return f"Entry {pick.entry_number} could run more tools than a step may name."
        return PickedEntry(
            pick=pick,
            kind=PickedKind.REPLY_TURN,
            step=None,
            step_key=None,
            input_entries={},
            produced=produced,
            covered_texts=covered,
            dmw_tools=tuple(payload.tools.dmw),
            item_tools=payload.item_tools,
        )
    return PickedEntry(
        pick=pick,
        kind=PickedKind.STEP_TURN,
        step=payload.step,
        step_key=payload.step_key,
        input_entries={
            use.placeholder: use.input_entry
            for use in payload.versions_used.placeholders
            if use.input_entry is not None
        },
        produced=produced,
    )


def _tool_step(
    index: _PathIndex, pick: WorkflowPick, payload: ToolTurnRequestedPayload
) -> PickedEntry | str:
    """A completed tool step pins its step."""
    made = index.turn_entries.get(payload.turn_id, [])
    if not any(
        isinstance(item.payload, ToolTurnFinishedPayload)
        and item.payload.outcome is TurnOutcome.COMPLETED
        for item in made
    ):
        return f"Entry {pick.entry_number} is a tool step that did not complete."
    read = {
        use.input: use.input_entry
        for use in payload.versions_used.inputs
        if use.input_entry is not None
    }
    sources = {name: index.by_number.get(number) for name, number in read.items()}
    return PickedEntry(
        pick=pick,
        kind=PickedKind.STEP_TURN,
        tool=True,
        step=payload.step,
        step_key=payload.step_key,
        input_entries=read,
        produced={
            item.number: item.payload.part
            for item in made
            if isinstance(item.payload, StepOutputPayload)
        },
        parts={
            name: source.payload.part
            for name, source in sources.items()
            if source is not None and isinstance(source.payload, StepOutputPayload)
        },
    )


def _human_step(
    index: _PathIndex, pick: WorkflowPick, payload: HumanStepRequestedPayload
) -> PickedEntry | str:
    """An answered person step pins its step."""
    answer = index.answers.get(pick.entry_number)
    if answer is None:
        return f"Entry {pick.entry_number} is a human step nobody answered."
    return PickedEntry(
        pick=pick,
        kind=PickedKind.HUMAN_STEP,
        step=payload.step,
        step_key=payload.step_key,
        input_entries={
            given.slot: given.from_entry for given in payload.inputs if given.from_entry is not None
        },
        produced={answer.number: "human_input"},
    )


def invalid_save(message: str, *, field: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, message, details={"field": field})
