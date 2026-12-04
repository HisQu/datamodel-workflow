"""Spec: E2 of the workflow design proposal (2 Nov, section 0 and 10.2; WI-6.6, WI-10.2 to
WI-10.7; taken by Johannes on 2 Nov at 19:23), for result decisions ("Accept the knowledge
data"). The decision offers Talk with the agent that made the result; the person's edited
result goes with the talk. The talk reruns the agent step and withdraws the decision's
request: that request is never decided, also not by a late answer or an acceptance under way
while the talk is sent; the renewed request decides the new result only. A correction asked
in the Run's chat reaches the same talk (25 Nov). Through the real path over a disposable
MongoDB with a fake connector; fictional entries only."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.data import ResultKey
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import AgentSessionKey, UserId
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.path_corrections import AskedCorrection
from dmw.threads.domain.runner import RequestAgentTurn
from dmw.threads.domain.turn_entries import AnnotationSet, TurnRequestedPayload
from dmw.threads.protocol.turns import AgentSetupKind, TurnKind, TurnTools
from dmw.threads.services.mcp_calls.mcp_tool_calls import ToolCallRecord
from dmw.threads.services.turns.talk_plans import due_talk
from tests.support import at
from tests.threads.batch_support import annotate_and_finish, finish, settle, started_turns
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use
from tests.threads.services.mcp_calls.run_tool_support import reached, tool_context
from tests.threads.services.thread_actions.review_talk_support import (
    REQUEST,
    review_step,
    reviewed_of,
    start_run,
    talk,
    talk_step,
    waiting_request,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.settings import ThreadSettings
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

LOCK_WAIT: Final = 10.0
"""Seconds a test waits for work that takes the Thread's lock, so a deadlock fails fast."""


async def _waiting_decision(
    world: World, socket: FakeConnectorSocket, settings: ThreadSettings | None = None
) -> ThreadId:
    """The agent marks a place; the result decision, offering a talk, waits for curators."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    agent = await proposal.add(annotation_step(prompt, labels.split("@")[0], required=True))
    accept = await proposal.add(
        review_step(
            {"kind": "decide_results", "input": "result", "talk": await talk_step(proposal)},
            {"result": {"accepts": ["annotations", "instance_data", "result"], "required": True}},
        )
    )
    thread_id = await start_run(
        world,
        proposal,
        [
            use("annotate", agent),
            use("accept", accept, {"result": {"from_step": "annotate", "part": "result"}}),
        ],
        settings,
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
        review_entry, request = await waiting_request(world, thread_id)
        assert "talk" in request.response
        first_source, shown = reviewed_of(request)
        assert isinstance(shown, AnnotationSet)
        marks = tuple(mark.model_copy(update={"label": "person"}) for mark in shown.annotations)
        edited = shown.model_copy(update={"annotations": marks})

        entry = await talk(world, thread_id, review_entry, edited)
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
        renewed_entry, renewed = await waiting_request(world, thread_id)
        assert renewed_entry > entry.number
        renewed_source, renewed_value = reviewed_of(renewed)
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


CORRECTION: Final = "Nirgendwo ist kein Ort, sondern Fabelmann, eine Person."
CORRECT_TOOL: Final = "correct_reviewed_result"
QUESTION: Final = "Woher stammt die Ortsangabe?"


async def _reply_to(
    world: World, socket: FakeConnectorSocket, thread_id: ThreadId, text: str = CORRECTION
) -> tuple[int, dict[str, object], TurnRequestedPayload]:
    """The host asks in the chat while the decision waits: their message's entry number, and
    the reply's start and request."""
    message = await world.threads.conversation.append_message(
        thread_id, text=text, mentions=(), client_key="ask", actor=world.host
    )
    await socket.wait_for("turn.start", count=2)
    start = started_turns(socket)[1]
    loaded = await world.threads.runner.load(thread_id)
    (reply,) = (
        entry.payload
        for entry in loaded.path
        if isinstance(entry.payload, TurnRequestedPayload)
        and entry.payload.turn_id == str(start["turn_id"])
    )
    return message.number, start, reply


