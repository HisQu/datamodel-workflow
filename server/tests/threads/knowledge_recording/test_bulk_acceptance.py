"""Spec: #100, #180 (Johannes, 13 Nov 19:58: bulk acceptance is a curator's explicit decision on
selected, checked results; no automatic acceptance policy; an uncertain one stays unresolved). A
bulk decision is one answer a curator gives to chosen results of a batch, each waiting at its
own acceptance step: each step takes it by its own rules and module D's, so a result that may
no longer go with the others stays open and says why, and each decision written carries the
same `bulk` mark, also after an interrupted answer is retried. Each test enters where the
route does (`BatchAcceptances.decide_together`). MongoDB; fictional facts and people only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent
from dmw.data import BulkDecisionRefusal, BulkMark, CurationDecisionKind, InstanceDataFacts
from dmw.kernel.checks import ClaimKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef
from dmw.threads.batches.services.acceptances import bulk_mark
from dmw.threads.knowledge_recording.bulk_acceptances import BulkStepRefusal
from dmw.threads.public.batches import BatchItemState, ChosenAcceptance
from tests.data.knowledge import fictional_facts as fictional
from tests.threads.batch_support import planned_batch, with_entries
from tests.threads.hub_support import connected
from tests.threads.knowledge_recording.acceptance_support import (
    CURATOR,
    accept_workflow,
    recorded_result,
)
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data import DecidedExtraction, ExtractionRecord, ResultKey, ResultReference
    from dmw.kernel.checks import ReasoningProfile
    from dmw.kernel.ids import BatchId, ThreadId, UserId
    from dmw.threads.public.batches import BulkOutcome
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_MODEL: Final = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bd6@" + "2" * 40
"""A fictional data model version the uncertain result is written against."""


def _uncertain(world: World, source: ResultKey, *, output_entry: int) -> ResultKey:
    """Another output of the run that made `source`, with a statement the passage leaves
    ambiguous (R6 `unresolved`)."""
    facts = next(f for f in world.knowledge.recorded if f.key == source)
    statement = {
        "triples": ['<urn:dmw:entity:ada> <http://example.invalid/fictional#name> "Ada" .'],
        "evidence": [
            {"segment": f"{fictional.DOCUMENT}#entry.1", "start": 0, "end": 3, "quote": "Ada"}
        ],
        "note": "",
        "claim": ClaimKind.UNRESOLVED.value,
    }
    data = InstanceDataFacts.model_validate({"model": _MODEL, "statements": [statement]})
    other = facts.model_copy(
        update={
            "output_entry": output_entry,
            "instance_data": data,
            "label_list": None,
            "annotations": (),
            "labels": (),
        }
    )
    world.knowledge.recorded.append(other)
    return other.key


async def _waiting_in_a_batch(
    world: World, sources: Sequence[ResultKey]
) -> tuple[BatchId, list[ChosenAcceptance]]:
    """Each result waiting at its acceptance step in the Run of one item of a batch."""
    steps = [
        await world.threads.knowledge.acceptance_threads.ensure(source, CURATOR)
        for source in sources
    ]
    return await _items_of_a_batch(world, [step.thread_id for step in steps])


async def _items_of_a_batch(
    world: World, runs: Sequence[ThreadId]
) -> tuple[BatchId, list[ChosenAcceptance]]:
    """A batch whose items are these Runs, each waiting for a person, and the steps they
    wait at. The items are linked as the batch's sync links its children, so the test needs
    no connector."""
    async with connected(world):
        batch = await planned_batch(world, await with_entries(world, len(runs)))
    items = world.threads.batches.storage.items
    # The corpus holds the world's own entry too: the items past the Runs stay pending.
    for item, run in zip((await items.all_of(batch.batch_id))[: len(runs)], runs, strict=True):
        changes = {"thread_id": run.value, "state": BatchItemState.WAITING_FOR_HUMAN.value}
        assert await items.update(item, changes, now=datetime.now(UTC)) is not None
    chosen = []
    for run in runs:
        waiting = (await world.threads.runner.load(run)).view.open_human_step
        assert waiting is not None, "the step waits for a person"
        chosen.append(ChosenAcceptance(run, waiting.request_entry))
    return batch.batch_id, chosen


async def _decide(
    world: World,
    batch_id: BatchId,
    chosen: Sequence[ChosenAcceptance],
    choice: str,
    *,
    comment: str | None = None,
    request_key: str = "bulk-1",
    actor: UserId = CURATOR,
) -> BulkOutcome:
    """As the batch page sends it: one request, with the key it keeps for a retry."""
    return await world.threads.batches.acceptances.decide_together(
        batch_id, chosen, choice=choice, comment=comment, actor=actor, request_key=request_key
    )


async def _two_checked(world: World) -> tuple[list[ResultKey], BatchId, list[ChosenAcceptance]]:
    """Two results of one run, each waiting at its acceptance step in a batch's item."""
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    first = await recorded_result(world)
    facts = next(f for f in world.knowledge.recorded if f.key == first)
    second = facts.model_copy(update={"output_entry": 9})
    world.knowledge.recorded.append(second)
    batch_id, chosen = await _waiting_in_a_batch(world, [first, second.key])
    return [first, second.key], batch_id, chosen


