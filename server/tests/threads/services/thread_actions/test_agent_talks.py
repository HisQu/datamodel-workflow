"""Spec: F105 (Johannes, 28 Oct, as corrected in 933ea5b3; workflows.md, As built: talk
with the agent). While a review of an agent step's output waits, the person sends their
changes and a request to that agent, in its own session, and the agent's new output is
reviewed again. An isolated step's session is resumed where the agent ran it; when the
connector cannot resume it, before any provider contact, the same talk is requested once
more with the earlier exchange given as text. A talk is offered only by a waiting review
whose input an agent step made. Through the real path over a disposable MongoDB with a fake
connector; fictional entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads import TalkRequest
from dmw.threads.domain.entries import AnsweredTalk, HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import (
    AnnotationSet,
    TalkContinuation,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import AgentSessionMode, AgentSetupKind, InputPurpose, TurnKind
from tests.support import at
from tests.threads.batch_support import (
    annotate_and_finish,
    content_annotation_workflow,
    finish,
    settle,
    started_turns,
)
from tests.threads.hub_support import connected
from tests.threads.services.mcp_calls.test_superseded_review import _shown

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread
    from dmw.threads.domain.entries import ThreadEntry
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

REQUEST = "Mark every place in the entry, not only the first."


async def _waiting_review(world: World, socket: FakeConnectorSocket, *, talk: bool) -> LoadedThread:
    """A live Thread whose isolated agent step marked `Nirgendwo` and whose review waits."""
    pipeline, version = await content_annotation_workflow(world, review_output=True, talk=talk)
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate a fictional entry",
        workflow=pipeline,
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    await socket.wait_for("turn.start")
    await annotate_and_finish(world, socket, started_turns(socket)[0], place="Nirgendwo")
    await settle(world, socket)
    waiting = await world.threads.runner.load(thread_id)
    assert waiting.view.open_human_step is not None
    return waiting


async def _talk(
    world: World, thread_id: ThreadId, review_entry: int, reviewed: AnnotationSet | None
) -> ThreadEntry:
    return await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key=None,
        step=None,
        input_entries={},
        client_key="talk",
        actor=world.host,
        talk=TalkRequest(review_entry=review_entry, request=REQUEST, reviewed=reviewed),
    )


def _relabelled(shown: AnnotationSet) -> AnnotationSet:
    """The reviewer's edit: the agent's place is a person."""
    marks = tuple(mark.model_copy(update={"label": "person"}) for mark in shown.annotations)
    return shown.model_copy(update={"annotations": marks})


async def test_a_talk_resumes_the_steps_own_session_and_the_review_asks_again(
    world: World,
) -> None:
    async with connected(world) as socket:
        waiting_thread = await _waiting_review(world, socket, talk=True)
        thread_id = waiting_thread.thread.thread_id
        waiting = waiting_thread.view.open_human_step
        assert waiting is not None
        earlier_session = at(started_turns(socket)[0], "agent_session", "key")
        edited = _relabelled(await _shown(world, thread_id, waiting.request_entry))

        entry = await _talk(world, thread_id, waiting.request_entry, edited)
        payload = entry.payload
        assert isinstance(payload, TurnRequestedPayload)
        assert payload.step_key == "annotate", "a talk is a run of the reviewed agent step"
        assert payload.supersedes == waiting.request_entry
        assert payload.session.mode is AgentSessionMode.RESUME
        assert payload.session.resumes == earlier_session
        assert payload.talk is not None
        assert payload.talk.continuation is TalkContinuation.RESUMED
        assert payload.talk.reviewed == edited, "the reviewer's edit is recorded with the talk"
        assert [block.purpose for block in payload.input] == [
            InputPurpose.STEP_PROMPT,
            InputPurpose.TURN_NOTE,
        ], "a resumed session holds the earlier exchange; only the talk is sent"
        prompt = payload.input[0].text
        assert '- removed: [head] "Nirgendwo", occurrence 1 → place' in prompt
        assert '- added: [head] "Nirgendwo", occurrence 1 → person' in prompt
        assert REQUEST in prompt
        assert payload.expected_output.kind.value == "annotations"

        await socket.wait_for("turn.start", count=2)
        start = started_turns(socket)[1]
        assert at(start, "agent_session") == {
            "mode": "resume",
            "key": payload.session.key,
            "resumes": earlier_session,
        }
        assert at(start, "mcp") is not None, "a resumed session gets its own MCP token"

        await annotate_and_finish(world, socket, start, place="Fabelmann")
        await settle(world, socket)
        asked = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert asked is not None
        assert asked.request_entry > entry.number, "the review asks again, for the new output"
        shown = await _shown(world, thread_id, asked.request_entry)
        assert [mark.quote for mark in shown.annotations] == ["Fabelmann"]
        # TR-B1b-04: the renewed review carries the question and the agent's answer, so
        # they show with it; the first review, which no talk renewed, carries none.
        requests = {
            entry.number: entry.payload
            for entry in (await world.threads.runner.load(thread_id)).path
            if isinstance(entry.payload, HumanStepRequestedPayload)
        }
        assert requests[asked.request_entry].answered_talk == AnsweredTalk(
            request=REQUEST, answer="Done with the fictional entry."
        )
        assert requests[waiting.request_entry].answered_talk is None


async def test_a_resume_the_connector_cannot_make_comes_back_rebuilt(world: World) -> None:
    """Also Sol S3: the step ran "with DMW only", and the rebuilt talk does too."""
    async with connected(world) as socket:
        thread_id = (await _waiting_review(world, socket, talk=True)).thread.thread_id
        await world.threads.conversation.request_turn(
            thread_id,
            turn_kind=TurnKind.STEP,
            step_key="annotate",
            step=None,
            input_entries={},
            client_key="dmw-only",
            actor=world.host,
            agent_setup=AgentSetupKind.DMW_ONLY,
        )
        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place="Nirgendwo")
        await settle(world, socket)
        waiting = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert waiting is not None

        await _talk(world, thread_id, waiting.request_entry, None)
        await socket.wait_for("turn.start", count=3)
        resumed = started_turns(socket)[2]
        await finish(
            socket,
            str(resumed["turn_id"]),
            outcome="failed",
            contact="none",
            code="agent_session_unavailable",
        )
        await socket.wait_for("turn.start", count=4)
        rebuilt_start = started_turns(socket)[3]
        assert at(rebuilt_start, "agent_session", "mode") == "isolated"

        path = (await world.threads.runner.load(thread_id)).path
        rebuilt = next(
            entry.payload
            for entry in reversed(path)
            if isinstance(entry.payload, TurnRequestedPayload)
        )
        assert rebuilt.talk is not None
        assert rebuilt.talk.continuation is TalkContinuation.REBUILT
        assert rebuilt.talk.request == REQUEST, "the same talk, once more"
        assert rebuilt.agent_setup is AgentSetupKind.DMW_ONLY, "as the reviewed turn ran"
        purposes = [block.purpose for block in rebuilt.input]
        assert purposes == [
            InputPurpose.HISTORY_PREAMBLE,
            InputPurpose.STEP_PROMPT,
            InputPurpose.TURN_NOTE,
        ]
        history = rebuilt.input[0].text
        assert "The entry:" in history, "the earlier turn's own prompt"
        assert '[head] "Nirgendwo" → place' in history, "and the result it submitted"
        assert "None: the reviewer kept your result as it was." in rebuilt.input[1].text
        assert rebuilt.versions_used.history_preamble == "earlier_exchange@1"


async def test_a_talk_needs_a_waiting_review_that_offers_one(world: World) -> None:
    async with connected(world) as socket:
        without = await _waiting_review(world, socket, talk=False)
        thread_id = without.thread.thread_id
        waiting = without.view.open_human_step
        assert waiting is not None
        with pytest.raises(DmwError) as refused:
            await _talk(world, thread_id, waiting.request_entry, None)
        assert refused.value.code is ErrorCode.INVALID_VALUE
        assert (await world.threads.runner.load(thread_id)).view.step_progress[
            "review"
        ].state is StepProgressState.IN_PROGRESS, "a refused talk withdraws nothing"

        with pytest.raises(DmwError) as not_waiting:
            await _talk(world, thread_id, waiting.request_entry - 1, None)
        assert not_waiting.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
