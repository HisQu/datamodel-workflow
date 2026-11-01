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


# ---------------------------------------------------------------- sends, T-11


def test_a_first_offer_dispatches_and_names_its_frame() -> None:
    decision = decide(_turn(), Offer(PC, 1, resend=False, start_message=START), NOW)
    assert decision.verdict is Verdict.APPLIED
    record = decision.record
    assert (record.state, record.connector_id, record.last_start) == (
        TurnState.DISPATCHED,
        PC,
        START,
    )
    assert record.dispatched_at == NOW


@pytest.mark.parametrize(
    ("turn", "why"),
    [
        (_turn(TurnState.RUNNING, accepted_at=NOW), "the connector answered already"),
        (_turn(TurnState.DISPATCHED, connector_id=OTHER_PC), "it went to another connector"),
        (_turn(attempt=2, connector_id=PC), "a rejection queued the next attempt"),
        (_turn(TurnState.DISPATCHED, completion=_run()), "its result is kept"),
        (_turn(TurnState.CANCELLING), "it is being cancelled"),
    ],
)
def test_a_resend_read_earlier_sends_nothing_once_the_record_moved_on(
    turn: TurnRecord, why: str
) -> None:
    """R4-5: a resend read before a cancel, an acceptance or a requeue sends no `turn.start`."""
    decision = decide(turn, Offer(PC, 1, resend=True, start_message=NEWER_START), NOW)
    assert decision.verdict is Verdict.REFUSED, why


def test_a_resend_before_any_answer_keeps_the_turn_and_names_the_newer_frame() -> None:
    sent = _turn(TurnState.DISPATCHED, dispatched_at=NOW - timedelta(minutes=2))
    decision = decide(sent, Offer(PC, 1, resend=True, start_message=NEWER_START), NOW)
    assert decision.verdict is Verdict.APPLIED
    assert (decision.record.state, decision.record.last_start) == (
        TurnState.DISPATCHED,
        NEWER_START,
    )


# ---------------------------------------------------------------- answers to a start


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


def test_only_an_answer_to_the_newest_start_queues_the_next_attempt() -> None:
    """The refused-attempt replay: a rejection of an earlier `turn.start` moves nothing."""
    sent = _turn(TurnState.DISPATCHED, waiting_for_slot_since=NOW - timedelta(minutes=3))
    older = Requeue(StartReply(PC, 1, OLDER_START), WaitKind.SLOT)
    assert decide(sent, older, NOW).verdict is Verdict.REFUSED
    uncorrelated = Requeue(StartReply(PC, 1, None), WaitKind.SLOT)
    assert decide(sent, uncorrelated, NOW).verdict is Verdict.REFUSED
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


def test_a_claimed_built_in_turn_keeps_its_claim_when_cancelled() -> None:
    claimed = _turn(
        TurnState.DISPATCHED,
        runs_on_server=True,
        connector_id=None,
        lease_token=FencingToken(7),
        lease_expires_at=NOW + timedelta(seconds=20),
    )
    decision = decide(claimed, Cancel("participant", _run()), NOW)
    assert decision.record.state is TurnState.CANCELLING
    assert (decision.record.lease_token, decision.cancel_at) == (FencingToken(7), None)


# ---------------------------------------------------------------- built-in claims (D5)


def _claimed(state: TurnState = TurnState.DISPATCHED, **changes: object) -> TurnRecord:
    lease: dict[str, object] = {
        "lease_token": FencingToken(7),
        "lease_expires_at": NOW - timedelta(seconds=1),
    }
    return _turn(state, runs_on_server=True, connector_id=None, **{**lease, **changes})


def test_only_a_lease_that_ran_out_is_taken_over() -> None:
    """R4-5 P1: a null lease is no claim, and a kept result is delivered, never run again."""
    take_over = Lease(LeaseStep.TAKE_OVER, FencingToken(8), NOW + timedelta(seconds=30))
    taken = decide(_claimed(), take_over, NOW)
    assert (taken.verdict, taken.record.lease_token) == (Verdict.APPLIED, FencingToken(8))
    for held in (
        _claimed(lease_expires_at=NOW + timedelta(seconds=10)),
        _claimed(TurnState.CANCELLING, lease_token=None, lease_expires_at=None),
        _claimed(completion=_run(TurnOutcome.COMPLETED)),
    ):
        assert decide(held, take_over, NOW).verdict is Verdict.REFUSED


def test_a_claim_needs_a_queued_built_in_turn_with_no_result() -> None:
    claim = Lease(LeaseStep.CLAIM, FencingToken(9), NOW + timedelta(seconds=30))
    queued = _turn(runs_on_server=True)
    decision = decide(queued, claim, NOW)
    assert (decision.record.state, decision.record.lease_token) == (
        TurnState.DISPATCHED,
        FencingToken(9),
    )
    cancelled = replace(queued, completion=_run(TurnOutcome.CANCELLED))
    assert decide(cancelled, claim, NOW).verdict is Verdict.REFUSED


def test_a_holder_whose_claim_was_taken_over_keeps_nothing() -> None:
    taken = _claimed(lease_token=FencingToken(8))
    stale = Keep(_run(TurnOutcome.COMPLETED), FromHolder(FencingToken(7)))
    assert decide(taken, stale, NOW).verdict is Verdict.REFUSED
    renew = Lease(LeaseStep.RENEW, FencingToken(7), NOW + timedelta(seconds=30))
    assert decide(taken, renew, NOW).verdict is Verdict.REFUSED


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


def test_a_late_server_end_needs_its_evidence_on_the_record() -> None:
    orphaned = Keep(_run(), ServerEnd(sent_only=True))
    assert decide(_turn(), orphaned, NOW).verdict is Verdict.REFUSED
    accepted = _turn(TurnState.CANCELLING, accepted_at=NOW)
    unknown = Keep(_run(TurnOutcome.CANCELLED), ServerEnd(never_started=True))
    assert decide(accepted, unknown, NOW).verdict is Verdict.REFUSED


def test_only_the_connector_it_was_sent_to_keeps_its_result() -> None:
    result = Keep(_run(TurnOutcome.COMPLETED), FromConnector(OTHER_PC))
    assert decide(_turn(TurnState.RUNNING), result, NOW).verdict is Verdict.REFUSED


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
