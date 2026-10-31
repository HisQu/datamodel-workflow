"""Spec: WD-1+3 VA-05 and D-2 (Johannes, 30 and 31 Oct): an agent step's own agent instructions
reach the agent as a block of their own in that step's turn, never as the session's system
message, so a later step in the same session doesn't inherit them. A talk, a run of the
reviewed step, sends them again where its session opens fresh. The turn records the pin it
sent. A connector that hasn't agreed `step_instructions/1` is sent no such turn: it fails
before any contact. The server's own host (server keys) announces the feature, so it is sent
them (S2-D1). Through the real path over a disposable MongoDB with a fake connector;
fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import AgentStepDefinition, PromptContent, SessionMode
from dmw.kernel.refs import VersionRef
from dmw.threads import TalkRequest
from dmw.threads.domain.turn_entries import TurnFinishedPayload, TurnRequestedPayload
from dmw.threads.protocol.connector_messages import AGENT_SESSION_EVICTION_FEATURE
from dmw.threads.protocol.turns import (
    STEP_INSTRUCTIONS_FEATURE,
    AgentSessionMode,
    InputPurpose,
    TurnKind,
)
from tests.support import at
from tests.threads.batch_support import (
    REVIEW_OUTPUT_STEP,
    TALK_PROMPT,
    annotate_and_finish,
    offering_talk,
    settle,
    started_turns,
    talk_step_content,
    turn_requests,
)
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected, server_host_features
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

RUN: Final = PromptContent(kind="prompt", name="Short answers", text="Answer in short sentences.")
"""The Run's agent instructions."""
PLACE: Final = "Nirgendwo"
"""The place the world's subject document names, which the fake agent marks."""
CAREFUL: Final = PromptContent(
    kind="prompt",
    name="Careful marking",
    text="Mark only the place names you are sure of. Leave the others unmarked.",
)


async def test_a_steps_own_instructions_go_in_its_turn_and_a_later_step_gets_none(
    world: World,
) -> None:
    loaded, careful = await _started(world, ("careful", "plain"))
    thread_id = loaded.thread.thread_id

    async with connected(world, features=[STEP_INSTRUCTIONS_FEATURE]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        first = started_turns(socket)[0]
        await annotate_and_finish(world, socket, first, place=PLACE)
        await settle(world, socket)
        await socket.wait_for("turn.start", count=2)
        second = started_turns(socket)[1]

    first_blocks = _blocks(first)
    assert [purpose for purpose, _text in first_blocks] == [
        InputPurpose.HISTORY_PREAMBLE,
        InputPurpose.STEP_INSTRUCTIONS,
        InputPurpose.STEP_PROMPT,
        InputPurpose.TURN_NOTE,
    ], "the step's own instructions are their own block, before its task"
    assert first_blocks[1][1] == CAREFUL.text
    assert InputPurpose.STEP_INSTRUCTIONS not in [purpose for purpose, _ in _blocks(second)], (
        "the next step in the session doesn't inherit them"
    )
    path = (await world.threads.runner.load(thread_id)).path
    careful_turn, plain_turn = turn_requests(list(path))
    assert careful_turn.versions_used.step_instructions == str(careful)
    assert plain_turn.versions_used.step_instructions is None
    assert "step_instructions" not in plain_turn.versions_used.model_dump(mode="json")


async def test_an_isolated_session_opens_with_the_runs_instructions_too(world: World) -> None:
    """Spec: F-4, the product lead 31 Oct: every session of a Run opens with the Run's agent
    instructions, isolated or shared. An isolated step's turn starts with them, then its own
    instructions and its task; it sees no history, and records the Run's instructions as the
    opener."""
    loaded, careful = await _started(world, ("careful",), isolated=True, run=True)
    thread_id = loaded.thread.thread_id

    async with connected(world, features=[STEP_INSTRUCTIONS_FEATURE]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = started_turns(socket)[0]

    assert at(start, "agent_session", "mode") == AgentSessionMode.ISOLATED.value
    blocks = _blocks(start)
    assert [purpose for purpose, _text in blocks] == [
        InputPurpose.AGENT_INSTRUCTIONS,
        InputPurpose.STEP_INSTRUCTIONS,
        InputPurpose.STEP_PROMPT,
        InputPurpose.TURN_NOTE,
    ], "the Run's instructions open it; an isolated session gets no history"
    assert [text for _purpose, text in blocks[:2]] == [RUN.text, CAREFUL.text]
    (turn,) = turn_requests(list((await world.threads.runner.load(thread_id)).path))
    assert turn.versions_used.agent_instructions == loaded.view.settings.agent_instructions
    assert turn.versions_used.step_instructions == str(careful)


async def test_the_servers_own_host_is_sent_a_steps_own_instructions(world: World) -> None:
    """Spec: S2-D1, the product lead 31 Oct: the server's own host is of the server's release
    and renders a step's own instructions; the hub sends them to a connection announcing what
    that host's handshake announces, instead of refusing it as an older connector."""
    loaded, _careful = await _started(world, ("careful",))
    features = await server_host_features()

    async with connected(world, features=features) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = started_turns(socket)[0]

    assert InputPurpose.STEP_INSTRUCTIONS in [purpose for purpose, _text in _blocks(start)]


async def test_a_connector_without_the_feature_is_sent_no_turn_with_step_instructions(
    world: World,
) -> None:
    loaded, _careful = await _started(world, ("careful",))
    thread_id = loaded.thread.thread_id

    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        finished = await wait_until(
            lambda: _finished_turn(world, thread_id), "the refused turn's end in the Thread's log"
        )
        assert socket.of_type("turn.start") == [], "refused before anything is sent"

    assert finished.outcome.value == "failed"
    assert finished.problem is not None
    assert finished.problem.code == "agent_unavailable"
    assert finished.provider_contact.value == "none"


async def test_a_talk_whose_shared_session_opens_fresh_sends_the_reviewed_steps_instructions(
    world: World,
) -> None:
    """Spec: Sol S2 r1 S1 and r2 S1: the reviewed step ran in the Run's session. A first talk
    continues that session, which holds the step's instructions, so it sends none. The renewed
    review then waits, the PC gives the session away, and a second talk opens a fresh one: it
    carries the step's own instructions again, as the step's turn sent them."""
    loaded, careful = await _started(world, ("careful",), talk=True)
    thread_id = loaded.thread.thread_id

    features = [STEP_INSTRUCTIONS_FEATURE, AGENT_SESSION_EVICTION_FEATURE]
    async with connected(world, features=features) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        first = started_turns(socket)[0]
        await annotate_and_finish(world, socket, first, place=PLACE)
        await settle(world, socket)
        continued = await _talk(world, thread_id, "talk-continued")
        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place=PLACE)
        await settle(world, socket)
        evicted = {"session_key": str(at(first, "agent_session", "key")), "reason": "evicted"}
        socket.push("agent_session.closed", evicted)
        await socket.until_handled()
        fresh = await _talk(world, thread_id, "talk-fresh")

    assert continued.session.mode is AgentSessionMode.CONTINUE
    assert InputPurpose.STEP_INSTRUCTIONS not in [block.purpose for block in continued.input]
    assert continued.versions_used.step_instructions is None
    assert fresh.session.mode is AgentSessionMode.FRESH
    sent = [block.text for block in fresh.input if block.purpose is InputPurpose.STEP_INSTRUCTIONS]
    assert sent == [CAREFUL.text]
    assert fresh.versions_used.step_instructions == str(careful)


async def _talk(world: World, thread_id: ThreadId, client_key: str) -> TurnRequestedPayload:
    """A talk with the agent whose output the waiting review shows; its frozen request."""
    waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
    assert waiting is not None
    entry = await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key=None,
        step=None,
        input_entries={},
        client_key=client_key,
        actor=world.host,
        talk=TalkRequest(
            review_entry=waiting.request_entry, request="Mark every place.", reviewed=None
        ),
    )
    assert isinstance(entry.payload, TurnRequestedPayload)
    return entry.payload


