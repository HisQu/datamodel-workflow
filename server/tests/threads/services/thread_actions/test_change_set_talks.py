"""Spec: E2 of the workflow design proposal (2 Nov, section 0 and 10.2; WI-6.6, WI-10.2 to
WI-10.7; taken by Johannes on 2 Nov at 19:23), for change-set reviews. The review offers Talk
with the agent also when a tool step (consolidate) stands between the agent and the review:
the talk goes to the agent turn the change set derives from, through the tool turn's
recorded inputs. The curator's saved edits, module B's commits, go with it, and an older
head is refused. The talk reruns that agent step, so the tool step runs again before the
review asks again, and only the renewed request decides. A change set no agent made offers
no talk. Through the real path over a disposable MongoDB with a fake connector; fictional
entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import ReplaceItem
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import GitObjectId
from dmw.threads import ReviewAnswer
from dmw.threads.domain.entries import AnsweredTalk
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    ChangeSetResult,
    StepOutputPayload,
    TurnRequestedPayload,
)
from tests.support import admit_any_pins, at
from tests.threads.batch_support import annotate_and_finish, settle, started_turns
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, guideline_tool, tool_step, use
from tests.threads.services.thread_actions.review_talk_support import (
    REQUEST,
    review_step,
    reviewed_of,
    start_run,
    talk,
    talk_step,
    waiting_request,
)
from tests.threads.services.tool_turns.test_tool_turns import _finish, _value

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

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
CHANGE_SET_INPUT: Final[JsonValue] = {"change_set": {"accepts": ["change_set"], "required": True}}


def _artifact(text: str) -> dict[str, JsonValue]:
    return {
        "kind": "artifact",
        "name": "Fictional guideline",
        "media_type": "text/markdown",
        "schema": "markdown",
        "derived_from": [],
        "content": text,
    }


def _guideline(text: str) -> JsonValue:
    """The tool's `item` output: the guideline artifact, not stored yet."""
    return {"ref": None, "kind": "artifact", "content": _artifact(text)}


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


async def _consolidated_review(world: World, socket: FakeConnectorSocket) -> ThreadId:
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
    response: JsonValue = {
        "kind": "review_change_set",
        "input": "change_set",
        "talk": await talk_step(proposal),
    }
    review = await proposal.add(review_step(response, CHANGE_SET_INPUT))
    thread_id = await start_run(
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
        review_entry, request = await waiting_request(world, thread_id)
        assert "talk" in request.response, "an agent made what the tool step proposed"
        _, shown = reviewed_of(request)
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
                        _artifact("# Guideline\n\nMark every person.\n")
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
            await talk(world, thread_id, review_entry, shown, key="stale")
        assert stale.value.code is ErrorCode.CONTENT_VERSION_CONFLICT, (
            "the talk sends the change set as saved, never a head the person no longer sees"
        )

        entry = await talk(world, thread_id, review_entry, None)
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

        renewed_entry, renewed = await waiting_request(world, thread_id)
        assert renewed_entry > entry.number
        assert renewed.answered_talk == AnsweredTalk(
            request=REQUEST, answer="Done with the fictional entry."
        )
        loaded = await world.threads.runner.load(thread_id)
        source, renewed_value = reviewed_of(renewed)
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
    response: JsonValue = {
        "kind": "review_change_set",
        "input": "change_set",
        "talk": await talk_step(proposal),
    }
    review = await proposal.add(review_step(response, CHANGE_SET_INPUT))
    async with connected(world, features=[TOOL_RUNS]) as socket:
        thread_id = await start_run(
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
        review_entry, request = await waiting_request(world, thread_id)
        assert "talk" not in request.response
        with pytest.raises(DmwError) as refused:
            await talk(world, thread_id, review_entry, None)
        assert refused.value.code is ErrorCode.INVALID_VALUE
