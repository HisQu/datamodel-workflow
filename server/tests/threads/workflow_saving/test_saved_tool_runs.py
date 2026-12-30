"""Spec: reviews.md R-8, on what the runner wrote: a tool step that read a person's comment and
choice, carried into it by a switch (F126), is saved wired to exactly those two parts, also once
the Run follows another Workflow; a person step that read the tool's output is wired to it by its
own name. A Run of a Workflow that keeps the values of two runs of a tool step gives each its own
(PRV-198). Over a disposable MongoDB and a fake connector. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import StepContent, StepStart, StepUse, ValueKind
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind, WorkflowPick
from dmw.threads.services.thread_actions.workflow_switches import OutputChoice
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.process.test_saved_kept_defaults import SCALES
from tests.support import at
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.services.thread_actions.test_workflow_switches import _exposed, _human_step
from tests.threads.tool_run_support import finish_run, input_value, request_of

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

WEIGH: Final = (
    TOOL_FILE.replace("expand_abbreviations", "weigh_a_remark")
    .replace(
        '// [inputs.units]\n// accepts = ["text_units"]\n// required = true',
        '// [inputs.said]\n// accepts = ["text"]\n// required = true\n//\n'
        '// [inputs.chosen]\n// accepts = ["choice"]\n// required = true',
    )
    .replace('// [outputs.expanded]\n// kind = "text_units"', '// [outputs.note]\n// kind = "text"')
)


async def _decided(world: World, thread_id: ThreadId, comment: str, choice: str | None) -> int:
    """The person step that waits, answered."""
    waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
    assert waiting is not None
    answer = await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=waiting.request_entry,
        comment=comment,
        choice=choice,
        result=None,
        client_key=f"answer-{waiting.step_key}",
        actor=world.host,
    )
    return answer.number


async def _switch(world: World, thread_id: ThreadId, to: str, **carried: OutputChoice) -> None:
    await world.threads.switches.switch(
        thread_id,
        workflow=VersionRef.parse(to),
        carried={f"weigh.{slot}": choice for slot, choice in carried.items()},
        values={},
        expected_last_entry=(await world.threads.runner.load(thread_id)).view.last_number,
        actor=world.host,
    )


async def test_a_tool_step_is_wired_to_the_comment_and_the_choice_a_switch_carried_into_it(
    processes_world: World,
) -> None:
    """Both read the one answer. The Workflow followed at the end has a step of the same key that
    reads neither, so only the path before the request tells the parts."""
    world, proposal = processes_world, Proposal(processes_world)
    deciding = _human_step("Decide", {}).model_dump(mode="json")
    options: JsonValue = [{"key": "keep", "label": "Keep"}, {"key": "drop", "label": "Drop"}]
    deciding["definition"]["response"] = {"kind": "choice", "options": options}
    decide = await proposal.add(StepContent.model_validate(deciding))
    tool = await proposal.add(parse_tool(WEIGH.encode()).content)
    weigh = await proposal.add(
        tool_step(
            tool,
            name="Weigh the remark",
            inputs={
                "said": {"source": "input", "input": "remark"},
                "chosen": {"source": "input", "input": "verdict"},
            },
            input_slots={
                "remark": {"accepts": ["text"], "required": True},
                "verdict": {"accepts": ["choice"], "required": True},
            },
        )
    )
    read = await proposal.add(
        _human_step("Read the note", {"note": {"accepts": ["text"], "required": True}})
    )
    first = await proposal.add(workflow([use("decide", decide)]))
    second = await proposal.add(
        workflow(
            [
                use("weigh", weigh, start="on_request"),
                use("read", read, {"note": {"from_step": "weigh", "part": "note"}}),
            ]
        ).model_copy(
            update={
                "name": "Weigh a remark",
                "declared_inputs": (
                    _exposed("remark", ValueKind.TEXT, "weigh.remark"),
                    _exposed("verdict", ValueKind.CHOICE, "weigh.verdict"),
                ),
            }
        )
    )
    last = await proposal.add(
        workflow([use("weigh", decide)]).model_copy(update={"name": "Decide again"})
    )
    version = await proposal.merge()
    run = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional remark",
        workflow=VersionRef.parse(first),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = run.thread.thread_id
    answer = await _decided(world, thread_id, "The harbour is Valdoria's.", "keep")
    said, chosen = OutputChoice(answer, "comment"), OutputChoice(answer, "choice")
    await _switch(world, thread_id, second, remark=said, verdict=chosen)
    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="weigh",
            step=None,
            input_entries={},
            client_key="weigh",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        given = (input_value(start, "said"), input_value(start, "chosen"))
        assert given == ("The harbour is Valdoria's.", "keep")
        await finish_run(socket, start, {"note": "Weighed."})
    await _decided(world, thread_id, "Read.", None)
    await _switch(world, thread_id, last)

    offer = await world.threads.workflow_saving.save_offer(thread_id)
    saved = await world.threads.workflow_saving.save_as_workflow(
        thread_id,
        saved_at=offer.saved_at,
        picks=[WorkflowPick(i.entry_number, None, StepStart.ON_REQUEST) for i in offer.candidates],
        name="Decide, weigh and read",
        description="",
        actor=world.host,
    )

    (made,) = (i for i in saved.change_set.diff.items if i.kind is ProjectItemKind.WORKFLOW)
    assert made.new is not None
    stored = await world.content.process_items.open_workflow(made.new)
    assert [
        (step.key, step.step, {k: (w.from_step, w.part) for k, w in step.input_bindings.items()})
        for step in stored.steps
        if isinstance(step, StepUse)
    ] == [
        ("decide", decide, {}),
        ("weigh", weigh, {"remark": ("decide", "comment"), "verdict": ("decide", "choice")}),
        ("read", read, {"note": ("weigh", "note")}),
    ]
    asked, ran, _ = (item.entry_number for item in offer.candidates)
    listed = [
        (item.tool, [(i.planned.declaration.name, i.filled_by) for i in item.open_inputs])
        for item in offer.candidates
    ]
    assert listed == [
        (False, []),
        (True, [("remark", asked), ("verdict", asked)]),
        (False, [("note", ran)]),
    ]


async def test_two_runs_of_a_tool_step_start_again_each_with_the_value_kept_for_it(
    processes_world: World,
) -> None:
    """`false` and 0 reach the tool as they were given. A value given anew replaces the kept one."""
    world, proposal = processes_world, Proposal(processes_world)
    tool = await proposal.add(parse_tool(SCALES.encode()).content)
    step = await proposal.add(
        tool_step(
            tool,
            name="Weigh the remark",
            inputs={"said": {"source": "input", "input": "remark"}},
            input_slots={"remark": {"accepts": ["text"], "required": True}},
        )
    )
    keys = ("weigh", "weigh_again")
    asked = tuple(_exposed(f"{key}_remark", ValueKind.TEXT, f"{key}.remark") for key in keys)
    weighing = workflow([use(key, step, start="on_request") for key in keys])
    made = await proposal.add(weighing.model_copy(update={"declared_inputs": asked}))
    version = str(await proposal.merge())

    async def weighed(*given: dict[str, JsonValue]) -> tuple[ThreadId, list[object]]:
        """A Run of `made`, each of its steps run with `given`: what the tool was asked."""
        run = await world.threads.starts.start(
            project_id=world.project_id,
            title="A fictional weighing",
            workflow=VersionRef.parse(made),
            bindings=world.bindings.model_copy(update={"content_version": version}),
            settings=world.settings(),
            actor=world.host,
            client_key=version,
        )
        thread_id, requests = run.thread.thread_id, list[object]()
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        for key, values in zip(keys, given, strict=True):
            count = len(socket.of_type("turn.start")) + 1
            await world.threads.conversation.request_turn(
                thread_id,
                turn_kind=TurnKind.STEP,
                step_key=key,
                step=None,
                input_entries={},
                input_values=values,
                client_key=key,
                actor=world.host,
            )
            await socket.wait_for("turn.start", count)
            start = at(socket.of_type("turn.start")[-1], "payload")
            settings = [at(request_of(start), "parameters", name) for name in ("strict", "limit")]
            requests.append((input_value(start, "said"), *map(repr, settings)))
            await finish_run(socket, start, {"note": "Weighed."})
        return thread_id, requests

    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread_id, _ = await weighed(
            {"remark": "The first", "limit": 0}, {"remark": "The second", "strict": False}
        )
        offer = await world.threads.workflow_saving.save_offer(thread_id)
        saved = await world.threads.workflow_saving.save_as_workflow(
            thread_id,
            saved_at=offer.saved_at,
            picks=[
                WorkflowPick(item.entry_number, None, StepStart.ON_REQUEST, ("remark", changed))
                for item, changed in zip(offer.candidates, ("limit", "strict"), strict=True)
            ],
            name="Weigh twice",
            description="",
            actor=world.host,
        )
        change = saved.change_set
        (made,) = (str(item.new) for item in change.diff.items)
        await world.content.change_sets.merge_change_set(
            change.record.change_set_id,
            reviewed_head=change.diff.head,
            actor=world.host,
            reason="Kept.",
        )
        version = str(await world.content.project_content.latest_version(world.project_id))
        _, requests = await weighed({}, {"remark": "The third"})

    assert requests == [("The first", "True", "0"), ("The third", "False", "5")]