async def _finished_turn(world: World, thread_id: ThreadId) -> TurnFinishedPayload | None:
    """The Thread's first turn end, once its log holds one."""
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    return next((e.payload for e in entries if isinstance(e.payload, TurnFinishedPayload)), None)


def _blocks(start: dict[str, object]) -> list[tuple[str, str]]:
    """A `turn.start`'s input blocks: purpose and text."""
    blocks = start["input"]
    assert isinstance(blocks, list)
    return [(str(at(block, "purpose")), str(at(block, "text"))) for block in blocks]


async def _started(
    world: World,
    keys: tuple[str, ...],
    *,
    talk: bool = False,
    isolated: bool = False,
    run: bool = False,
) -> tuple[LoadedThread, VersionRef]:
    """A Thread running the annotation step under each key, in the Run's session (or, with
    `isolated`, each in its own), with its own instructions on the first only, then (with
    `talk`) a review of the first's output that offers a talk with its agent; with `run`, the
    Run has agent instructions of its own. The Thread and the step's instructions' version."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = (await proposal.add(LABELS)).split("@")[0]
    careful = await proposal.add(CAREFUL)
    settings = world.settings()
    if run:
        settings = settings.model_copy(update={"agent_instructions": await proposal.add(RUN)})
    step = annotation_step(prompt, labels, required=True, destination="content_change_set")
    assert isinstance(step.definition, AgentStepDefinition)
    mode = SessionMode.ISOLATED if isolated else SessionMode.THREAD
    session = step.definition.session.model_copy(update={"mode": mode})
    placed = step.definition.model_copy(update={"session": session})
    instructed = await proposal.add(
        step.model_copy(
            update={
                "definition": placed.model_copy(
                    update={"name": "Annotate carefully", "agent_instructions": careful}
                )
            }
        )
    )
    uninstructed = (
        await proposal.add(step.model_copy(update={"definition": placed}))
        if len(keys) > 1
        else instructed
    )
    steps = [use(key, instructed if index == 0 else uninstructed) for index, key in enumerate(keys)]
    if talk:
        talk_step = await proposal.add(talk_step_content(await proposal.add(TALK_PROMPT)))
        review = await proposal.add(offering_talk(REVIEW_OUTPUT_STEP, talk_step))
        steps.append(
            use("review", review, {"annotations": {"from_step": keys[0], "part": "result"}})
        )
    pipeline = await proposal.add(workflow(steps))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate a fictional entry carefully",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=settings,
        actor=world.host,
        client_key="start",
    )
    return loaded, VersionRef.parse(careful)
