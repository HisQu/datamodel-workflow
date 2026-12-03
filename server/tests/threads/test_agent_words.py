"""Spec (D-4; Johannes, 2 Dec 17:22: "Redacted and bounded (Recommended)"): a Run shows the
agent's own failure words beside DMW's cause, with every configured secret pattern redacted and at most
`AGENT_MESSAGE_MAXIMUM` characters. That holds for the words a connector reports now and for
the words connectors of 21 Oct to 15 Nov stored unchecked in log entries, which are never
rewritten: the log's read screens them again, and screening twice changes nothing."""

from __future__ import annotations

from typing import Final

from dmw.kernel.config import load_settings
from dmw.kernel.ids import ProjectId, TurnId
from dmw.kernel.problem_causes import AGENT_MESSAGE_MAXIMUM
from dmw.threads.domain.turn_entries import RecordedProblem, TurnFinishedPayload
from dmw.threads.persistence.entries import stored_entry
from dmw.threads.protocol.turns import TurnOutcome
from dmw.threads.protocol.values import Problem
from dmw.threads.screening import SecretScreening
from tests.threads.log_builder import LogBuilder

SCREENING: Final = SecretScreening(
    load_settings(local_configuration_file=None).threads.secret_patterns
)
FICTIONAL_KEY: Final = "sk-proj-" + "F1ct10nalKeyF1ct10nalKey"
WORDS: Final = f"Request refused for key {FICTIONAL_KEY}; try again after 09:00."
SCREENED: Final = "Request refused for key [redacted: openai_key]; try again after 09:00."


def _reported(details: dict[str, object]) -> Problem:
    return Problem.model_validate(
        {
            "type": "urn:dmw:error:agent_failed",
            "title": "Agent failed",
            "status": 502,
            "detail": "The agent stopped with an error.",
            "instance": "urn:dmw:connector-message:0192f0d0-0000-7000-8000-000000000001",
            "code": "agent_failed",
            "request_id": "0192f0d0-0000-7000-8000-000000000001",
            "details": details,
        }
    )


def test_the_words_a_connector_reports_enter_the_log_redacted() -> None:
    recorded = RecordedProblem.of_reported(
        _reported({"reason": "error", "agent_message": WORDS}), SCREENING
    )

    assert recorded.details == {"reason": "error", "agent_message": SCREENED}


def test_words_longer_than_the_bound_are_cut_to_it() -> None:
    screened = SCREENING.screen_agent_words({"agent_message": "a" * (AGENT_MESSAGE_MAXIMUM + 500)})

    assert screened == {"agent_message": "a" * AGENT_MESSAGE_MAXIMUM}


def test_screening_screened_words_again_changes_nothing() -> None:
    once = SCREENING.screen_agent_words({"reason": "error", "agent_message": WORDS})

    assert SCREENING.screen_agent_words(once) == once


def test_a_problem_without_the_agent_words_keeps_its_details() -> None:
    details = {"reason": "usage_limit", "limit": "five_hour"}

    assert SCREENING.screen_agent_words(details) == details


def test_an_entry_stored_with_unchecked_words_reads_them_screened() -> None:
    """A connector of 21 Oct to 15 Nov put the words into the log as the agent said them."""
    log = LogBuilder().started(workflow=False)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=None), outcome=TurnOutcome.FAILED)
    stored = stored_entry(
        log.entries[-1],
        project_id=ProjectId.generate(),
        idempotency_key=None,
        search_text=None,
        turn_id=turn,
    )
    problem = stored.payload["problem"]
    assert isinstance(problem, dict)
    unchecked = stored.model_copy(
        update={
            "payload": {
                **stored.payload,
                "problem": {**problem, "details": {"agent_message": WORDS + "x" * 2000}},
            }
        }
    )

    payload = unchecked.screened(SCREENING).entry().payload

    assert isinstance(payload, TurnFinishedPayload)
    assert payload.problem is not None
    words = payload.problem.details["agent_message"]
    assert isinstance(words, str)
    assert FICTIONAL_KEY not in words
    assert len(words) == AGENT_MESSAGE_MAXIMUM
