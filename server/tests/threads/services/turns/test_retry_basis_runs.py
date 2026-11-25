"""Spec: Try again keeps the failed attempt's values (the retry-basis package contract R-1 to
R-5, the orchestrator's brief of 25 Nov for #230/#231; built provisionally, awaiting
acceptance). A person runs a step by hand with a value, it fails, and they reload, so the
browser's draft is gone: the step's plan shows the value it ran with, and Try again sends it
to the agent or the tool again, a tool's slot by its own name (R2-03). A value typed since,
or an entry picked since, wins (R2-04). A picked item stays its reference in the plan (R2-07).
Asserted on the turns the server records and sends. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.kernel.refs import VersionRef
from dmw.threads import TurnKind
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import TurnFinishedPayload, TurnRequestedPayload
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.support import at, each
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, tool_step, use, workflow
from tests.threads.services.turns.test_step_input_values_runs import _started
from tests.threads.tool_run_support import request_of, run_finished

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.project import ItemContent
    from dmw.kernel.ids import ThreadId
    from tests.threads.connector_socket import FakeConnectorSocket
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

START: Final = "Fictional note from the start."
RAN_WITH: Final = "Fictional note the failed attempt ran with."
GIVEN_SINCE: Final = "Fictional note typed for the retry."
PASSAGE_START: Final = "Fictional passage from the start."
PASSAGE_RAN_WITH: Final = "Fictional passage the failed run read."


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _run(
    world: World,
    thread_id: ThreadId,
    key: str,
    *,
    values: dict[str, JsonValue] | None = None,
    entries: dict[str, int] | None = None,
) -> None:
    """The host runs the `comment` step by hand, as Run and Try again do."""
    await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key="comment",
        step=None,
        input_entries=entries or {},
        input_values=values,
        client_key=key,
        actor=world.host,
    )


async def _agent_ends(socket: FakeConnectorSocket, number: int, outcome: str) -> None:
    """The `number`th agent turn sent ends with `outcome`; then the server's ack."""
    await socket.wait_for("turn.start", count=number)
    turn_id = str(at(socket.of_type("turn.start")[number - 1], "payload", "turn_id"))
    message_id = socket.push("turn.finished", finished_payload(turn_id, outcome=outcome))
    await socket.wait_for("turn.finished.ack", in_reply_to=message_id)


async def _agent_requests(world: World, thread_id: ThreadId) -> list[TurnRequestedPayload]:
    path = (await world.threads.runner.load(thread_id)).path
    return [entry.payload for entry in path if isinstance(entry.payload, TurnRequestedPayload)]


async def test_an_agent_steps_try_again_after_a_reload_runs_with_its_attempts_value(
    world: World,
) -> None:
    loaded, _ = await _started(world, {"comment.note": START})
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _run(world, thread_id, "run", values={"note": RAN_WITH})
        await _agent_ends(socket, 1, "failed")

        # A reload reads the Run afresh; the browser's draft is gone.
        (planned,) = await world.threads.reads.step_plans(thread_id)
        assert planned.plan.inputs[0].value == RAN_WITH
        await _run(world, thread_id, "try-again")
        await socket.wait_for("turn.start", count=2)
        prompt = str(each(at(socket.of_type("turn.start")[1], "payload"), "input"))
        assert RAN_WITH in prompt
        assert START not in prompt
        await _agent_ends(socket, 2, "failed")

        await _run(world, thread_id, "given-since", values={"note": GIVEN_SINCE})
        await socket.wait_for("turn.start", count=3)

    assert [request.input_values for request in await _agent_requests(world, thread_id)] == [
        {"note": RAN_WITH},
        {"note": RAN_WITH},
        {"note": GIVEN_SINCE},
    ]


async def test_an_entry_picked_for_the_retry_wins_over_the_attempts_value(world: World) -> None:
    """R2-04: the failed attempt typed the note; the retry picks an earlier answer for it."""
    loaded, _ = await _started(world)
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _run(world, thread_id, "first", values={"note": START})
        await _agent_ends(socket, 1, "completed")
        await _run(world, thread_id, "failing", values={"note": RAN_WITH})
        await _agent_ends(socket, 2, "failed")
        path = (await world.threads.runner.load(thread_id)).path
        answer = next(
            entry.number for entry in path if isinstance(entry.payload, TurnFinishedPayload)
        )

        await _run(world, thread_id, "picked", entries={"note": answer})
        await socket.wait_for("turn.start", count=3)
        prompt = str(each(at(socket.of_type("turn.start")[2], "payload"), "input"))
        assert "Done with the fictional entry." in prompt
        assert RAN_WITH not in prompt

    retry = (await _agent_requests(world, thread_id))[-1]
    assert "note" not in retry.input_values
    assert retry.versions_used.input_entries == (answer,)


