"""Whose messages the agent answers and what the runner does next (threads.md T-6, T-7):
pure tables over synthetic logs, folded by the same function the runner uses."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, HostOfferId, TurnId
from dmw.threads import TurnKind
from dmw.threads.domain.answering import waiting_for_sender
from dmw.threads.domain.entries import HostChangedPayload, ThreadEntry
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import (
    COMPLETE_WORKFLOW,
    Decision,
    NoDecision,
    RequestAgentTurn,
    RequestHumanStep,
    asked_again,
    decide,
)
from dmw.threads.protocol.turns import AgentSessionMode, ProviderContact, TurnOutcome
from tests.threads.log_builder import HOST, OTHER, OUTLINE, LogBuilder, settings

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView, PersonInputs, WorkflowOutline


def _view(log: LogBuilder, *, first_own: int = 1, workflow: bool = True) -> PathView:
    return fold_path(log.entries, OUTLINE if workflow else None, first_own_number=first_own)


def _decide(
    view: PathView,
    outline: WorkflowOutline | None,
    *,
    serves_participants: bool = False,
    person_inputs: PersonInputs = NO_PERSON_INPUTS,
) -> Decision:
    """On a PC's connector unless the test names a server host; no step waits for a person's
    input unless the test names one."""
    return decide(view, outline, person_inputs, serves_participants=serves_participants)


# ---------------------------------------------------------------- whose turn (R2)


def test_every_message_is_a_request_to_the_agent() -> None:
    """F70: no mention needed, and none makes a difference."""
    log = LogBuilder().started(workflow=False).attached()
    asked = log.message("What do you think?")

    decision = _decide(_view(log, workflow=False), None)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.turn_kind is TurnKind.REPLY
    assert [message.number for message in decision.covers] == [asked]
    assert decision.requested_by == HOST


def test_on_a_pc_connector_a_participants_message_waits_for_them() -> None:
    """FR-THREAD-4/7 as amended: no one's agent runs on another person's subscription."""
    log = LogBuilder().started(workflow=False).attached()
    theirs = log.message("Please summarise.", by=OTHER)

    view = _view(log, workflow=False)

    assert isinstance(_decide(view, None), NoDecision)
    assert waiting_for_sender(
        view.uncovered_messages, host=view.host, serves_participants=False
    ) == (theirs,)


def test_a_waiting_participant_does_not_hold_up_the_host() -> None:
    log = LogBuilder().started(workflow=False).attached()
    log.message("Theirs first.", by=OTHER)
    own = log.message("Mine after.")

    decision = _decide(_view(log, workflow=False), None)

    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [own]


def test_on_a_server_host_each_sender_gets_their_own_turn() -> None:
    """Two participants' messages run as two turns, each its sender's (R2's acceptance)."""
    log = LogBuilder().started(workflow=False).attached()
    first = log.message("One.")
    theirs = log.message("Two.", by=OTHER)
    third = log.message("Three.")

    decision = _decide(_view(log, workflow=False), None, serves_participants=True)
    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [first, third]
    assert decision.requested_by == HOST

    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=None, covers=(first, third)))
    decision = _decide(_view(log, workflow=False), None, serves_participants=True)
    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [theirs]
    assert decision.requested_by == OTHER


def test_a_senders_recorded_problem_holds_up_no_one_else() -> None:
    """Sol S2: a participant's reply that could not be prepared doesn't stall the host."""
    log = LogBuilder().started(workflow=False).attached()
    theirs = log.message("A request too large for the window.", by=OTHER)
    log.problem(f"reply:{theirs}")
    own = log.message("A short one.")

    decision = _decide(_view(log, workflow=False), None, serves_participants=True)

    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [own]


