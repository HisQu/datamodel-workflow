"""Spec: E2 of the workflow design proposal (2 Nov, section 0 and 10.2; WI-6.6, WI-10.2 to
WI-10.7; taken by Johannes on 2 Nov at 19:23). Every review of an agent's work offers Talk
with the agent, also a change-set review and a result decision, and also when tool steps
(consolidate, check) stand between the agent and the review: the talk goes to the agent
turn the reviewed value derives from, through the tool steps' recorded inputs. A person's
saved edits go with the talk. The talk reruns that agent step, so the tool steps after it
run again before the review asks again, and only the renewed request decides; an answer to
the withdrawn one is refused. A review with no agent behind it offers no talk. Through the
real path over a disposable MongoDB with a fake connector; fictional entries only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import ArtifactContent, StepContent
from dmw.content.public.project import ReplaceItem
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.data import ResultKey
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, UserId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads import ReviewAnswer, TalkRequest
from dmw.threads.domain.entries import AnsweredTalk, HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    ChangeSetResult,
    StepOutputPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import TurnKind
from tests.support import admit_any_pins, at
from tests.threads.batch_support import (
    TALK_PROMPT,
    annotate_and_finish,
    settle,
    started_turns,
    talk_step_content,
)
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import (
    TOOL_RUNS,
    Proposal,
    guideline_tool,
    tool_step,
    use,
    workflow,
)
from tests.threads.services.tool_turns.test_tool_turns import _finish, _value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

REQUEST: Final = "Mark the abbot as a person, not as a place."
CONSOLIDATE_TOOL: Final = """// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8c01"
// name = "consolidate_marks"
// description = "Turn fictional marks into a guideline."
// runtime = "node"
// model_use = "none"
//
// [inputs.annotations]
// accepts = ["annotations"]
// required = true
//
// [outputs.guideline]
// kind = "item"
//
// [limits]
// timeout_seconds = 120
// memory_megabytes = 256
// output_megabytes = 64
// ///
import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";
"""


def _guideline(text: str) -> JsonValue:
    return {
        "ref": None,
        "kind": "artifact",
        "content": {
            "kind": "artifact",
            "name": "Fictional guideline",
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": text,
        },
    }


def _review_step(response: JsonValue, inputs: JsonValue) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Review the fictional result",
                "description": "",
                "instructions": "Review the fictional result.",
                "inputs": inputs,
                "response": response,
            },
        }
    )


async def _talk_step(proposal: Proposal) -> str:
    return await proposal.add(talk_step_content(await proposal.add(TALK_PROMPT)))


async def _start(world: World, proposal: Proposal, steps: list[JsonValue]) -> ThreadId:
    pipeline = await proposal.add(workflow(steps))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional review with talk",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    return thread_id


async def _waiting(world: World, thread_id: ThreadId) -> tuple[int, HumanStepRequestedPayload]:
    loaded = await world.threads.runner.load(thread_id)
    waiting = loaded.view.open_human_step
    assert waiting is not None
    (payload,) = (
        entry.payload
        for entry in loaded.path
        if entry.number == waiting.request_entry
        and isinstance(entry.payload, HumanStepRequestedPayload)
    )
    return waiting.request_entry, payload


async def _talk(
    world: World,
    thread_id: ThreadId,
    review_entry: int,
    reviewed: AnnotationSet | ChangeSetResult | None,
    *,
    key: str = "talk",
) -> ThreadEntry:
    return await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key=None,
        step=None,
        input_entries={},
        client_key=key,
        actor=world.host,
        talk=TalkRequest(review_entry=review_entry, request=REQUEST, reviewed=reviewed),
    )


def _reviewed(payload: HumanStepRequestedPayload) -> tuple[int, object]:
    reviewed = payload.reviewed_input()
    assert reviewed is not None
    assert reviewed.from_entry is not None
    return reviewed.from_entry, reviewed.value


def _tool_turn_inputs(loaded: LoadedThread, output_entry: int) -> set[int]:
    """The entries the tool turn that wrote `output_entry` read, as its request recorded."""
    output = next(entry.payload for entry in loaded.path if entry.number == output_entry)
    assert isinstance(output, StepOutputPayload)
    request = next(
        entry.payload
        for entry in loaded.path
        if isinstance(entry.payload, ToolTurnRequestedPayload)
        and entry.payload.turn_id == output.turn_id
    )
    assert isinstance(request, ToolTurnRequestedPayload)
    return {use.input_entry for use in request.versions_used.inputs if use.input_entry is not None}


async def _consolidated_review(
    world: World, socket: FakeConnectorSocket, *, talk: bool = True
) -> ThreadId:
    """The agent marks a place; a tool step consolidates the marks into a guideline and
    proposes it as a change set; the curators' review of that change set waits."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    agent = await proposal.add(annotation_step(prompt, labels.split("@")[0], required=True))
    consolidate_tool = await proposal.add(parse_tool(CONSOLIDATE_TOOL.encode()).content)
    consolidate = await proposal.add(
        tool_step(
            consolidate_tool,
            name="Consolidate the marks",
            inputs={"annotations": {"source": "input", "input": "annotations"}},
            input_slots={"annotations": {"accepts": ["annotations"], "required": True}},
            propose={
                "output": "guideline",
                "as": {"kind": "artifact", "item": "new", "name": "Fictional guideline"},
                "title": "Consolidate the fictional marks",
            },
        )
    )
    response: dict[str, JsonValue] = {"kind": "review_change_set", "input": "change_set"}
    if talk:
        response["talk"] = await _talk_step(proposal)
    review = await proposal.add(
        _review_step(response, {"change_set": {"accepts": ["change_set"], "required": True}})
    )
    thread_id = await _start(
        world,
        proposal,
        [
            use("annotate", agent),
            use(
                "consolidate",
                consolidate,
                {"annotations": {"from_step": "annotate", "part": "result"}},
            ),
            use("review", review, {"change_set": {"from_step": "consolidate", "part": "result"}}),
        ],
    )
    await socket.wait_for("turn.start")
    await annotate_and_finish(world, socket, started_turns(socket)[0], place="Nirgendwo")
    await settle(world, socket)
    await socket.wait_for("turn.start", count=2)
    await _finish(
        socket,
        started_turns(socket)[1],
        {"guideline": _value("item", _guideline("# Guideline\n\nMark every place.\n"))},
    )
    await settle(world, socket)
    return thread_id


