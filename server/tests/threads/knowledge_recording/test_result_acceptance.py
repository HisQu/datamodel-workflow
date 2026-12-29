"""Spec: a knowledge-data result is accepted or rejected only in its acceptance step,
"Accept the knowledge data" (ADR-0026 slice 3a, D2, D3, Q8). A result no Workflow's own step
decides gets a run started for it by a curator, and opening its review again finds that
run. Only a curator of the result answers, once; a step in another Thread is read-only.
MongoDB; fictional facts and people only."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import (
    StepContent,
    StepUse,
)
from dmw.data import AcceptanceSubject, CurationDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.knowledge_recording.acceptance_threads import AcceptanceStep
from dmw.threads.persistence.threads import ThreadRepository
from dmw.threads.run_removal.persistence.records import RunRecords
from tests.threads.knowledge_recording.acceptance_support import (
    CURATOR,
    accept_workflow,
    answer_step,
    recorded_result,
    waiting_request,
)
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.start_support import cut_off_after_the_record

if TYPE_CHECKING:
    from dmw.data import ResultKey
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_result_no_workflow_decides_is_accepted_in_the_run_a_curator_opens(
    world: World,
) -> None:
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = await recorded_result(world)
    acceptances = world.threads.knowledge.acceptance_threads

    step = await acceptances.ensure(source, CURATOR)
    request = await waiting_request(world, step)
    assert await acceptances.ensure(source, CURATOR) == step, "opening it again finds the run"
    assert world.knowledge.subjects[str(source)].is_step(str(step.thread_id), step.step_key)

    with pytest.raises(DmwError) as refused:
        await answer_step(world, step, request, choice="accept", actor=world.host, key="by-host")
    assert refused.value.code is ErrorCode.PERMISSION_DENIED, "the host is no curator"

    await answer_step(world, step, request, choice="accept", actor=CURATOR, key="accept")
    await answer_step(world, step, request, choice="accept", actor=CURATOR, key="accept")

    decision = world.knowledge.decided[str(source)]
    kind, curator = decision.kind, decision.curator
    assert (kind, curator) == (CurationDecisionKind.ACCEPT, str(CURATOR)), "decided once"
    loaded = await world.threads.runner.load(step.thread_id)
    assert loaded.view.open_human_step is None, "the answer settles the step"


async def test_a_run_in_another_project_claims_no_result_whose_key_it_was_given(
    world: World,
) -> None:
    """Spec: knowing a result's key gives no right to change its project. A run of the
    acceptance Workflow in project A, given project B's key, claims nothing; B's own review
    still opens and decides it."""
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = await recorded_result(world)
    other = replace(world, project_id=ProjectId.generate())
    accept_elsewhere = await accept_workflow(other)
    version = await world.content.project_content.latest_version(other.project_id)

    started = await world.threads.starts.start(
        project_id=other.project_id,
        title="Accept another project's result",
        workflow=accept_elsewhere,
        bindings=ThreadBindings(content_version=str(version), corpus_version=None, subject=None),
        settings=None,
        actor=CURATOR,
        client_key="foreign",
        input_values={"result": str(source)},
    )

    assert str(source) not in world.knowledge.subjects, "the foreign run claims nothing"
    foreign = AcceptanceStep(started.thread.thread_id, "accept")
    with pytest.raises(DmwError) as refused:
        await answer_step(
            world,
            foreign,
            await waiting_request(world, foreign),
            choice="accept",
            actor=CURATOR,
            key="foreign",
        )
    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert str(source) not in world.knowledge.subjects, "nor does its answer"

    step = await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
    assert step.thread_id != foreign.thread_id, "B's own review opens in B"
    await answer_step(
        world,
        step,
        await waiting_request(world, step),
        choice="accept",
        actor=CURATOR,
        key="accept",
    )
    assert world.knowledge.decided[str(source)].kind is CurationDecisionKind.ACCEPT


async def test_an_acceptance_step_in_another_thread_is_read_only(world: World) -> None:
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = await recorded_result(world)
    step = await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
    request = await waiting_request(world, step)
    # Another Thread's step claimed the result first, as a fork's would find it claimed.
    world.knowledge.subjects[str(source)] = AcceptanceSubject(
        thread_id=str(ThreadId.generate()), step_key="accept", claimed_at=datetime.now(UTC)
    )

    with pytest.raises(DmwError) as refused:
        await answer_step(world, step, request, choice="accept", actor=CURATOR, key="elsewhere")

    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert str(source) not in world.knowledge.decided


async def test_an_answer_that_is_neither_accept_nor_reject_decides_nothing(world: World) -> None:
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = await recorded_result(world)
    step = await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
    request = await waiting_request(world, step)

    with pytest.raises(DmwError) as refused:
        await answer_step(world, step, request, choice="withdraw", actor=CURATOR, key="withdraw")

    assert refused.value.code is ErrorCode.OUTPUT_INVALID
    assert str(source) not in world.knowledge.decided


async def _result_waiting_for_its_review(world: World) -> tuple[ResultKey, str]:
    """An output whose own Workflow still reviews it, and that Workflow's content version."""
    agent = (await world.content.process_items.open_workflow(world.workflow)).steps[0]
    assert isinstance(agent, StepUse)
    proposal = Proposal(world)
    review = await proposal.add(
        StepContent.model_validate(
            {
                "kind": "step",
                "definition": {
                    "kind": "human",
                    "name": "Review the annotations",
                    "description": "A participant confirms the annotations.",
                    "instructions": "Confirm or correct them.",
                    "inputs": {"annotations": {"accepts": ["annotations"], "required": True}},
                    "response": {
                        "kind": "review_output",
                        "input": "annotations",
                        "comment": "optional",
                    },
                },
            }
        )
    )
    pipeline = await proposal.add(
        workflow(
            [
                use("annotate", str(agent.step)),
                use("review", review, {"annotations": {"from_step": "annotate", "part": "result"}}),
            ]
        )
    )
    version = str(await proposal.merge())
    source = await recorded_result(world, workflow=VersionRef.parse(pipeline), version=version)
    return source, version


