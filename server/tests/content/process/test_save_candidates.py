"""Spec: reviews.md R-8: what a Run offers to a save as a process schema is what the save
accepts: "a `turn_requested` that finished `completed`, or a `human_step_requested` that was
answered". One table holds both, so a Run never lists an entry its save refuses, or keeps back
one it accepts. The Thread logs are synthetic, the content module is real. Fictional texts."""

from __future__ import annotations

from contextlib import nullcontext
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest

from dmw.content.process.tool_file_texts import STARTER_TOOL
from dmw.content.public.process import AgentStepDefinition, StepStart
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads import WorkflowPick
from dmw.threads.domain.saved_picks import (
    PickedKind,
    accepted_entries,
    offers_a_save,
)
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.protocol.turns import TurnOutcome
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import merged
from tests.content.process.test_workflow_saving import AUTHOR, _pinned_review_step, _saving
from tests.support import admit_any_pins
from tests.threads.log_builder import LogBuilder
from tests.threads.process_support import tool_step
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from dmw.content import ContentModule
    from dmw.threads import SavedWorkflow
    from dmw.threads.domain.entries import ThreadEntry

type _Entry = Callable[[LogBuilder, _Pins], int]
"""Writes one thing a Run may hold, with the step version it pins; gives its entry."""


@dataclass(frozen=True)
class _Pins:
    """A person's and a tool's step version the project holds."""

    person: str
    tool: str


async def _pins(content: ContentModule, project: ProjectId) -> _Pins:
    checks = tool_step("builtin:run_checks@1", name="Run the checks", inputs={})
    view = await merged(content, project, [CreateItem(checks)])
    tool = new_reference(view, ProjectItemKind.STEP, checks.name)
    return _Pins(await _pinned_review_step(content, project), tool)


type _Offered = tuple[PickedKind, str | None, str, StepStart]
"""What a listed entry says beside its number."""


def _turn(step_key: str | None, outcome: TurnOutcome | None, *, says: str | None = None) -> _Entry:
    """An agent's turn that ended with `outcome`, or is still open."""

    def written(log: LogBuilder, pins: _Pins) -> int:
        covers = () if says is None else (log.message(says),)
        turn = TurnId.generate()
        pinned = pins.person if step_key else None
        request = log.requested(turn, step_key=step_key, covers=covers, step=pinned)
        if outcome is not None:
            log.finished(turn, request, outcome=outcome)
        return request

    return written


def _person_step(*, answered: bool) -> _Entry:
    def written(log: LogBuilder, pins: _Pins) -> int:
        request = log.human_step("check")
        payload = log.entries[-1].payload.model_copy(update={"step": pins.person})
        log.entries[-1] = log.entries[-1].model_copy(update={"payload": payload})
        if answered:
            log.answered(request)
        return request

    return written


def _tool_run(step_key: str | None, outcome: TurnOutcome | None) -> _Entry:
    """A tool's run that ended with `outcome`, or is still open; of no step without a key."""

    def written(log: LogBuilder, pins: _Pins) -> int:
        turn = TurnId.generate()
        asked = built_in_tool_request(turn, step_key=step_key, based_on_entry=1)
        pinned = pins.tool if step_key else None
        request = log.appended(asked.model_copy(update={"step": pinned}))
        if outcome is not None:
            ended = tool_turn_finished(turn, request)
            log.appended(ended.model_copy(update={"outcome": outcome}))
        return request

    return written


_DONE = TurnOutcome.COMPLETED
_ASKED = "Name the fictional abbey, as {{tag}}."


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("written", "offered"),
    [
        (_turn("annotate", _DONE), (PickedKind.STEP_TURN, "annotate", "", StepStart.ON_REQUEST)),
        (
            _turn("outer.mark", _DONE),
            (PickedKind.STEP_TURN, "outer.mark", "", StepStart.ON_REQUEST),
        ),
        (
            _turn(None, _DONE, says=_ASKED),
            (PickedKind.REPLY_TURN, None, _ASKED, StepStart.ON_REQUEST),
        ),
        (_person_step(answered=True), (PickedKind.HUMAN_STEP, "check", "", StepStart.AUTOMATIC)),
        (_turn("annotate", TurnOutcome.FAILED), None),
        (_turn("annotate", TurnOutcome.CANCELLED), None),
        (_turn("annotate", None), None),
        (_turn(None, _DONE), None),
        (_person_step(answered=False), None),
        (_tool_run("convert", _DONE), (PickedKind.STEP_TURN, "convert", "", StepStart.ON_REQUEST)),
        (_tool_run("convert", TurnOutcome.FAILED), None),
        (_tool_run("convert", None), None),
        (_tool_run(None, _DONE), None),
        (lambda log, _step: log.message("A message is no step."), None),
    ],
    ids=[
        "step",
        "step-of-a-sub-workflow",
        "reply",
        "answered-person-step",
        "failed-step",
        "cancelled-step",
        "open-step",
        "reply-to-no-message",
        "unanswered-person-step",
        "tool-step",
        "failed-tool-step",
        "open-tool-step",
        "tool-run-of-no-step",
        "message",
    ],
)
async def test_a_run_offers_an_entry_exactly_when_its_save_accepts_it(
    content_module: ContentModule,
    written: _Entry,
    offered: _Offered | None,
) -> None:
    project = ProjectId.generate()
    log = LogBuilder().started(workflow=False)
    entry = written(log, await _pins(content_module, project))

    await _offered_exactly_when_saved(content_module, project, log, entry, offered)