async def _hand_on(
    world: World, thread_id: ThreadId, start: dict[str, object], arguments: dict[str, JsonValue]
) -> None:
    """The reply's LLM calls the hand-over with `arguments`; a call the tool takes is recorded."""
    session = AgentSessionKey.parse(str(at(start, "agent_session", "key")))
    tool = MCP_TOOLS[CORRECT_TOOL]
    context = await tool_context(world, await world.threads.runner.load(thread_id), session)
    result = await tool.call(context, arguments)
    await world.threads.tool_support.record_tool_call(
        context.active,
        ToolCallRecord(
            tool=tool.name,
            arguments=result.recorded_arguments,
            outcome="ok",
            result_summary=result.result_summary,
            references_read=(),
            started_at="2026-11-25T14:16:00.000+00:00",
            duration_milliseconds=1,
        ),
    )


async def test_a_correction_asked_in_the_chat_reaches_a_new_reviewed_result(
    world: World,
) -> None:
    """Spec: Johannes, 25 Nov 14:16 ("why is that not possible for the agent by default"), on
    F105: a person asks in the Run's chat to correct the result a waiting decision shows; the
    reply hands it on, and the agent that made the result submits a corrected one, decided
    anew, as Talk with the agent gives it."""
    no_tools = TurnTools(dmw=[], skill_servers=[], agent_skills=[])
    by_default = world.settings().model_copy(update={"reply_tools": no_tools})
    async with connected(world) as socket:
        thread_id = await _waiting_decision(world, socket, by_default)
        review_entry, _ = await waiting_request(world, thread_id)
        message, start, reply = await _reply_to(world, socket, thread_id)
        assert CORRECT_TOOL in reply.tools.dmw, "a reply with no tools of its own may hand it on"

        socket.push("turn.accepted", {"turn_id": start["turn_id"], "attempt": 1})
        await reached(world, start)
        await _hand_on(world, thread_id, start, {"messages": [message]})
        await finish(socket, str(start["turn_id"]))

        await socket.wait_for("turn.start", count=3)
        loaded = await world.threads.runner.load(thread_id)
        talk_turn = loaded.path[-1].payload
        assert isinstance(talk_turn, TurnRequestedPayload)
        assert talk_turn.step_key == "annotate", "the agent that made the result runs again"
        assert talk_turn.talk is not None
        assert talk_turn.talk.request == CORRECTION, "with the person's own words"
        assert talk_turn.supersedes == review_entry

        await annotate_and_finish(world, socket, started_turns(socket)[2], place="Fabelmann")
        await settle(world, socket)
        renewed_entry, renewed = await waiting_request(world, thread_id)
        assert renewed_entry > review_entry
        _, renewed_value = reviewed_of(renewed)
        assert isinstance(renewed_value, AnnotationSet)
        assert [mark.quote for mark in renewed_value.annotations] == ["Fabelmann"]
        assert renewed.answered_talk is not None
        assert renewed.answered_talk.request == CORRECTION


async def test_a_question_in_the_chat_gets_an_answer_and_the_decision_keeps_waiting(
    world: World,
) -> None:
    """Spec: the same word; a reply that only answers hands nothing on: no step runs again,
    and the same decision still waits on the same result."""
    async with connected(world) as socket:
        thread_id = await _waiting_decision(world, socket)
        review_entry, request = await waiting_request(world, thread_id)
        _, start, _ = await _reply_to(world, socket, thread_id)
        await finish(socket, str(start["turn_id"]))
        await settle(world, socket)

        assert len(started_turns(socket)) == 2, "no talk runs after a plain answer"
        waiting_entry, waiting = await waiting_request(world, thread_id)
        assert waiting_entry == review_entry
        assert reviewed_of(waiting) == reviewed_of(request)