async def test_a_change_set_review_after_a_tool_step_talks_with_the_agent_behind_it(
    processes_world: World,
) -> None:
    world = processes_world
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread_id = await _consolidated_review(world, socket)
        review_entry, request = await _waiting(world, thread_id)
        assert "talk" in request.response, "an agent made what the tool step proposed"
        _, shown = _reviewed(request)
        assert isinstance(shown, ChangeSetResult)

        # The curator saves an edit to the change set: module B commits it and checks the
        # new head; the talk sends it to the agent with the request.
        change_set_id = ChangeSetId.parse(shown.change_set_id)
        before = await world.content.project_change_sets.change_set_view(change_set_id)
        (item,) = before.diff.items
        edited = await world.content.project_change_sets.commit_item_edits(
            change_set_id,
            expected_head=GitObjectId.parse(shown.head),
            edits=[
                ReplaceItem(
                    item.item_id,
                    ArtifactContent.model_validate(
                        _guideline("# Guideline\n\nMark every person.\n")["content"]  # type: ignore[index]
                    ),
                )
            ],
            actor=world.host,
            admit_pins=admit_any_pins,
        )
        saved = ChangeSetResult(
            output_kind="change_set",
            change_set_id=shown.change_set_id,
            head=str(edited.diff.head),
        )

        with pytest.raises(DmwError) as stale:
            await _talk(world, thread_id, review_entry, shown, key="stale")
        assert stale.value.code is ErrorCode.CONTENT_VERSION_CONFLICT, (
            "the talk sends the change set as saved, never a head the person no longer sees"
        )

        entry = await _talk(world, thread_id, review_entry, None)
        payload = entry.payload
        assert isinstance(payload, TurnRequestedPayload)
        assert payload.step_key == "annotate", "the talk runs the agent step behind the tool"
        assert payload.supersedes == review_entry
        assert payload.talk is not None
        assert payload.talk.reviewed == saved, "the saved edit is recorded with the talk"
        prompt = payload.input[0].text
        assert "Fictional guideline" in prompt, "the agent is told which item the curator edited"
        assert REQUEST in prompt

        await socket.wait_for("turn.start", count=3)
        await annotate_and_finish(world, socket, started_turns(socket)[2], place="Fabelmann")
        await settle(world, socket)
        await socket.wait_for("turn.start", count=4)
        rerun = started_turns(socket)[3]
        assert at(rerun, "tool") is not None, "the tool step runs again on the agent's revision"
        assert (await world.threads.runner.load(thread_id)).view.open_human_step is None, (
            "the review does not ask before the tool step after the agent ran again"
        )
        await _finish(
            socket,
            rerun,
            {"guideline": _value("item", _guideline("# Guideline\n\nMark every person.\n"))},
        )
        await settle(world, socket)

        renewed_entry, renewed = await _waiting(world, thread_id)
        assert renewed_entry > entry.number
        assert renewed.answered_talk == AnsweredTalk(
            request=REQUEST, answer="Done with the fictional entry."
        )
        loaded = await world.threads.runner.load(thread_id)
        source, renewed_value = _reviewed(renewed)
        assert isinstance(renewed_value, ChangeSetResult)
        talk_outputs = {
            item.number
            for item in loaded.path
            if isinstance(item.payload, StepOutputPayload)
            and item.payload.turn_id == payload.turn_id
        }
        assert _tool_turn_inputs(loaded, source) & talk_outputs, (
            "the renewed review shows what the tool made from the talk's output"
        )

        with pytest.raises(DmwError) as withdrawn:
            await world.threads.conversation.record_human_input(
                thread_id,
                answers_entry=review_entry,
                comment=None,
                choice=None,
                result=None,
                review=ReviewAnswer(
                    decision=ReviewDecisionKind.APPROVE,
                    reviewed_head=GitObjectId.parse(saved.head),
                    comment="",
                ),
                client_key="old-approval",
                actor=world.host,
            )
        assert withdrawn.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION, (
            "only the renewed, checked revision is decided"
        )