async def test_curating_is_asked_first(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """Only a result's curator learns that its own review comes first; a storage failure is
    neither answer, to who opens the review and to the picker of results."""
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source, _ = await _result_waiting_for_its_review(world)
    acceptances = world.threads.knowledge.acceptance_threads
    told = []
    for actor in (world.host, CURATOR):
        with pytest.raises(DmwError) as refused:
            await acceptances.ensure(source, actor)
        told.append((refused.value.code, dict(refused.value.details)))
    assert told == [
        (ErrorCode.PERMISSION_DENIED, {"extraction": str(source)}),
        (ErrorCode.ILLEGAL_STATE_TRANSITION, {"reason": "waits_for_its_review"}),
    ]
    assert str(source) not in world.knowledge.subjects
    record = await world.knowledge.view(source)
    assert not await acceptances.startable(record, CURATOR)
    old = await recorded_result(world)  # as decided before a step did: found as history
    await world.knowledge.decide(old, kind=CurationDecisionKind.ACCEPT, comment="", curator=CURATOR)
    for actor in (world.host, CURATOR):
        with pytest.raises(DmwError) as history:
            await acceptances.ensure(old, actor)
        assert history.value.details == {"state": "accepted", "extraction": str(old)}
    await RunRecords(world.connection).remove(ThreadId.parse(record.facts.thread_id))
    assert not await acceptances.startable(record, CURATOR), "its Run is gone: the list goes on"

    async def unavailable(*_args: object) -> None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional storage is down.")

    monkeypatch.setattr(ThreadRepository, "find", unavailable)
    for asked in (acceptances.ensure(source, CURATOR), acceptances.startable(record, CURATOR)):
        with pytest.raises(DmwError, match="dependency_unavailable"):
            await asked


async def test_an_output_its_own_workflow_reviews_is_accepted_only_after_that_review(
    world: World,
) -> None:
    """Spec: ADR-0026 D2 and its gap at :52: the participant's review decides what is
    proposed; no curator accepts the raw output beside it, not even in a run of the
    acceptance Workflow started by hand."""
    accept = await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source, version = await _result_waiting_for_its_review(world)
    by_hand = await world.threads.starts.start(
        project_id=world.project_id,
        title="Accept it anyway",
        workflow=accept,
        bindings=world.bindings.model_copy(update={"content_version": version}),
        settings=None,
        actor=CURATOR,
        client_key="by-hand",
        input_values={"result": str(source)},
    )
    step = AcceptanceStep(by_hand.thread.thread_id, "accept")
    request = await waiting_request(world, step)
    with pytest.raises(DmwError) as answered:
        await answer_step(world, step, request, choice="accept", actor=CURATOR, key="by-hand")
    assert answered.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert str(source) not in world.knowledge.decided


async def test_a_review_start_cut_off_before_its_claim_is_resumed_after_the_model_moved(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BA16-06: the curator's earlier start of the review is completed as it was meant, not
    rebuilt at today's model, which its key would refuse."""
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = await recorded_result(world)
    version = await world.content.project_content.latest_version(world.project_id)
    acceptances = world.threads.knowledge.acceptance_threads
    cut_off_after_the_record(monkeypatch, None)
    with pytest.raises(DmwError):
        await acceptances.ensure(source, CURATOR)  # a stop before the result is claimed
    await accept_workflow(world)
    assert await world.content.project_content.latest_version(world.project_id) != version

    step = await acceptances.ensure(source, CURATOR)

    loaded = await world.threads.runner.load(step.thread_id)
    assert loaded.view.bindings.content_version == str(version), "the earlier start, as meant"
    assert world.knowledge.subjects[str(source)].is_step(str(step.thread_id), step.step_key)


async def test_accepting_needs_the_checks_to_pass_rejecting_does_not(world: World) -> None:
    """Spec (E3 at the acceptance step): accept runs module D's checks after the curator
    check and decides only if they pass; a blocked result can still be rejected, unchecked.
    A non-curator's answer is refused before anything is checked."""
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = await recorded_result(world)
    world.knowledge.failing_checks.add(str(source))
    step = await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
    request = await waiting_request(world, step)

    with pytest.raises(DmwError) as by_host:
        await answer_step(world, step, request, choice="accept", actor=world.host, key="by-host")
    assert by_host.value.code is ErrorCode.PERMISSION_DENIED
    assert world.knowledge.checked == [], "permission first"

    with pytest.raises(DmwError) as blocked:
        await answer_step(world, step, request, choice="accept", actor=CURATOR, key="accept")
    assert blocked.value.code is ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS
    assert str(source) not in world.knowledge.decided
    assert await waiting_request(world, step) == request, "the step still waits"

    await answer_step(
        world, step, request, choice="reject", actor=CURATOR, key="reject", comment="Wrong."
    )
    assert world.knowledge.decided[str(source)].kind is CurationDecisionKind.REJECT
    assert world.knowledge.checked == [(str(source),)], "rejecting is not checked"


async def test_a_passing_result_is_checked_once_and_accepted(world: World) -> None:
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    source = await recorded_result(world)
    step = await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
    request = await waiting_request(world, step)

    await answer_step(world, step, request, choice="accept", actor=CURATOR, key="accept")

    assert world.knowledge.decided[str(source)].kind is CurationDecisionKind.ACCEPT
    assert world.knowledge.checked == [(str(source),)]