async def test_a_call_after_a_plain_question_naming_no_message_of_its_asker_hands_nothing_on(
    world: World,
) -> None:
    """Spec: the Sol review of 25 Nov (P2), on the same word: the hand-over names the person's
    own messages, covered by the reply and newer than the review, that ask for the correction.
    A reply's LLM that calls it after a plain question with none of them, an empty list or an
    entry that is no such message, is refused: no talk runs, and the same decision waits."""
    async with connected(world) as socket:
        thread_id = await _waiting_decision(world, socket)
        review_entry, _ = await waiting_request(world, thread_id)
        _, start, _ = await _reply_to(world, socket, thread_id, QUESTION)
        socket.push("turn.accepted", {"turn_id": start["turn_id"], "attempt": 1})
        await reached(world, start)
        refused_calls: list[dict[str, JsonValue]] = [
            {},
            {"messages": []},
            {"messages": [review_entry]},
        ]
        for arguments in refused_calls:
            with pytest.raises((DmwError, ValidationError)):
                await _hand_on(world, thread_id, start, arguments)
        await finish(socket, str(start["turn_id"]))
        await settle(world, socket)

        assert len(started_turns(socket)) == 2, "no talk runs after the refused calls"
        waiting_entry, _ = await waiting_request(world, thread_id)
        assert waiting_entry == review_entry


async def test_a_handed_on_correction_is_its_requesters_own_talk_on_the_run_as_it_is_now(
    world: World,
) -> None:
    """Spec: the Sol review of 25 Nov (P2): a correction's talk is its requester's own, so it
    needs what their own talk needs on the Run when it is scheduled, whoever hosts it since
    the reply: someone the host's connector does not run turns for gets none; the host does."""
    async with connected(world) as socket:
        thread_id = await _waiting_decision(world, socket)
        review_entry, _ = await waiting_request(world, thread_id)
        loaded = await world.threads.runner.load(thread_id)
        someone = UserId.generate()
        asked = AskedCorrection(
            reply_entry=loaded.view.last_number,
            review_entry=review_entry,
            requested_by=str(someone),
            request=CORRECTION,
        )
        decision = RequestAgentTurn(
            turn_kind=TurnKind.STEP,
            step_key=None,
            covers=(),
            candidate="correction",
            requested_by=someone,
            correction=asked,
        )
        with pytest.raises(DmwError) as refused:
            await due_talk(world.content, loaded, decision, serves_participants=False)
        assert refused.value.code is ErrorCode.PERMISSION_DENIED

        own = replace(asked, requested_by=str(world.host))
        hosts = replace(decision, requested_by=world.host, correction=own)
        plan, step_key = await due_talk(world.content, loaded, hosts, serves_participants=False)
        assert step_key == "annotate"
        assert plan is not None


@pytest.mark.parametrize("setup", [AgentSetupKind.EXTEND, AgentSetupKind.DMW_ONLY])
async def test_trying_a_failed_talk_again_talks_again(world: World, setup: AgentSetupKind) -> None:
    """Spec: the orchestrator's web audit of 25 Nov (item B), on F105: Try again on the step
    whose talk failed, and "Try with DMW only" on it, send the person's request again, never
    the step's own prompt alone; DMW only runs it with DMW's setup."""
    async with connected(world) as socket:
        thread_id = await _waiting_decision(world, socket)
        review_entry, _ = await waiting_request(world, thread_id)
        await talk(world, thread_id, review_entry, None)
        await socket.wait_for("turn.start", count=2)
        await finish(socket, str(started_turns(socket)[1]["turn_id"]), outcome="failed")
        await settle(world, socket)

        again = await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="annotate",
            step=None,
            input_entries={},
            client_key="try-again",
            actor=world.host,
            agent_setup=setup,
        )
        payload = again.payload
        assert isinstance(payload, TurnRequestedPayload)
        assert payload.talk is not None, "the correction is not dropped"
        assert payload.talk.request == REQUEST
        assert payload.agent_setup is setup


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
        review_entry, request = await waiting_request(world, thread_id)
        source, _ = reviewed_of(request)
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
        talking = asyncio.create_task(talk(world, thread_id, review_entry, None))
        # Sol round 3 (N1): let the talk run as far as it can before the decision ends.
        # Without the Thread's lock on the answer it finishes here and withdraws the request
        # under the decision; with it, it waits for the answer.
        await asyncio.wait({talking}, timeout=1)
        release.set()
        answer = await asyncio.wait_for(accepting, LOCK_WAIT)
        with pytest.raises(DmwError) as refused:
            await asyncio.wait_for(talking, LOCK_WAIT)
        assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
        assert isinstance(answer.payload, HumanInputPayload)
        assert answer.payload.answers_entry == review_entry
        assert list(world.knowledge.decided) == [str(ResultKey(thread_id, source, 0))]
