"""Spec: threads.md, As built: fork continuation and reruns, RF-03 and R2-01 (Sol reviews,
26 Oct). The agent step runs again while its review waits: the rerun's request entry
withdraws the waiting request (`supersedes`), so the withdrawal never takes effect without
the rerun. An answer to that request stays in the history and settles nothing, and once the
rerun finishes the review is asked again against the new output, whose answer alone is
proposed. A refused rerun withdraws nothing, and a rerun pinned to the step's version
supersedes too. In one server process an answer and a rerun take the Thread's lock in turn,
so an answer sent during the rerun's preparation lands late; another process's answer that
lands first makes the rerun's append conflict. Through the real path over a disposable
MongoDB with a fake connector; fictional entries only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.events import EventBus
from dmw.threads.domain.entries import (
    HumanInputPayload,
    HumanStepRequestedPayload,
    ProblemPayload,
    user_author,
)
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import AnnotationSet, TurnRequestedPayload
from dmw.threads.protocol.turns import TurnKind
from dmw.threads.services.thread_actions.conversation import HUMAN_INPUT_KEY_PREFIX
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from dmw.threads.services.turns.runner import Runner
from tests.threads.batch_support import (
    annotate_and_finish,
    content_annotation_workflow,
    settle,
    started_turns,
)
from tests.threads.hub_support import connected
from tests.threads.services.mcp_calls.test_reviewed_annotation_proposals import (
    _artifact,
    _proposals,
)

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.kernel.refs import VersionRef
    from dmw.threads import LoadedThread
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.preparation.turn_builder import TurnPlan
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

LOCK_WAIT: Final = 10.0
"""Seconds a test waits for work that takes the Thread's lock, so a deadlock fails fast."""


async def _shown(world: World, thread_id: ThreadId, request_entry: int) -> AnnotationSet:
    path = (await world.threads.runner.load(thread_id)).path
    request = next(entry.payload for entry in path if entry.number == request_entry)
    assert isinstance(request, HumanStepRequestedPayload)
    reviewed = request.reviewed_input()
    assert reviewed is not None
    assert isinstance(reviewed.value, AnnotationSet)
    return reviewed.value


async def _confirm(world: World, thread_id: ThreadId, request_entry: int, key: str) -> ThreadEntry:
    return await world.threads.conversation.record_human_input(
        thread_id,
        answers_entry=request_entry,
        comment=None,
        choice=None,
        result=await _shown(world, thread_id, request_entry),
        client_key=key,
        actor=world.host,
    )


async def _waiting_review(world: World, socket: FakeConnectorSocket) -> LoadedThread:
    """A live Thread whose agent step annotated `Nirgendwo` and whose review waits."""
    pipeline, version = await content_annotation_workflow(world, review_output=True)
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


async def _rerun(
    world: World, thread_id: ThreadId, key: str = "rerun", step: VersionRef | None = None
) -> ThreadEntry:
    return await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key="annotate",
        step=step,
        input_entries={},
        client_key=key,
        actor=world.host,
    )


async def test_a_rerun_supersedes_the_waiting_review_and_asks_again(world: World) -> None:
    async with connected(world) as socket:
        waiting_thread = await _waiting_review(world, socket)
        thread_id = waiting_thread.thread.thread_id
        waiting = waiting_thread.view.open_human_step
        assert waiting is not None

        rerun = await _rerun(world, thread_id)
        again = await _rerun(world, thread_id)
        assert again.number == rerun.number, "a retry returns the same request"
        assert isinstance(rerun.payload, TurnRequestedPayload)
        assert rerun.payload.supersedes == waiting.request_entry
        rerunning = await world.threads.runner.load(thread_id)
        assert rerunning.view.open_human_step is None
        assert rerunning.view.step_progress["review"].state is StepProgressState.NOT_DUE

        # An answer to the older output while the agent runs: kept, and it settles nothing.
        late = await _confirm(world, thread_id, waiting.request_entry, "late")
        assert isinstance(late.payload, HumanInputPayload)
        after_late = await world.threads.runner.load(thread_id)
        assert after_late.view.step_progress["review"].state is StepProgressState.NOT_DUE

        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place="Fabelmann")
        await settle(world, socket)
        asked = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert asked is not None
        assert asked.request_entry > rerun.number, "asked again, for the new output"
        shown = await _shown(world, thread_id, asked.request_entry)
        assert [mark.quote for mark in shown.annotations] == ["Fabelmann"]

        answer = await _confirm(world, thread_id, asked.request_entry, "new")
        await settle(world, socket)

    done = await world.threads.runner.load(thread_id)
    assert done.view.step_progress["review"].state is StepProgressState.DONE
    (proposal,) = await _proposals(world)
    assert proposal.origin is not None
    assert [ref.entry_number for ref in proposal.origin.thread_entries] == [answer.number]
    content = await _artifact(world, proposal)
    assert isinstance(content, dict)
    assert [mark["quote"] for mark in content["annotations"]] == ["Fabelmann"]