async def test_one_decision_decides_what_may_go_together_and_leaves_the_rest_open(
    world: World,
) -> None:
    """Spec: #100, #180 (Johannes, 13 Nov 19:58). The batch's read lists its results waiting
    at their acceptance steps; an uncertain one, and every one for someone who curates none,
    stays open with why, and checking the selection leaves out one that fails its checks.
    One decision given to the chosen results decides those that may go together, each
    marked with the same `bulk`; one that may not is left open with why, still waiting."""
    await accept_workflow(world)
    world.curation.curators.add(CURATOR)
    plain = await recorded_result(world)
    other = next(f for f in world.knowledge.recorded if f.key == plain)
    world.knowledge.recorded.append(other.model_copy(update={"output_entry": 8}))
    second = world.knowledge.recorded[-1].key
    uncertain = _uncertain(world, plain, output_entry=9)
    batch_id, chosen = await _waiting_in_a_batch(world, [plain, second, uncertain])
    bulk = world.threads.knowledge.bulk_acceptances
    runs = [each.thread_id for each in chosen]

    seen = await bulk.of_threads(runs, CURATOR, checked=False)
    assert {str(waiting.result): waiting.refusal for waiting in seen.results} == {
        str(plain): None,
        str(second): None,
        str(uncertain): BulkDecisionRefusal.UNCERTAIN_STATEMENT,
    }
    by_host = await bulk.of_threads(runs[:1], world.host, checked=False)
    assert [waiting.refusal for waiting in by_host.results] == [BulkStepRefusal.NOT_ITS_CURATOR]
    world.knowledge.failing_checks.add(str(second))
    failing = await bulk.of_threads(runs, CURATOR, checked=True)
    assert [w.refusal for w in failing.results if str(w.result) == str(second)] == [
        BulkDecisionRefusal.FAILS_ITS_CHECKS
    ]
    world.knowledge.failing_checks.discard(str(second))

    outcome = await _decide(world, batch_id, chosen, "accept")

    assert outcome.decided == 2
    [left] = outcome.left_open
    assert left.chosen == chosen[2]
    assert left.refusal.details["refusal"] == BulkDecisionRefusal.UNCERTAIN_STATEMENT.value
    marks = {world.knowledge.decided[str(source)].bulk for source in (plain, second)}
    assert marks == {bulk_mark(batch_id, chosen, "bulk-1")}, "one decision, told apart"
    assert world.knowledge.decided[str(plain)].kind is CurationDecisionKind.ACCEPT
    assert str(uncertain) not in world.knowledge.decided, "the uncertain one stays open"
    again = await bulk.of_threads(runs, CURATOR, checked=False)
    assert [str(waiting.result) for waiting in again.results] == [str(uncertain)]