def test_after_a_hand_off_the_new_hosts_waiting_messages_run() -> None:
    log = LogBuilder().started(workflow=False).attached()
    theirs = log.message("Please summarise.", by=OTHER)
    log.appended(
        HostChangedPayload(
            kind="host_changed",
            from_user=str(HOST),
            to_user=str(OTHER),
            connector_id=str(ConnectorId.generate()),
            offer_id=str(HostOfferId.generate()),
        )
    )

    decision = _decide(_view(log, workflow=False), None)

    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [theirs]
    assert decision.requested_by == OTHER


def test_without_an_attached_connector_the_agent_waits() -> None:
    log = LogBuilder().started(workflow=False)
    log.message("Hello.")

    assert isinstance(_decide(_view(log, workflow=False), None), NoDecision)


def test_a_log_from_before_f70_means_what_it_meant() -> None:
    """Talk between people recorded before F70 stays unanswered, so going live on an old
    Thread starts no turn nobody asked for; mentions of people and the agent, and the
    Thread's answering policy, are read away."""
    log = LogBuilder().started(workflow=False).attached()
    for number, addressed in ((log.message("A note."), False), (log.message("Asked."), True)):
        recorded = log.entries[number - 1].model_dump(mode="json")
        payload = recorded["payload"] | {
            "addresses_agent": addressed,
            "mentions": [{"kind": "user", "user_id": str(OTHER)}, {"kind": "agent"}],
        }
        log.entries[number - 1] = ThreadEntry.model_validate(recorded | {"payload": payload})
    old_settings = settings().model_dump(mode="json") | {"answering_policy": "every_message"}

    decision = _decide(_view(log, workflow=False), None)

    assert type(settings()).model_validate(old_settings) == settings()
    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [number]


def test_messages_wait_while_a_turn_is_open_then_go_together() -> None:
    log = LogBuilder().started(workflow=False).attached()
    first = log.message("One.")
    turn = TurnId.generate()
    request = log.requested(turn, step_key=None, covers=(first,))
    second = log.message("Two.")
    third = log.message("Three.")

    assert isinstance(_decide(_view(log, workflow=False), None), NoDecision)
    log.finished(turn, request)
    decision = _decide(_view(log, workflow=False), None)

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
    asked = log.message("one")
    turn = TurnId.generate()
    request = log.requested(turn, step_key=None, covers=(asked,))
    log.finished(turn, request, outcome=TurnOutcome.FAILED, contact=contact)

    decision = _decide(_view(log, workflow=False), None)

    assert isinstance(decision, RequestAgentTurn) is released


def test_a_recorded_problem_is_not_tried_again_until_something_changes() -> None:
    log = LogBuilder().started(workflow=False).attached()
    asked = log.message("one")
    log.problem(f"reply:{asked}")

    assert isinstance(_decide(_view(log, workflow=False), None), NoDecision)
    log.message("are you there?")
    assert isinstance(_decide(_view(log, workflow=False), None), RequestAgentTurn)


def test_a_closed_thread_decides_nothing() -> None:
    log = LogBuilder().started(workflow=False).attached()
    log.message("one")
    log.closed()

    assert isinstance(_decide(_view(log, workflow=False), None), NoDecision)


# ---------------------------------------------------------------- Workflows


def test_the_first_automatic_step_starts_when_the_thread_is_live() -> None:
    log = LogBuilder().started(workflow=True)
    assert isinstance(_decide(_view(log), OUTLINE), NoDecision), "no connector yet"
    log.attached()

    decision = _decide(_view(log), OUTLINE)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"


def test_an_automatic_step_hands_over_the_hosts_messages_only() -> None:
    """The step runs on the host's route, so it carries no one else's request (R2)."""
    log = LogBuilder().started(workflow=True)
    own = log.message("Mind the dates.")
    log.message("And the places.", by=OTHER)
    log.attached()

    decision = _decide(_view(log), OUTLINE, serves_participants=True)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"
    assert [message.number for message in decision.covers] == [own]
    assert decision.requested_by is None