async def test_a_refused_rerun_keeps_the_waiting_review(world: World) -> None:
    """R2-01, the review's first probe: the rerun cannot be prepared (no connector), so only
    its problem entry is written (A3-12, a person's run blocks nothing), and the review of the
    only output there is still settles."""
    async with connected(world) as socket:
        waiting_thread = await _waiting_review(world, socket)
        thread_id = waiting_thread.thread.thread_id
        waiting = waiting_thread.view.open_human_step
        assert waiting is not None
        await world.threads.hosting.detach(thread_id, world.host)
        detached = await world.threads.runner.load(thread_id)

        with pytest.raises(DmwError) as refused:
            await _rerun(world, thread_id)

        assert refused.value.code is ErrorCode.CAPABILITY_MISMATCH
        after = await world.threads.runner.load(thread_id)
        written = after.path[len(detached.path) :]
        assert after.path[: len(detached.path)] == detached.path
        assert [type(entry.payload) for entry in written] == [ProblemPayload], "only the refusal"
        assert after.view.open_human_step == waiting, "nothing was withdrawn"
        await _confirm(world, thread_id, waiting.request_entry, "answer")
        final = await world.threads.runner.load(thread_id)
        assert final.view.step_progress["review"].state is StepProgressState.DONE


async def test_an_answer_sent_while_the_rerun_is_prepared_waits_and_lands_late(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In one server process an answer and a rerun take the Thread's lock in turn (E2, Sol
    round 2: a decision is never made on a request withdrawn meanwhile). An answer sent while
    the rerun is being prepared waits for it: the rerun withdraws the review, and the answer
    then lands late, in the history, settling nothing (RF-03); the review asks again for the
    new output."""
    async with connected(world) as socket:
        waiting_thread = await _waiting_review(world, socket)
        thread_id = waiting_thread.thread.thread_id
        waiting = waiting_thread.view.open_human_step
        assert waiting is not None
        original_draft = Runner.turn_draft
        answering: list[asyncio.Task[ThreadEntry]] = []

        async def draft(runner: Runner, current: LoadedThread, plan: TurnPlan) -> EntryDraft:
            if current.thread.thread_id == thread_id and not answering:
                answer = asyncio.create_task(
                    _confirm(world, thread_id, waiting.request_entry, "meanwhile")
                )
                answering.append(answer)
                done, _ = await asyncio.wait({answer}, timeout=0.5)
                assert not done, "the answer waits for the rerun, which holds the lock"
            return await original_draft(runner, current, plan)

        monkeypatch.setattr(Runner, "turn_draft", draft)
        rerun = await asyncio.wait_for(_rerun(world, thread_id), LOCK_WAIT)
        monkeypatch.undo()
        (late,) = await asyncio.wait_for(asyncio.gather(*answering), LOCK_WAIT)

        assert isinstance(rerun.payload, TurnRequestedPayload)
        assert rerun.payload.supersedes == waiting.request_entry
        assert isinstance(late.payload, HumanInputPayload)
        assert late.number > rerun.number
        assert late.payload.answers_entry == waiting.request_entry
        after = await world.threads.runner.load(thread_id)
        assert after.view.superseded_requests == frozenset({waiting.request_entry})
        assert after.view.step_progress["review"].state is not StepProgressState.DONE

        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place="Fabelmann")
        await settle(world, socket)
        asked = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert asked is not None
        assert asked.request_entry > late.number


async def test_another_processs_answer_landing_first_makes_the_rerun_conflict(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R2-01, the review's second probe, across server processes: the Thread's lock holds in
    one process, so another one's answer may still land while this one prepares the rerun.
    The rerun's append, conditional on the head it was prepared from, conflicts; the answer
    settles the review, and nothing is left withdrawn. Run again, the rerun reopens the
    settled review, which is asked again."""
    async with connected(world) as socket:
        waiting_thread = await _waiting_review(world, socket)
        thread_id = waiting_thread.thread.thread_id
        waiting = waiting_thread.view.open_human_step
        assert waiting is not None
        shown = await _shown(world, thread_id, waiting.request_entry)
        original_draft = Runner.turn_draft
        other_process = ThreadLog(
            world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=10
        )
        answered: list[int] = []

        async def draft(runner: Runner, current: LoadedThread, plan: TurnPlan) -> EntryDraft:
            if current.thread.thread_id == thread_id and not answered:
                appended = await other_process.append(
                    current.thread,
                    EntryDraft(
                        author=user_author(world.host),
                        payload=HumanInputPayload(
                            kind="human_input",
                            answers_entry=waiting.request_entry,
                            comment=None,
                            choice=None,
                            result=shown,
                        ),
                        idempotency_key=f"{HUMAN_INPUT_KEY_PREFIX}other-process",
                    ),
                    expected_last=current.view.last_number,
                )
                answered.append(appended.entry.number)
            return await original_draft(runner, current, plan)

        monkeypatch.setattr(Runner, "turn_draft", draft)
        with pytest.raises(DmwError) as conflicted:
            await asyncio.wait_for(_rerun(world, thread_id), LOCK_WAIT)
        monkeypatch.undo()
        # The answering process advances its Run after its answer, as an answer does.
        await world.threads.runner.advance(thread_id)

        assert conflicted.value.code is ErrorCode.THREAD_LOG_CONFLICT
        after = await world.threads.runner.load(thread_id)
        assert after.view.superseded_requests == frozenset()
        assert after.view.step_progress["review"].state is StepProgressState.DONE

        rerun = await _rerun(world, thread_id, key="rerun-again")
        assert isinstance(rerun.payload, TurnRequestedPayload)
        assert rerun.payload.supersedes is None, "the review was settled, so it reopens"
        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place="Fabelmann")
        await settle(world, socket)
        asked = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert asked is not None
        assert asked.request_entry > rerun.number


async def test_a_rerun_pinned_to_the_steps_version_supersedes_too(world: World) -> None:
    """The review's notice: a run under the Workflow key moves that step's progress
    whatever version it names, so it withdraws the waiting review like a key-only rerun."""
    async with connected(world) as socket:
        waiting_thread = await _waiting_review(world, socket)
        thread_id = waiting_thread.thread.thread_id
        waiting = waiting_thread.view.open_human_step
        assert waiting is not None
        assert waiting_thread.outline is not None
        outline_step = waiting_thread.outline.step("annotate")
        assert outline_step is not None

        rerun = await _rerun(world, thread_id, key="pinned", step=outline_step.step)

        assert isinstance(rerun.payload, TurnRequestedPayload)
        assert rerun.payload.supersedes == waiting.request_entry
        await _confirm(world, thread_id, waiting.request_entry, "late")
        await socket.wait_for("turn.start", count=2)
        await annotate_and_finish(world, socket, started_turns(socket)[1], place="Fabelmann")
        await settle(world, socket)
        asked = (await world.threads.runner.load(thread_id)).view.open_human_step
        assert asked is not None, "the new output gets its own review"
        assert asked.request_entry > rerun.number