async def test_a_picked_item_stays_picked_in_the_retrys_plan(world: World) -> None:
    """R-5, R2-07: the plan shows the item's reference, so the control keeps it picked; the
    retry reads the item again."""
    loaded, artifact = await _started(world, accepts=("item",))
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _run(world, thread_id, "run", values={"note": artifact})
        await _agent_ends(socket, 1, "failed")

        (planned,) = await world.threads.reads.step_plans(thread_id)
        assert planned.plan.inputs[0].value == artifact
        await _run(world, thread_id, "try-again")
        await socket.wait_for("turn.start", count=2)

    item = (await _agent_requests(world, thread_id))[-1].input_values["note"]
    assert isinstance(item, dict)
    assert item["ref"] == artifact


def _text_tool() -> ItemContent:
    """The fictional expand tool, reading plain text as its `units` input."""
    return parse_tool(
        TOOL_FILE.replace('accepts = ["text_units"]', 'accepts = ["text"]').encode()
    ).content


async def test_a_tool_steps_try_again_keeps_its_parameter_and_its_slots_value(
    world: World,
) -> None:
    """R2-03: the tool input `units` reads the step's slot `passage`; the run gave the slot
    and the parameter values. After a reload, Try again sends both again."""
    proposal = Proposal(world)
    tool = await proposal.add(_text_tool())
    step = await proposal.add(
        tool_step(
            tool,
            inputs={"units": {"source": "input", "input": "passage"}},
            # Optional, so no wire must fill it (W-7); the run gives its value.
            input_slots={"passage": {"accepts": ["text"], "required": False}},
        )
    )
    pipeline = await proposal.add(workflow([use("expand", step, start="on_request")]))
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Expand a fictional passage",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(await proposal.merge())}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
        input_values={"expand.passage": PASSAGE_START},
    )
    thread_id = loaded.thread.thread_id
    ran_with: dict[str, JsonValue] = {"passage": PASSAGE_RAN_WITH, "case_sensitive": True}

    async with connected(world, features=[TOOL_RUNS]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="expand",
            step=None,
            input_entries={},
            input_values=ran_with,
            client_key="run",
            actor=world.host,
        )
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        finished = run_finished(start, {}, outcome="failed", problem=_tool_problem(start))
        socket.push("turn.accepted", {"turn_id": finished["turn_id"], "attempt": 1})
        message_id = socket.push("turn.finished", finished)
        await socket.wait_for("turn.finished.ack", in_reply_to=message_id)

        (planned,) = await world.threads.reads.step_plans(thread_id)
        assert {item.declaration.name: item.value for item in planned.plan.inputs} == ran_with
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="expand",
            step=None,
            input_entries={},
            client_key="try-again",
            actor=world.host,
        )
        await socket.wait_for("turn.start", count=2)
        request = request_of(at(socket.of_type("turn.start")[1], "payload"))
        assert at(request, "parameters") == {"case_sensitive": True}
        assert at(request, "inputs", "units", "value") == PASSAGE_RAN_WITH

    path = (await world.threads.runner.load(thread_id)).path
    retry = [e.payload for e in path if isinstance(e.payload, ToolTurnRequestedPayload)][-1]
    assert retry.run.inputs["units"].value == PASSAGE_RAN_WITH


def _tool_problem(start: object) -> JsonValue:
    """A tool problem as a connector whose setup went wrong reports it."""
    turn_id = str(at(start, "turn_id"))
    return {
        "type": "urn:dmw:error:tool_environment_failed",
        "title": "Tool environment failed",
        "status": 502,
        "detail": "The fictional environment could not be prepared.",
        "instance": f"urn:dmw:connector-message:{turn_id}",
        "code": "tool_environment_failed",
        "request_id": turn_id,
        "details": {},
    }
