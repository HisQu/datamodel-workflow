"""Spec: threads.md, Turn and T-11; ADR-0026 option A and D5; the turn-status design
Johannes accepted on 1 Nov (docs/sources/johannes-intent-2026-10-26.md, about 23:15), with
the orchestrator's Q-5 and Q-6. One rule set decides every write of a turn record: a result
is kept first and blocks every start; the final state and the entry's number are one write;
a null lease is no claim; an answer to an older `turn.start` moves nothing. Pure, with
fictional IDs."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from dmw.kernel.fencing import FencingToken
from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, TurnId, UserId
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.thread_status import WaitKind
from dmw.threads.domain.tool_turn_entries import ToolRunOutcome
from dmw.threads.domain.turn_control import (
    Accept,
    Cancel,
    FinalRejection,
    Finish,
    FromConnector,
    FromHolder,
    Keep,
    Lease,
    LeaseStep,
    Offer,
    Requeue,
    ServerEnd,
    StartReply,
    TurnCommand,
    Verdict,
    decide,
)
from dmw.threads.domain.turn_record import TurnRecord
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.services.turns.turn_results import EMPTY_USAGE

NOW = datetime(2026, 11, 1, 23, 30, tzinfo=UTC)
PC = ConnectorId(uuid.UUID("019a4000-0000-7000-8000-0000000000a1"))
OTHER_PC = ConnectorId(uuid.UUID("019a4000-0000-7000-8000-0000000000a2"))
START = "019a4000-0000-7000-8000-0000000000b1"
OLDER_START = "019a4000-0000-7000-8000-0000000000b0"
NEWER_START = "019a4000-0000-7000-8000-0000000000b2"
LATER = NOW + timedelta(seconds=30)


def _turn(state: TurnState = TurnState.QUEUED, **changes: object) -> TurnRecord:
    turn = TurnRecord(
        turn_id=TurnId(uuid.UUID("019a4000-0000-7000-8000-000000000001")),
        thread_id=ThreadId(uuid.UUID("019a4000-0000-7000-8000-000000000002")),
        project_id=ProjectId(uuid.UUID("019a4000-0000-7000-8000-000000000003")),
        request_entry=4,
        host=UserId(uuid.UUID("019a4000-0000-7000-8000-000000000004")),
        state=state,
        attempt=1,
        connector_id=None if state is TurnState.QUEUED else PC,
        session_key=None,
        session_mode=None,
        runs_on_server=False,
        created_at=NOW - timedelta(minutes=5),
        dispatched_at=None,
        accepted_at=None,
        finished_entry=None,
        cancel_reason=None,
        updated_at=NOW - timedelta(minutes=5),
        lease_token=None,
        lease_expires_at=None,
        revision=3,
        last_start=None if state is TurnState.QUEUED else START,
    )
    return replace(turn, **changes)  # type: ignore[arg-type]  # a test's own fields


def _claimed(state: TurnState = TurnState.DISPATCHED, **changes: object) -> TurnRecord:
    """A built-in turn claimed with token 7, whose lease ran out a second ago."""
    lease: dict[str, object] = {
        "lease_token": FencingToken(7),
        "lease_expires_at": NOW - timedelta(seconds=1),
    }
    return _turn(state, runs_on_server=True, connector_id=None, **{**lease, **changes})


def _run(outcome: TurnOutcome = TurnOutcome.FAILED) -> ToolRunOutcome:
    return ToolRunOutcome(
        outcome=outcome,
        outputs={},
        runtime=None,
        memoized=False,
        usage=EMPTY_USAGE,
        provider_contact=ProviderContact.CONFIRMED,
        problem=None,
        connector_id=None,
        started_at=None,
        finished_at=None,
        reported_by="server",
        input_files={},
    )


def _contact(turn: TurnRecord) -> ProviderContact | None:
    return turn.completion.provider_contact if turn.completion is not None else None


_RESEND = Offer(PC, 1, resend=True, start_message=NEWER_START)
_TAKE_OVER = Lease(LeaseStep.TAKE_OVER, FencingToken(8), LATER)


@pytest.mark.parametrize(
    ("turn", "command"),
    [
        pytest.param(_turn(TurnState.RUNNING, accepted_at=NOW), _RESEND, id="resend-answered"),
        pytest.param(
            _turn(TurnState.DISPATCHED, connector_id=OTHER_PC), _RESEND, id="resend-moved"
        ),
        pytest.param(_turn(attempt=2, connector_id=PC), _RESEND, id="resend-requeued"),
        pytest.param(_turn(TurnState.DISPATCHED, completion=_run()), _RESEND, id="resend-kept"),
        pytest.param(_turn(TurnState.CANCELLING), _RESEND, id="resend-cancelling"),
        pytest.param(
            _turn(TurnState.DISPATCHED),
            Requeue(StartReply(PC, 1, OLDER_START), WaitKind.SLOT),
            id="rejection-of-an-older-start",
        ),
        pytest.param(
            _turn(TurnState.DISPATCHED),
            Requeue(StartReply(PC, 1, None), WaitKind.SLOT),
            id="rejection-naming-no-start",
        ),
        pytest.param(_claimed(lease_expires_at=LATER), _TAKE_OVER, id="take-over-a-live-lease"),
        pytest.param(
            _claimed(TurnState.CANCELLING, lease_token=None, lease_expires_at=None),
            _TAKE_OVER,
            id="take-over-a-null-lease",
        ),
        pytest.param(_claimed(completion=_run()), _TAKE_OVER, id="take-over-a-kept-result"),
        pytest.param(
            _claimed(lease_token=FencingToken(9)), _TAKE_OVER, id="take-over-with-an-older-token"
        ),
        pytest.param(
            _turn(runs_on_server=True, completion=_run(TurnOutcome.CANCELLED)),
            Lease(LeaseStep.CLAIM, FencingToken(9), LATER),
            id="claim-a-cancelled-turn",
        ),
        pytest.param(
            _claimed(lease_token=FencingToken(8)),
            Keep(_run(TurnOutcome.COMPLETED), FromHolder(FencingToken(7))),
            id="keep-by-a-superseded-holder",
        ),
        pytest.param(
            _claimed(lease_token=FencingToken(8), completion=_run()),
            Keep(_run(TurnOutcome.COMPLETED), FromHolder(FencingToken(7))),
            id="keep-by-a-superseded-holder-after-the-result",
        ),
        pytest.param(
            _claimed(lease_token=FencingToken(8)),
            Lease(LeaseStep.RENEW, FencingToken(7), LATER),
            id="renew-by-a-superseded-holder",
        ),
        pytest.param(
            _turn(TurnState.RUNNING),
            Keep(_run(TurnOutcome.COMPLETED), FromConnector(OTHER_PC)),
            id="result-from-another-connector",
        ),
        pytest.param(_turn(), Keep(_run(), ServerEnd(sent_only=True)), id="orphan-never-sent"),
        pytest.param(
            _turn(TurnState.RUNNING), Keep(_run(), ServerEnd(unanswered=True)), id="unsent-taken"
        ),
        pytest.param(
            _turn(TurnState.CANCELLING, accepted_at=NOW),
            Keep(_run(TurnOutcome.CANCELLED), ServerEnd(never_started=True)),
            id="unknown-answer-after-an-acceptance",
        ),
    ],
)
def test_a_command_the_record_no_longer_allows_writes_nothing(
    turn: TurnRecord, command: TurnCommand
) -> None:
    """R4-5: a resend read before a cancel, an acceptance or a requeue sends nothing, and a
    null lease is no claim. The refused-attempt replay: an answer to an older start moves
    nothing. ADR-0026 option A: a holder whose claim was taken over keeps nothing. A server
    end needs its evidence on the record."""
    assert decide(turn, command, NOW).verdict is Verdict.REFUSED


# ---------------------------------------------------------------- sends and their answers


@pytest.mark.parametrize(
    ("turn", "offer"),
    [
        (_turn(), Offer(PC, 1, resend=False, start_message=NEWER_START)),
        (_turn(TurnState.DISPATCHED), _RESEND),
    ],
    ids=["first", "again before an answer"],
)
def test_an_offer_dispatches_and_names_its_frame(turn: TurnRecord, offer: Offer) -> None:
    decision = decide(turn, offer, NOW)
    record = decision.record
    assert decision.verdict is Verdict.APPLIED
    assert (record.state, record.connector_id, record.last_start, record.dispatched_at) == (
        TurnState.DISPATCHED,
        PC,
        NEWER_START,
        NOW,
    )


def test_an_acceptance_runs_the_turn_and_ends_its_wait() -> None:
    waiting = _turn(TurnState.DISPATCHED, waiting_for_slot_since=NOW - timedelta(minutes=3))
    decision = decide(waiting, Accept(PC, 1), NOW)
    assert (decision.verdict, decision.record.state) == (Verdict.APPLIED, TurnState.RUNNING)
    assert (decision.record.accepted_at, decision.record.wait) == (NOW, None)


@pytest.mark.parametrize(
    "turn",
    [
        _turn(TurnState.DISPATCHED, completion=_run(TurnOutcome.CANCELLED)),
        _turn(TurnState.CANCELLING),
        _turn(TurnState.FAILED, finished_entry=9),
    ],
)
def test_an_acceptance_after_the_result_or_a_cancel_starts_nothing_and_cancels(
    turn: TurnRecord,
) -> None:
    """R1-3 P1: a turn accepted after its result was decided gets `turn.cancel`."""
    decision = decide(turn, Accept(PC, 1), NOW)
    assert (decision.verdict, decision.record.state) == (Verdict.UNCHANGED, turn.state)
    assert decision.cancel_at == PC


def test_a_retriable_answer_to_the_newest_start_queues_the_next_attempt() -> None:
    sent = _turn(TurnState.DISPATCHED, waiting_for_slot_since=NOW - timedelta(minutes=3))
    decision = decide(sent, Requeue(StartReply(PC, 1, START), WaitKind.SLOT), NOW)
    assert (decision.record.state, decision.record.attempt) == (TurnState.QUEUED, 2)
    assert decision.record.waiting_for_slot_since == NOW - timedelta(minutes=3), "since first"


def test_a_final_rejection_keeps_a_failure_that_contacted_no_provider() -> None:
    sent = _turn(TurnState.DISPATCHED)
    decision = decide(sent, Keep(_run(), FinalRejection(StartReply(PC, 1, START))), NOW)
    assert decision.verdict is Verdict.APPLIED
    assert decision.record.state is TurnState.DISPATCHED, "final only after its entry"
    assert _contact(decision.record) is ProviderContact.NONE


# ---------------------------------------------------------------- cancel


@pytest.mark.parametrize("attempt", [1, 2], ids=["never sent", "queued again after a rejection"])
def test_a_queued_cancel_keeps_its_result_and_blocks_every_send(attempt: int) -> None:
    """M3 and Q-6: a queued turn's cancel is the server's `cancelled`, `none`; R1-3: decided
    on the same record as any send, so a dispatch after it sends nothing."""
    queued = _turn(attempt=attempt)
    decision = decide(queued, Cancel("participant", _run(TurnOutcome.CANCELLED)), NOW)
    assert decision.verdict is Verdict.APPLIED
    assert decision.record.state is TurnState.QUEUED, "final only after its entry"
    assert _contact(decision.record) is ProviderContact.NONE
    offer = Offer(PC, attempt, resend=False, start_message=START)
    assert decide(decision.record, offer, NOW).verdict is Verdict.REFUSED


def test_a_sent_turn_is_cancelled_at_its_connector() -> None:
    decision = decide(_turn(TurnState.RUNNING), Cancel("participant", _run()), NOW)
    assert (decision.record.state, decision.cancel_at) == (TurnState.CANCELLING, PC)
    assert decision.record.connector_id == PC, "never cleared: the cancel's route"


def test_a_stop_holds_when_the_turn_fails_unpaid_meanwhile() -> None:
    """A person's Stop decides: a turn being cancelled whose connector then reports a failure
    before any provider contact (its session refused) ends `cancelled`, so the runner asks
    nothing again by itself; a failure that may have cost stays one."""
    stopping = decide(_turn(TurnState.RUNNING), Cancel("participant", _run()), NOW).record
    refused = _run().model_copy(update={"provider_contact": ProviderContact.NONE})
    kept = decide(stopping, Keep(refused, FromConnector(PC)), NOW).record.completion
    assert kept is not None
    assert kept.outcome is TurnOutcome.CANCELLED
    paid = decide(stopping, Keep(_run(), FromConnector(PC)), NOW).record.completion
    assert paid is not None
    assert paid.outcome is TurnOutcome.FAILED


def test_a_claimed_built_in_turn_keeps_its_claim_when_cancelled() -> None:
    claimed = _claimed(lease_expires_at=LATER)
    decision = decide(claimed, Cancel("participant", _run()), NOW)
    assert decision.record.state is TurnState.CANCELLING
    assert (decision.record.lease_token, decision.cancel_at) == (FencingToken(7), None)


# ---------------------------------------------------------------- built-in claims (D5)


@pytest.mark.parametrize(
    ("turn", "step"),
    [(_turn(runs_on_server=True), LeaseStep.CLAIM), (_claimed(), LeaseStep.TAKE_OVER)],
    ids=["claim a queued turn", "take over a lease that ran out"],
)
def test_a_claim_holds_the_turn_with_the_new_token(turn: TurnRecord, step: LeaseStep) -> None:
    decision = decide(turn, Lease(step, FencingToken(9), LATER), NOW)
    record = decision.record
    assert (decision.verdict, record.state) == (Verdict.APPLIED, TurnState.DISPATCHED)
    assert (record.lease_token, record.lease_expires_at) == (FencingToken(9), LATER)


# ---------------------------------------------------------------- the kept result


def test_the_first_kept_result_wins() -> None:
    running = _turn(TurnState.RUNNING)
    first = decide(running, Keep(_run(TurnOutcome.COMPLETED), FromConnector(PC)), NOW)
    second = decide(first.record, Keep(_run(), ServerEnd()), NOW)
    assert second.verdict is Verdict.UNCHANGED
    kept = second.record.completion
    assert kept is not None
    assert kept.outcome is TurnOutcome.COMPLETED


@pytest.mark.parametrize(
    ("turn", "end", "contact"),
    [
        (_turn(), ServerEnd(), ProviderContact.NONE),
        (_turn(attempt=2), ServerEnd(), ProviderContact.NONE),
        (_turn(TurnState.DISPATCHED), ServerEnd(), ProviderContact.POSSIBLE),
        (_turn(TurnState.CANCELLING), ServerEnd(never_started=True), ProviderContact.NONE),
        (
            _turn(TurnState.CANCELLING, accepted_at=NOW - timedelta(minutes=1)),
            ServerEnd(),
            ProviderContact.POSSIBLE,
        ),
    ],
)
def test_the_server_decides_contact_from_the_record_it_writes_on(
    turn: TurnRecord, end: ServerEnd, contact: ProviderContact
) -> None:
    """R1-3 P2: `none` only where no start the connector could run went out."""
    decision = decide(turn, Keep(_run(), end), NOW)
    assert decision.verdict is Verdict.APPLIED
    assert _contact(decision.record) is contact


# ---------------------------------------------------------------- the final write


@pytest.mark.parametrize(
    ("turn", "outcome", "by_server", "final"),
    [
        (_turn(), TurnOutcome.FAILED, True, TurnState.FAILED),
        (_turn(TurnState.DISPATCHED), TurnOutcome.FAILED, True, TurnState.FAILED),
        (_turn(), TurnOutcome.CANCELLED, True, TurnState.CANCELLED),
        (_turn(TurnState.DISPATCHED), TurnOutcome.COMPLETED, False, TurnState.COMPLETED),
        (_turn(TurnState.CANCELLING), TurnOutcome.COMPLETED, False, TurnState.COMPLETED),
        (_turn(TurnState.RUNNING), TurnOutcome.CANCELLED, False, TurnState.CANCELLED),
    ],
)
def test_one_write_stores_the_final_state_with_its_entry(
    turn: TurnRecord,
    outcome: TurnOutcome,
    by_server: bool,  # noqa: FBT001 - a table column
    final: TurnState,
) -> None:
    """Inherited P2: nothing is final without its pointer. N1: a turn the server ends
    unstarted fails directly."""
    kept = replace(turn, completion=_run(outcome), awaiting_approval=True)
    decision = decide(kept, Finish(12, outcome, by_server=by_server), NOW)
    record = decision.record
    assert (record.state, record.finished_entry, record.completion) == (final, 12, None)
    assert record.awaiting_approval is False


def test_a_final_record_stored_without_its_entry_gets_the_entry_only() -> None:
    """S5: a record a stop left final without its pointer keeps its state."""
    legacy = _turn(TurnState.CANCELLED, revision=None)
    decision = decide(legacy, Finish(12, TurnOutcome.CANCELLED, by_server=True), NOW)
    assert (decision.record.state, decision.record.finished_entry) == (TurnState.CANCELLED, 12)
    again = decide(decision.record, Finish(12, TurnOutcome.CANCELLED, by_server=True), NOW)
    assert again.verdict is Verdict.UNCHANGED