async def test_only_two_or_more_waiting_results_of_the_batch_are_decided_together(
    world: World,
) -> None:
    """Spec: #100: a decision together names two or more waiting results of the batch; one
    result is decided on its own, and a Run outside the batch refuses the whole request,
    before anything is decided."""
    (first, _), batch_id, chosen = await _two_checked(world)
    facts = next(f for f in world.knowledge.recorded if f.key == first)
    outside_result = facts.model_copy(update={"output_entry": 11})
    world.knowledge.recorded.append(outside_result)
    elsewhere = await world.threads.knowledge.acceptance_threads.ensure(outside_result.key, CURATOR)

    for refused_choice in ([chosen[0]], [chosen[0], chosen[0]]):
        with pytest.raises(DmwError) as refused:
            await _decide(world, batch_id, refused_choice, "accept")
        assert refused.value.code is ErrorCode.INVALID_VALUE
    with pytest.raises(DmwError) as outside:
        await _decide(
            world, batch_id, [chosen[0], ChosenAcceptance(elsewhere.thread_id, 1)], "accept"
        )
    assert outside.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert world.knowledge.decided == {}, "nothing is decided"


def _newer_proposal(record: ExtractionRecord) -> ExtractionRecord:
    """A fictional proposal of the same lineage, recorded a minute after `record`."""
    facts = record.facts.model_copy(
        update={"output_entry": 70, "recorded_at": record.facts.recorded_at + timedelta(minutes=1)}
    )
    return record.model_copy(update={"facts": facts})