async def _waiting_decision(world: World, socket: FakeConnectorSocket) -> ThreadId:
    """The agent marks a place; the result decision, offering a talk, waits for curators."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    agent = await proposal.add(annotation_step(prompt, labels.split("@")[0], required=True))
    accept = await proposal.add(
        _review_step(
            {"kind": "decide_results", "input": "result", "talk": await _talk_step(proposal)},
            {"result": {"accepts": ["annotations", "instance_data", "result"], "required": True}},
        )
    )
    thread_id = await _start(
        world,
        proposal,
        [
            use("annotate", agent),
            use("accept", accept, {"result": {"from_step": "annotate", "part": "result"}}),
        ],
    )
    await socket.wait_for("turn.start")
    await annotate_and_finish(world, socket, started_turns(socket)[0], place="Nirgendwo")
    await settle(world, socket)
    return thread_id


async def test_a_result_decision_offers_talk_and_decides_only_the_renewed_result(
    world: World,
) -> None:
    async with connected(world) as socket:
        thread_id = await _waiting_decision(world, socket)
        review_entry, request = await _waiting(world, thread_id)
        assert "talk" in request.response
        first_source, shown = _reviewed(request)
        assert isinstance(shown, AnnotationSet)
        marks = tuple(mark.model_copy(update={"label": "person"}) for mark in shown.annotations)
        edited = shown.model_copy(update={"annotations": marks})

        entry = await _talk(world, thread_id, review_entry, edited)
        payload = entry.payload
        assert isinstance(payload, TurnRequestedPayload)
        assert payload.step_key == "annotate"
        assert payload.supersedes == review_entry
        assert payload.talk is not None
        assert payload.talk.reviewed == edited, "the person's edit is saved with the talk"
        assert '- added: [head] "Nirgendwo", occurrence 1 → person' in payload.input[0].text

        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place="Fabelmann")
        await settle(world, socket)
        renewed_entry, renewed = await _waiting(world, thread_id)
        assert renewed_entry > entry.number
        renewed_source, renewed_value = _reviewed(renewed)
        assert renewed_source > first_source
        assert isinstance(renewed_value, AnnotationSet)
        assert [mark.quote for mark in renewed_value.annotations] == ["Fabelmann"]

        # A curator of the result answers: only the withdrawn request's state may refuse it.
        curator = UserId.generate()
        world.curation.curators.add(curator)
        with pytest.raises(DmwError) as withdrawn:
            await world.threads.conversation.record_human_input(
                thread_id,
                answers_entry=review_entry,
                comment=None,
                choice="accept",
                result=None,
                client_key="old-accept",
                actor=curator,
            )
        assert withdrawn.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
        assert world.knowledge.decided == {}, "the replaced result is never decided"

        await world.threads.conversation.record_human_input(
            thread_id,
            answers_entry=renewed_entry,
            comment=None,
            choice="accept",
            result=None,
            client_key="renewed-accept",
            actor=curator,
        )
        assert list(world.knowledge.decided) == [str(ResultKey(thread_id, renewed_source, 0))]


async def test_a_talk_waits_for_an_acceptance_under_way_and_is_then_refused(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol round 2: a curator's acceptance that module D is still recording, and a talk sent
    meanwhile. The talk must not withdraw the request under the decision: the acceptance is
    recorded in the Run with the result D decided, and the talk then finds no waiting review."""
    curator = UserId.generate()
    world.curation.curators.add(curator)
    entered, release = asyncio.Event(), asyncio.Event()
    deciding = world.knowledge.decide

    async def paused(*args: object, **kwargs: object) -> object:
        entered.set()
        await release.wait()
        return await deciding(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(world.knowledge, "decide", paused)
    async with connected(world) as socket:
        thread_id = await _waiting_decision(world, socket)
        review_entry, request = await _waiting(world, thread_id)
        source, _ = _reviewed(request)
        accepting = asyncio.create_task(
            world.threads.conversation.record_human_input(
                thread_id,
                answers_entry=review_entry,
                comment=None,
                choice="accept",
                result=None,
                client_key="accept",
                actor=curator,
            )
        )
        await asyncio.wait_for(entered.wait(), 5)
        talking = asyncio.create_task(_talk(world, thread_id, review_entry, None))
        release.set()
        answer = await accepting
        with pytest.raises(DmwError) as refused:
            await talking
        assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
        assert isinstance(answer.payload, HumanInputPayload)
        assert answer.payload.answers_entry == review_entry
        assert list(world.knowledge.decided) == [str(ResultKey(thread_id, source, 0))]


async def test_a_change_set_no_agent_made_offers_no_talk(processes_world: World) -> None:
    """The guideline tool alone proposes the change set: there is no agent session to talk
    with, and none is made up (design proposal 3.5)."""
    world = processes_world
    proposal = Proposal(world)
    render = await proposal.add(
        tool_step(
            await proposal.add(guideline_tool()),
            propose={
                "output": "guideline",
                "as": {"kind": "artifact", "item": "new", "name": "Fictional guideline"},
                "title": "Render the fictional guideline",
            },
        )
    )
    review = await proposal.add(
        _review_step(
            {
                "kind": "review_change_set",
                "input": "change_set",
                "talk": await _talk_step(proposal),
            },
            {"change_set": {"accepts": ["change_set"], "required": True}},
        )
    )
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread_id = await _start(
            world,
            proposal,
            [
                use("render", render),
                use("review", review, {"change_set": {"from_step": "render", "part": "result"}}),
            ],
        )
        await socket.wait_for("turn.start")
        await _finish(
            socket,
            started_turns(socket)[0],
            {"guideline": _value("item", _guideline("# Guideline\n\nMark every place.\n"))},
        )
        await settle(world, socket)
        review_entry, request = await _waiting(world, thread_id)
        assert "talk" not in request.response
        with pytest.raises(DmwError) as refused:
            await _talk(world, thread_id, review_entry, None)
        assert refused.value.code is ErrorCode.INVALID_VALUE