async def _offered_exactly_when_saved(
    content_module: ContentModule,
    project: ProjectId,
    log: LogBuilder,
    entry: int,
    offered: _Offered | None,
) -> SavedWorkflow | None:
    """The entry is listed as `offered` and saved, or neither."""
    listed = (await _saving(log, project, content_module).save_offer(log.thread_id)).candidates
    assert [
        (item.entry_number, item.kind, item.step_key, item.preview, item.default_start)
        for item in listed
    ] == ([] if offered is None else [(entry, *offered)])
    assert offers_a_save(log.entries) is (offered is not None)

    saved = None
    refused = pytest.raises(DmwError) if offered is None else nullcontext()
    with refused as error:
        saved = await _saving(log, project, content_module).save_as_workflow(
            log.thread_id,
            saved_at=log.entries[-1].number,
            picks=[WorkflowPick(entry, None, StepStart.ON_REQUEST)],
            name="Fictional process",
            description="Saved from a fictional Thread.",
            actor=AUTHOR,
        )
        assert [step.entry_number for step in saved.steps] == [entry]
    if error is not None:
        assert error.value.code is ErrorCode.INVALID_VALUE
    return saved


@pytest.mark.asyncio
async def test_a_tool_step_is_marked_as_one_and_counts_only_once_it_finished_by_the_save(
    content_module: ContentModule,
) -> None:
    """Under the kind a page opened before tool steps were saved knows, so it keeps its rows."""
    project = ProjectId.generate()
    step = (await _pins(content_module, project)).tool
    log = LogBuilder().started(workflow=False)
    turn = TurnId.generate()
    asked = built_in_tool_request(turn, step_key="convert", based_on_entry=1)
    request = log.appended(asked.model_copy(update={"step": step}))
    before = log.message("Written while the tool ran.")
    log.appended(tool_turn_finished(turn, request))
    saving = _saving(log, project, content_module)

    (listed,) = (await saving.save_offer(log.thread_id)).candidates

    assert (listed.kind.value, listed.tool) == ("step_turn", True)
    with pytest.raises(DmwError) as refused:
        await saving.save_as_workflow(
            log.thread_id,
            saved_at=before,
            picks=[WorkflowPick(request, None, StepStart.ON_REQUEST)],
            name="Fictional process",
            description="",
            actor=AUTHOR,
        )
    assert refused.value.code is ErrorCode.INVALID_VALUE


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [50, 51])
async def test_a_reply_is_offered_with_as_many_tools_as_a_step_can_name(
    content_module: ContentModule, count: int
) -> None:
    """The table's rule at module B's limit of 50 tools in a step (workflows.md W-4): a reply has
    the tools of every message it answers, so it may have more, and its step keeps each one."""
    project = ProjectId.generate()
    tools = await _published_tools(content_module, project, count)
    log = LogBuilder().started(workflow=False)
    entry = _turn(None, _DONE, says=_ASKED)(log, _Pins("", ""))
    request = log.entries[entry - 1]
    assert isinstance(request.payload, TurnRequestedPayload)
    given = request.payload.tools.model_copy(update={"dmw": ["run_tool"]})
    payload = request.payload.model_copy(update={"item_tools": tools, "tools": given})
    log.entries[entry - 1] = request.model_copy(update={"payload": payload})
    fits = (PickedKind.REPLY_TURN, None, _ASKED, StepStart.ON_REQUEST) if count == 50 else None

    saved = await _offered_exactly_when_saved(content_module, project, log, entry, fits)

    if saved is not None:
        step = await content_module.process_items.open_step(VersionRef.parse(saved.steps[0].step))
        assert isinstance(step.definition, AgentStepDefinition)
        assert step.definition.tools.item_tools == tools


@pytest.mark.asyncio
async def test_an_imported_reply_with_tools_no_step_can_name_leaves_the_list_whole(
    content_module: ContentModule,
) -> None:
    """DMW gives `run_tool` with every item tool; a file brought in may name one alone."""
    project = ProjectId.generate()
    log = LogBuilder().started(workflow=False)
    reply = _turn(None, _DONE, says=_ASKED)(log, _Pins("", ""))
    request = log.entries[reply - 1]
    tools = await _published_tools(content_module, project, 1)
    payload = request.payload.model_copy(update={"item_tools": tools})
    log.entries[reply - 1] = request.model_copy(update={"payload": payload})
    step = _person_step(answered=True)(log, await _pins(content_module, project))

    offer = await _saving(log, project, content_module).save_offer(log.thread_id)

    assert [item.entry_number for item in offer.candidates] == [reply, step]


async def _published_tools(
    content: ContentModule, project: ProjectId, count: int
) -> tuple[str, ...]:
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional tools",
        edits=[
            CreateItem(STARTER_TOOL.model_copy(update={"name": f"fictional_tool_{number}"}))
            for number in range(count)
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Tools."
    )
    return tuple(str(item.new) for item in view.diff.items)


def test_the_offer_is_read_only_up_to_the_first_entry_a_save_takes() -> None:
    """Every read of a Run asks for the offer, so a long Run's tail costs it nothing; the list
    has every entry once, in path order, whichever was settled first."""
    log = LogBuilder().started(workflow=False)
    waiting = log.human_step("check")
    reply = _turn(None, _DONE, says="Name the fictional abbey.")(log, _Pins("", ""))
    settled = len(log.entries)
    log.answered(waiting)
    log.answered(waiting)
    read: list[int] = []

    def path() -> Iterator[ThreadEntry]:
        for entry in log.entries:
            read.append(entry.number)
            yield entry

    assert offers_a_save(path())

    assert read == list(range(1, settled + 1))
    assert [item.pick.entry_number for item in accepted_entries(log.entries)] == [waiting, reply]