async def test_a_newer_proposal_landing_before_the_write_leaves_the_result_open(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: accepting a result closes newer proposals of its lineage, which only its own
    decision confirms. One that lands after the result was checked and before module D
    writes the decision refuses it at D's own lineage read: that result stays open, the
    other is decided."""
    (source, other), batch_id, chosen = await _two_checked(world)
    record = await world.knowledge.view(source)
    checks = world.knowledge.require_checks_pass

    async def landing(
        sources: Sequence[ResultReference],
        *,
        answer_key: str | None = None,
        reasoning_profile: ReasoningProfile | None = None,
    ) -> None:
        world.knowledge.lineages[str(source)] = [_newer_proposal(record)]
        await checks(sources, answer_key=answer_key, reasoning_profile=reasoning_profile)

    monkeypatch.setattr(world.knowledge, "require_checks_pass", landing)

    outcome = await _decide(world, batch_id, chosen, "accept")

    [left] = outcome.left_open
    assert left.chosen == chosen[0]
    assert left.refusal.details["refusal"] == BulkDecisionRefusal.CLOSES_OTHER_PROPOSALS.value
    assert str(source) not in world.knowledge.decided, "it stays open"
    assert str(other) in world.knowledge.decided


async def test_a_result_failing_its_checks_after_the_check_is_not_rejected_together(
    world: World,
) -> None:
    """Spec: only results that pass their checks are decided together, rejected as well as
    accepted; one that fails them after the check stays open, while a rejection on its own
    still needs no checks."""
    (source, _), batch_id, chosen = await _two_checked(world)
    world.knowledge.failing_checks.add(str(source))

    outcome = await _decide(world, batch_id, chosen, "reject", comment="Fictional reason.")

    [left] = outcome.left_open
    assert left.refusal.code is ErrorCode.ACCEPTANCE_BLOCKED_BY_CHECKS
    assert str(source) not in world.knowledge.decided, "it stays open"
    await world.threads.conversation.record_human_input(
        chosen[0].thread_id,
        answers_entry=chosen[0].request_entry,
        comment="Fictional reason.",
        choice="reject",
        result=None,
        client_key=f"result-{chosen[0].request_entry}-reject",
        actor=CURATOR,
    )
    assert world.knowledge.decided[str(source)].kind is CurationDecisionKind.REJECT


@pytest.mark.parametrize("on_its_own", [False, True], ids=["retried-together", "retried-alone"])
async def test_an_answer_stopped_between_its_two_writes_is_finished_by_its_retry(
    world: World, monkeypatch: pytest.MonkeyPatch, *, on_its_own: bool
) -> None:
    """Spec: ADR-0026 slice 3a and #100: an answer repeated after a stop finishes the
    decision it made, also after a reload. Module D decided, then the server stopped before
    the Run recorded the answer; the same request again, or the same answer on the result's
    own screen, records it, decides nothing twice, and the decision stays marked as given
    together."""
    (source, _), batch_id, chosen = await _two_checked(world)
    decide = world.knowledge.decide

    async def stopping(
        decided: ResultReference,
        *,
        kind: CurationDecisionKind,
        comment: str,
        curator: UserId,
        answer_key: str | None = None,
        bulk: BulkMark | None = None,
    ) -> DecidedExtraction:
        await decide(
            decided, kind=kind, comment=comment, curator=curator, answer_key=answer_key, bulk=bulk
        )
        stop = "The fictional server stopped."
        raise ConnectionError(stop)

    monkeypatch.setattr(world.knowledge, "decide", stopping)
    with pytest.raises(ConnectionError):
        await _decide(world, batch_id, chosen, "accept")
    monkeypatch.undo()
    decided = world.knowledge.decided[str(source)]

    if on_its_own:
        await world.threads.conversation.record_human_input(
            chosen[0].thread_id,
            answers_entry=chosen[0].request_entry,
            comment=None,
            choice="accept",
            result=None,
            client_key=f"result-{chosen[0].request_entry}-accept",
            actor=CURATOR,
        )
    else:
        assert (await _decide(world, batch_id, chosen, "accept")).decided == len(chosen)

    assert world.knowledge.decided[str(source)] == decided, "decided once"
    assert decided.bulk == bulk_mark(batch_id, chosen, "bulk-1")
    loaded = await world.threads.runner.load(chosen[0].thread_id)
    assert loaded.view.open_human_step is None, "the Run recorded the answer"


async def test_a_decision_counts_only_what_it_decided(world: World) -> None:
    """Spec: #100 (Sol r1 S1): a decision together reports as its own only the results it
    decided. The same request again settles as it did; another decision together, or one
    naming a result its own screen decided first, leaves that result open as decided
    already, and its decision keeps the mark it was written with, or none."""
    (source, other), batch_id, chosen = await _two_checked(world)
    await world.threads.conversation.record_human_input(
        chosen[1].thread_id,
        answers_entry=chosen[1].request_entry,
        comment=None,
        choice="accept",
        result=None,
        client_key=f"result-{chosen[1].request_entry}-accept",
        actor=CURATOR,
    )

    first = await _decide(world, batch_id, chosen, "accept")
    again = await _decide(world, batch_id, chosen, "accept")
    later = await _decide(world, batch_id, chosen, "accept", request_key="bulk-2")

    assert first.decided == again.decided == 1
    assert later.decided == 0
    refusals = [left.refusal.details["refusal"] for left in later.left_open]
    assert refusals == [BulkDecisionRefusal.RESULT_DECIDED.value] * 2
    assert world.knowledge.decided[str(source)].bulk == bulk_mark(batch_id, chosen, "bulk-1")
    assert world.knowledge.decided[str(other)].bulk is None, "decided on its own screen"


_CHOICE_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Choose a fictional way on",
            "description": "A person chooses.",
            "instructions": "Choose.",
            "inputs": {},
            "response": {
                "kind": "choice",
                "options": [
                    {"key": "accept", "label": "Accept"},
                    {"key": "reject", "label": "Reject"},
                ],
            },
        },
    }
)


async def test_only_result_acceptance_steps_take_a_decision_together(world: World) -> None:
    """Spec: #100 (Sol r1 S3): a decision together decides results. Runs waiting at
    another step that offers the same choices stay open, and nothing is answered."""
    proposal = Proposal(world)
    choose = await proposal.add(_CHOICE_STEP)
    shipped = VersionRef.parse(await proposal.add(workflow([use("choose", choose)])))
    await proposal.merge()
    runs = []
    for key in ("first", "second"):
        started = await world.threads.starts.start(
            project_id=world.project_id,
            title="A fictional run",
            workflow=shipped,
            bindings=world.bindings,
            settings=world.settings(),
            actor=world.host,
            client_key=f"choice-{key}",
        )
        runs.append(started.thread.thread_id)
    batch_id, chosen = await _items_of_a_batch(world, runs)

    # As their host, who may answer them: only the step's own rule refuses (Sol r2).
    outcome = await _decide(world, batch_id, chosen, "accept", actor=world.host)

    assert outcome.decided == 0
    assert {left.refusal.code for left in outcome.left_open} == {ErrorCode.OUTPUT_INVALID}
    for run in runs:
        assert (await world.threads.runner.load(run)).view.open_human_step is not None
