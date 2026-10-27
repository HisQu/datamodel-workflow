"""When the agent answers and what the runner does next (threads.md T-6, T-7): pure tables
over synthetic logs, folded by the same function the runner uses."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads import AnsweringPolicy, TurnKind
from dmw.threads.domain.answering import (
    UncoveredMessage,
    addresses_agent,
    counts_for_policy,
)
from dmw.threads.domain.entries import AgentMention, UserMention
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import (
    CompleteWorkflow,
    NoDecision,
    RequestAgentTurn,
    RequestHumanStep,
    decide,
)
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from tests.threads.log_builder import HOST, OTHER, OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView


def _view(log: LogBuilder, *, first_own: int = 1, workflow: bool = True) -> PathView:
    return fold_path(log.entries, OUTLINE if workflow else None, first_own_number=first_own)


# ---------------------------------------------------------------- answering policy


@pytest.mark.parametrize(
    ("text", "mention", "expected"),
    [
        ("What do you think?", False, False),
        ("@agent annotate this, please", False, True),
        ("@AGENT annotate", False, True),
        ("No mention, but an agent mention object", True, True),
        ("Ask @someone else", False, False),
    ],
)
def test_a_message_addresses_the_agent_by_mention_or_text(
    text: str, *, mention: bool, expected: bool
) -> None:
    mentions = (
        (AgentMention(kind="agent"),)
        if mention
        else (UserMention(kind="user", user_id=str(OTHER)),)
    )
    assert addresses_agent(text, mentions, agent_mention="@agent") is expected


@pytest.mark.parametrize(
    ("policy", "addressed", "counts"),
    [
        (AnsweringPolicy.ADDRESSED_OR_STEP_DUE, True, True),
        (AnsweringPolicy.ADDRESSED_OR_STEP_DUE, False, False),
        (AnsweringPolicy.EVERY_MESSAGE, True, True),
        (AnsweringPolicy.EVERY_MESSAGE, False, True),
    ],
)
def test_policy_table(policy: AnsweringPolicy, *, addressed: bool, counts: bool) -> None:
    message = UncoveredMessage(
        number=3, author_user_id=str(HOST), text="x", addresses_agent=addressed
    )
    assert counts_for_policy(message, policy) is counts


# ---------------------------------------------------------------- free Threads


def test_talk_between_humans_causes_no_model_call() -> None:
    log = LogBuilder().started(workflow=False).attached()
    log.message("Shall we look at entry one?")
    log.message("Yes, later.", by=OTHER)

    assert isinstance(decide(_view(log, workflow=False), None), NoDecision)


def test_an_addressed_message_gives_a_reply_turn_covering_it() -> None:
    log = LogBuilder().started(workflow=False).attached()
    log.message("Background chat.")
    addressed = log.message("@agent please summarise", by=OTHER)

    decision = decide(_view(log, workflow=False), None)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.turn_kind is TurnKind.REPLY
    assert [message.number for message in decision.covers] == [addressed]


def test_without_an_attached_connector_the_agent_waits() -> None:
    log = LogBuilder().started(workflow=False)
    log.message("@agent hello")

    assert isinstance(decide(_view(log, workflow=False), None), NoDecision)


def test_every_message_policy_answers_unaddressed_messages() -> None:
    log = LogBuilder().started(workflow=False).attached()
    log.settings_changed(AnsweringPolicy.EVERY_MESSAGE)
    log.message("No mention at all.")

    assert isinstance(decide(_view(log, workflow=False), None), RequestAgentTurn)


def test_messages_wait_while_a_turn_is_open_then_go_together() -> None:
    log = LogBuilder().started(workflow=False).attached()
    first = log.message("@agent one")
    turn = TurnId.generate()
    request = log.requested(turn, step_key=None, covers=(first,))
    second = log.message("@agent two")
    third = log.message("@agent three", by=OTHER)

    assert isinstance(decide(_view(log, workflow=False), None), NoDecision)
    log.finished(turn, request)
    decision = decide(_view(log, workflow=False), None)

    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [second, third]


@pytest.mark.parametrize(
    ("contact", "released"),
    [(ProviderContact.NONE, True), (ProviderContact.POSSIBLE, False)],
)
def test_covered_messages_come_back_only_if_nothing_was_paid(
    contact: ProviderContact, *, released: bool
) -> None:
    log = LogBuilder().started(workflow=False).attached()
    asked = log.message("@agent one")
    turn = TurnId.generate()
    request = log.requested(turn, step_key=None, covers=(asked,))
    log.finished(turn, request, outcome=TurnOutcome.FAILED, contact=contact)

    decision = decide(_view(log, workflow=False), None)

    assert isinstance(decision, RequestAgentTurn) is released


def test_a_recorded_problem_is_not_tried_again_until_something_changes() -> None:
    log = LogBuilder().started(workflow=False).attached()
    asked = log.message("@agent one")
    log.problem(f"reply:{asked}")

    assert isinstance(decide(_view(log, workflow=False), None), NoDecision)
    log.message("@agent are you there?")
    assert isinstance(decide(_view(log, workflow=False), None), RequestAgentTurn)


def test_a_closed_thread_decides_nothing() -> None:
    log = LogBuilder().started(workflow=False).attached()
    log.message("@agent one")
    log.closed()

    assert isinstance(decide(_view(log, workflow=False), None), NoDecision)


# ---------------------------------------------------------------- Workflows


def test_the_first_automatic_step_starts_when_the_thread_is_live() -> None:
    log = LogBuilder().started(workflow=True)
    assert isinstance(decide(_view(log), OUTLINE), NoDecision), "no connector yet"
    log.attached()

    decision = decide(_view(log), OUTLINE)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"


def test_an_automatic_step_waits_for_the_inputs_a_person_gives() -> None:
    """F33 and point 8 (built provisionally, awaiting acceptance): a step with a required
    input a person gives does not start by itself until the start gave it."""
    (annotate, *rest) = OUTLINE.steps
    outline = replace(OUTLINE, steps=(replace(annotate, asks_person=frozenset({"notes"})), *rest))

    log = LogBuilder().started(workflow=True).attached()
    view = fold_path(log.entries, outline, first_own_number=1)
    assert isinstance(decide(view, outline), NoDecision)

    given = LogBuilder().started(workflow=True, input_values={"annotate.notes": "Fictional notes"})
    given.attached()
    decision = decide(fold_path(given.entries, outline, first_own_number=1), outline)
    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"


def test_human_steps_follow_done_steps_and_on_request_steps_wait() -> None:
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    log.finished(turn, request)

    view = _view(log)
    assert view.step_progress["annotate"].state is StepProgressState.DONE
    decision = decide(view, OUTLINE)
    assert isinstance(decision, RequestHumanStep)
    assert decision.step_key == "review"

    asked = log.human_step("review")
    log.answered(asked)
    view = _view(log)
    assert view.step_progress["propose"].state is StepProgressState.DUE
    assert isinstance(decide(view, OUTLINE), NoDecision), "on_request steps never start alone"
    log.message("@agent what next?")
    reply = decide(_view(log), OUTLINE)
    assert isinstance(reply, RequestAgentTurn)
    assert reply.turn_kind is TurnKind.REPLY


def test_a_required_output_missing_fails_the_step_and_nothing_reruns() -> None:
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate", required=True)
    log.finished(turn, request)

    view = _view(log)

    assert view.step_progress["annotate"].state is StepProgressState.FAILED
    assert isinstance(decide(view, OUTLINE), NoDecision)


def test_a_step_whose_agent_session_was_gone_is_requested_once_more() -> None:
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    log.finished(
        turn,
        request,
        outcome=TurnOutcome.FAILED,
        contact=ProviderContact.NONE,
        problem_code="agent_session_unavailable",
    )

    decision = decide(_view(log), OUTLINE)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"
    again = TurnId.generate()
    log.finished(
        again,
        log.requested(again, step_key="annotate"),
        outcome=TurnOutcome.FAILED,
        contact=ProviderContact.POSSIBLE,
    )
    assert isinstance(decide(_view(log), OUTLINE), NoDecision), "a possibly paid failure stays"


def test_nothing_runs_at_a_fork() -> None:
    parent = LogBuilder().started(workflow=True)
    parent.message("@agent not yet")
    fork = LogBuilder(entries=list(parent.entries))
    fork.thread_id = parent.thread_id
    fork.forked(f"{parent.thread_id}#2")
    fork.attached()

    view = _view(fork, first_own=3)

    assert view.step_progress["annotate"].state is StepProgressState.DUE
    assert not view.step_progress["annotate"].automatic_eligible
    assert view.uncovered_messages == (), "the parent's messages are not the fork's"
    assert isinstance(decide(view, OUTLINE), NoDecision)


def test_skipping_every_step_completes_the_workflow() -> None:
    log = LogBuilder().started(workflow=True)
    for key in ("annotate", "review", "propose"):
        log.skipped(key)

    assert isinstance(decide(_view(log), OUTLINE), CompleteWorkflow)


def test_a_log_that_does_not_fit_the_machines_is_a_defect() -> None:
    log = LogBuilder().started(workflow=False)
    log.finished(TurnId.generate(), 1)

    with pytest.raises(DmwError) as defect:
        _view(log, workflow=False)
    assert defect.value.code is ErrorCode.THREAD_LOG_INVALID
