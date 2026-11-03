"""Spec: E2 of the workflow design proposal (2 Nov, section 0 and 10.2; WI-6.6, WI-10.2 to
WI-10.7; taken by Johannes on 2 Nov at 19:23), for result decisions ("Accept the knowledge
data"). The decision offers Talk with the agent that made the result; the person's edited
result goes with the talk. The talk reruns the agent step and withdraws the decision's
request: that request is never decided, also not by a late answer or an acceptance under way
while the talk is sent; the renewed request decides the new result only. Through the real
path over a disposable MongoDB with a fake connector; fictional entries only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.data import ResultKey
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.turn_entries import AnnotationSet, TurnRequestedPayload
from tests.threads.batch_support import annotate_and_finish, settle, started_turns
from tests.threads.fictional_threads import ANNOTATION_PROMPT, LABELS, annotation_step
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use
from tests.threads.services.thread_actions.review_talk_support import (
    review_step,
    reviewed_of,
    start_run,
    talk,
    talk_step,
    waiting_request,
)

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

LOCK_WAIT: Final = 10.0
"""Seconds a test waits for work that takes the Thread's lock, so a deadlock fails fast."""


async def _waiting_decision(world: World, socket: FakeConnectorSocket) -> ThreadId:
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
