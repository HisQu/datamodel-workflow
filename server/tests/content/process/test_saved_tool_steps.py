"""Spec: reviews.md R-8: a finished tool step is saved with its version pinned and its inputs wired
to the parts its run read; one that acts on a person's answer (ADR-0026-D2) is saved only with the
step that gave it. The Thread logs are synthetic, the content module is real. Fictional texts."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepStart
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId, TurnId
from dmw.threads import WorkflowPick
from dmw.threads.domain.entries import HumanStepRequestedPayload, ThreadStartedPayload
from dmw.threads.domain.tool_turn_entries import ToolInputUse
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.protocol.turns import TurnOutcome
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import merged
from tests.content.process.test_save_candidates import _Pins, _tool_run
from tests.content.process.test_saved_open_inputs import _added, _person
from tests.content.process.test_workflow_saving import AUTHOR, _saving
from tests.support import at, each
from tests.threads.log_builder import LogBuilder
from tests.threads.process_support import (
    change_set_review_step,
    merge_step,
    tool_step,
    use,
    workflow,
)
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads import SavedWorkflow

pytestmark = pytest.mark.asyncio

EDIT = _person("Edit an item", {}, response={"kind": "propose_change"})
ITEM: Final[JsonValue] = {"accepts": ["item"], "required": True}


async def _merged_run(
    content: ContentModule,
    project: ProjectId,
    *,
    bound_to: str | None = None,
    passed_over: bool = False,
) -> tuple[LogBuilder, list[int]]:
    """A Run whose person proposed a change, whose curator asked to merge it and whose tool step
    merged it, at the project's content version or `bound_to`; and its three requests. With
    `passed_over`, its Workflow has a step before them that nobody did or skipped."""
    edit, review, merge = await _added(
        content, project, EDIT, change_set_review_step(), merge_step()
    )
    made = workflow(
        [
            *([use("before", edit)] if passed_over else []),
            use("edit", edit),
            use("review", review, {"change_set": {"from_step": "edit", "part": "result"}}),
            use("merge", merge, {"change_set": {"from_step": "review", "part": "result"}}),
        ]
    )
    view = await merged(content, project, [CreateItem(made)])
    version = bound_to or str(await content.project_content.latest_version(project))
    log = LogBuilder().started(workflow=True)
    started = log.entries[0].payload
    assert isinstance(started, ThreadStartedPayload)
    follows = {
        "project_id": str(project),
        "workflow": new_reference(view, ProjectItemKind.WORKFLOW, made.name),
        "bindings": started.bindings.model_copy(update={"content_version": version}),
    }
    log.entries[0] = log.entries[0].model_copy(
        update={"payload": started.model_copy(update=follows)}
    )
    change = ChangeSetResult(
        output_kind="change_set", change_set_id=str(ChangeSetId.generate()), head="a" * 40
    )

    def pin(step: str, **changed: object) -> None:
        payload = log.entries[-1].payload.model_copy(update={"step": step, **changed})
        log.entries[-1] = log.entries[-1].model_copy(update={"payload": payload})

    asked = log.human_step("edit")
    pin(edit)
    proposed = log.answered(asked, change)
    reviewed = log.change_set_review("review", change)
    requested = log.entries[-1].payload
    assert isinstance(requested, HumanStepRequestedPayload)
    (shown,) = requested.inputs
    pin(review, inputs=(shown.model_copy(update={"from_entry": proposed}),))
    decided = log.curator_answered(reviewed, ReviewDecisionKind.MERGE, change)
    turn = TurnId.generate()
    read = ToolInputUse(
        input="change_set",
        source="input",
        selector_kind=None,
        selector_version=None,
        references_read=(),
        input_entry=decided,
    )
    request = built_in_tool_request(turn, step_key="merge", based_on_entry=decided)
    used = request.versions_used.model_copy(update={"inputs": (read,)})
    ran = log.appended(request.model_copy(update={"step": merge, "versions_used": used}))
    log.appended(tool_turn_finished(turn, ran))
    return log, [asked, reviewed, ran]


async def _save(
    content: ContentModule, project: ProjectId, log: LogBuilder, entries: Sequence[int]
) -> SavedWorkflow:
    return await _saving(log, project, content).save_as_workflow(
        log.thread_id,
        saved_at=log.entries[-1].number,
        picks=[WorkflowPick(entry, None, StepStart.ON_REQUEST) for entry in entries],
        name="Merge once more",
        description="",
        actor=AUTHOR,
    )


async def test_a_merge_is_saved_with_the_answer_it_acted_on_and_refused_without_it(
    content_module: ContentModule,
) -> None:
    """The input records the answer's entry alone; the runner's reading names its part."""
    project = ProjectId.generate()
    log, asked = await _merged_run(content_module, project)

    saved = await _save(content_module, project, log, asked)

    (made,) = (i for i in saved.change_set.diff.items if i.kind is ProjectItemKind.WORKFLOW)
    assert made.new is not None
    stored = json.loads(await content_module.project_content.item_file(made.new))
    assert [at(step, "input_bindings") for step in each(stored, "steps")] == [
        {},
        {"change_set": {"from_step": "edit", "part": "result"}},
        {"change_set": {"from_step": "review", "part": "result"}},
    ]
    changes = content_module.project_change_sets
    before = await changes.list_change_sets(project, state=None, limit=50)
    for without in (asked[2:], [asked[0], asked[2]]):
        with pytest.raises(DmwError, match="acts on a person's answer"):
            await _save(content_module, project, log, without)
    assert await changes.list_change_sets(project, state=None, limit=50) == before
    offer = await _saving(log, project, content_module).save_offer(log.thread_id)
    assert [item.open_inputs for item in offer.candidates] == [(), (), ()]


@pytest.mark.parametrize(
    ("passed_over", "refusal"),
    [(False, ErrorCode.INVALID_VALUE), (True, ErrorCode.THREAD_LOG_INVALID)],
    ids=["its-workflow-does-not-open", "its-path-does-not-follow-it"],
)
async def test_a_tool_step_whose_reading_fails_is_left_out_and_the_rest_is_listed(
    content_module: ContentModule, *, passed_over: bool, refusal: ErrorCode
) -> None:
    """The merge's part is read by the Workflow the Run followed; the other two steps record all
    they need."""
    project, other = ProjectId.generate(), ProjectId.generate()
    await _added(content_module, other, EDIT)
    elsewhere = str(await content_module.project_content.latest_version(other))
    bound_to = None if passed_over else elsewhere
    log, asked = await _merged_run(
        content_module, project, bound_to=bound_to, passed_over=passed_over
    )

    offer = await _saving(log, project, content_module).save_offer(log.thread_id)

    assert [item.entry_number for item in offer.candidates] == asked[:2]
    with pytest.raises(DmwError) as refused:
        await _save(content_module, project, log, asked)
    assert refused.value.code is refusal


@pytest.mark.parametrize("plan", ["read from a slot", "a fixed item"])
async def test_a_run_of_a_plans_units_is_refused_without_the_review_that_confirmed_the_plan(
    content_module: ContentModule, plan: str
) -> None:
    """The step runs only a plan a review of its own Run confirmed; the list asks for none."""
    project = ProjectId.generate()
    (item,) = await _added(content_module, project, EDIT)
    selector: JsonValue = {"kind": "item", "version": 1, "item": {"version": item}}
    fixed: JsonValue = {"source": "selector", "selector": selector}
    read: JsonValue = {"source": "input", "input": "plan"}
    units = tool_step(
        "builtin:run_plan_units@1",
        inputs={"plan": fixed if plan == "a fixed item" else read, "workflow": fixed},
        input_slots={} if plan == "a fixed item" else {"plan": ITEM},
    )
    (step,) = await _added(content_module, project, units)
    log = LogBuilder().started(workflow=False)
    ran = _tool_run("run_units", TurnOutcome.COMPLETED)(log, _Pins(person="", tool=step))

    offer = await _saving(log, project, content_module).save_offer(log.thread_id)

    assert [(item.entry_number, item.open_inputs) for item in offer.candidates] == [(ran, ())]
    with pytest.raises(DmwError, match="acts on a person's answer"):
        await _save(content_module, project, log, [ran])