def test_an_automatic_step_waits_for_the_inputs_a_person_gives() -> None:
    """F33 and point 8 (built provisionally, awaiting acceptance): a step with a required
    input a person still gives, as module B plans it with what has run, does not start by
    itself; once nothing is left to give, it does. What fills the input is B's plan
    (`tests/threads/preparation/test_person_inputs.py`)."""
    log = LogBuilder().started(workflow=True).attached()
    view = fold_path(log.entries, OUTLINE, first_own_number=1)

    waiting = _decide(view, OUTLINE, person_inputs={"annotate": frozenset({"notes"})})
    assert isinstance(waiting, NoDecision)
    decision = _decide(view, OUTLINE, person_inputs={"annotate": frozenset()})
    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"


def test_human_steps_follow_done_steps_and_on_request_steps_wait() -> None:
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    log.finished(turn, request)

    view = _view(log)
    assert view.step_progress["annotate"].state is StepProgressState.DONE
    decision = _decide(view, OUTLINE)
    assert isinstance(decision, RequestHumanStep)
    assert decision.step_key == "review"

    asked = log.human_step("review")
    log.answered(asked)
    view = _view(log)
    assert view.step_progress["propose"].state is StepProgressState.DUE
    assert isinstance(_decide(view, OUTLINE), NoDecision), "on_request steps never start alone"
    log.message("what next?")
    reply = _decide(_view(log), OUTLINE)
    assert isinstance(reply, RequestAgentTurn)
    assert reply.turn_kind is TurnKind.REPLY


def test_a_required_output_missing_fails_the_step_and_nothing_reruns() -> None:
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate", required=True)
    log.finished(turn, request)

    view = _view(log)

    assert view.step_progress["annotate"].state is StepProgressState.FAILED
    assert isinstance(_decide(view, OUTLINE), NoDecision)


def test_a_step_whose_agent_session_was_gone_is_requested_once_more() -> None:
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate", session=AgentSessionMode.CONTINUE)
    log.finished(
        turn,
        request,
        outcome=TurnOutcome.FAILED,
        contact=ProviderContact.NONE,
        problem_code="agent_session_unavailable",
    )

    decision = _decide(_view(log), OUTLINE)

    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"
    again = TurnId.generate()
    log.finished(
        again,
        log.requested(again, step_key="annotate"),
        outcome=TurnOutcome.FAILED,
        contact=ProviderContact.POSSIBLE,
    )
    assert isinstance(_decide(_view(log), OUTLINE), NoDecision), "a possibly paid failure stays"


def _refused(log: LogBuilder, request: int, turn: TurnId) -> None:
    """The PC refused the turn's session before any provider contact, as it does each time
    it still holds another session of the Thread and agent."""
    log.finished(
        turn,
        request,
        outcome=TurnOutcome.FAILED,
        contact=ProviderContact.NONE,
        problem_code="agent_session_unavailable",
    )


def test_a_step_whose_new_session_is_refused_too_waits_for_a_person() -> None:
    """The cycle of 14 Dec: a PC that refuses every attempt. A refused `continue` earns one
    replacement in a new session (T-5); refused too, the step stops and waits for a
    person's run. A refused new session earns none."""
    log = LogBuilder().started(workflow=True).attached()
    asked = []
    session = AgentSessionMode.CONTINUE
    for _attempt in range(5):
        decision = _decide(_view(log), OUTLINE)
        if not isinstance(decision, RequestAgentTurn):
            break
        asked.append(decision.candidate)
        turn = TurnId.generate()
        _refused(log, log.requested(turn, step_key="annotate", session=session), turn)
        session = AgentSessionMode.FRESH  # what the runner asks for a replacement

    assert asked == ["step:annotate", "step:annotate:fresh"]
    assert _view(log).step_progress["annotate"].state is StepProgressState.FAILED
    fresh = LogBuilder().started(workflow=True).attached()
    first = TurnId.generate()
    _refused(fresh, fresh.requested(first, step_key="annotate"), first)
    assert isinstance(_decide(_view(fresh), OUTLINE), NoDecision)


def test_a_reply_that_fails_without_provider_contact_is_asked_once_more() -> None:
    """T-6 and T-11: the messages come back, the runner asks them once more, then they wait
    for their sender's Try again or next message, which hands them over again."""
    log = LogBuilder().started(workflow=False).attached()
    first = log.message("Who held the benefice?")
    asked = []
    for _attempt in range(5):
        decision = _decide(_view(log, workflow=False), None)
        if not isinstance(decision, RequestAgentTurn):
            break
        asked.append(decision.candidate)
        turn = TurnId.generate()
        covers = tuple(message.number for message in decision.covers)
        _refused(log, log.requested(turn, step_key=None, covers=covers), turn)

    assert asked == [f"reply:{first}", f"reply:{first}"]
    view = _view(log, workflow=False)
    assert [message.number for message in view.uncovered_messages] == [first], "still pending"
    later = log.message("And who before him?")
    decision = _decide(_view(log, workflow=False), None)
    assert isinstance(decision, RequestAgentTurn)
    assert [message.number for message in decision.covers] == [first, later]


def test_a_stop_of_the_ended_turn_stops_the_turn_asked_again() -> None:
    """The Stop shown for the refused turn reaches the one the runner asked again for its
    step, so the cycle ends however the click falls."""
    log = LogBuilder().started(workflow=True).attached()
    refused = TurnId.generate()
    stopped = log.requested(refused, step_key="annotate")
    _refused(log, stopped, refused)
    again = TurnId.generate()
    log.requested(again, step_key="annotate")

    assert asked_again(_view(log), log.entries, stopped) == again
    other = LogBuilder().started(workflow=True).attached()
    other_stopped = other.requested(refused, step_key="annotate")
    _refused(other, other_stopped, refused)
    other.requested(TurnId.generate(), step_key="propose")
    assert asked_again(_view(other), other.entries, other_stopped) is None, "another step"


def test_nothing_runs_at_a_fork() -> None:
    parent = LogBuilder().started(workflow=True)
    parent.message("not yet")
    fork = LogBuilder(entries=list(parent.entries))
    fork.thread_id = parent.thread_id
    fork.forked(f"{parent.thread_id}#2")
    fork.attached()

    view = _view(fork, first_own=3)

    assert view.step_progress["annotate"].state is StepProgressState.DUE
    assert not view.step_progress["annotate"].automatic_eligible
    assert view.uncovered_messages == (), "the parent's messages are not the fork's"
    assert isinstance(_decide(view, OUTLINE), NoDecision)


def test_skipping_every_step_completes_the_workflow() -> None:
    log = LogBuilder().started(workflow=True)
    for key in ("annotate", "review", "propose"):
        log.skipped(key)

    assert _decide(_view(log), OUTLINE) == COMPLETE_WORKFLOW


def test_a_log_that_does_not_fit_the_machines_is_a_defect() -> None:
    log = LogBuilder().started(workflow=False)
    log.finished(TurnId.generate(), 1)

    with pytest.raises(DmwError) as defect:
        _view(log, workflow=False)
    assert defect.value.code is ErrorCode.THREAD_LOG_INVALID


def test_a_run_that_stops_before_agent_steps_starts_none_by_itself() -> None:
    """Spec: O4 of proposal section 0.8 (built provisionally, awaiting Johannes's answer): while
    the Run stops before agent steps, its automatic agent step waits to be run; without the stop,
    the same step starts by itself."""
    stops = settings().model_copy(update={"stop_before_agent_steps": True})
    running = LogBuilder().started(workflow=True).attached()
    stopped = LogBuilder().started(workflow=True, thread_settings=stops).attached()

    assert isinstance(_decide(_view(running), OUTLINE), RequestAgentTurn)
    assert isinstance(_decide(_view(stopped), OUTLINE), NoDecision)
