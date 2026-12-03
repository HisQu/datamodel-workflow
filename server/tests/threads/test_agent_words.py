"""Spec (D-4; Johannes, 2 Dec 17:22: "Redacted and bounded (Recommended)"): a Run shows the agent's
own failure words beside DMW's cause, with every configured secret pattern redacted and at most
`AGENT_MESSAGE_MAXIMUM` characters. That holds for the words a connector reports now and for the
words connectors of 21 Oct to 15 Nov stored unchecked in log entries, which are never rewritten:
the log's read screens them again, and screening twice changes nothing."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.accounts.domain.credentials import SecretToken, TokenPurpose
from dmw.kernel.config import load_settings
from dmw.kernel.config.threads import SecretPatternSetting
from dmw.kernel.ids import ProjectId, TurnId
from dmw.kernel.problem_causes import AGENT_MESSAGE_MAXIMUM
from dmw.threads.connector_hub.turn_messages import error_from_problem
from dmw.threads.domain.turn_entries import RecordedProblem, TurnFinishedPayload
from dmw.threads.domain.turn_record import screened_completion
from dmw.threads.persistence.entries import stored_entry
from dmw.threads.persistence.former_problems import upcast_problem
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


@pytest.mark.parametrize("purpose", list(TokenPurpose))
def test_every_token_family_accounts_issues_is_redacted(purpose: TokenPurpose) -> None:
    """Sol round 1, P1-1: a join link's token was missed. The connector's list holds the same
    families (`connector/test/logging/redaction.test.ts`)."""
    token = SecretToken.issue(purpose).value

    screened = SCREENING.screen_agent_words({"agent_message": f"Joined with {token} today."})

    assert screened == {"agent_message": "Joined with [redacted: dmw_token] today."}


@pytest.mark.parametrize(
    ("detail", "shown"),
    [
        (
            f'The agent stopped with an error. The agent said: "{WORDS}"',
            "The agent stopped with an error.",
        ),
        (
            f'The agent refused the session (ENOENT). The agent said: "{WORDS}" It ran the tested '
            "Codex 0.63. The PC's owner can check the agent on the PC's page, then run the step "
            "again.",
            "The agent refused the session (ENOENT). It ran the tested Codex 0.63. The PC's owner "
            "can check the agent on the PC's page, then run the step again.",
        ),
    ],
)
def test_the_words_october_connectors_copied_into_the_detail_go(detail: str, shown: str) -> None:
    """Sol round 1, P1-2: connectors of 21 Oct to 15 Nov wrote the words, unscreened, into the
    detail too, at its end or before the remedy. They go on write, on the log's read and in
    the batch records' upcast; the screened words stay in `agent_message`."""
    reported = _reported({"reason": "error", "agent_message": WORDS})
    old = reported.model_copy(update={"detail": detail})

    recorded = RecordedProblem.of_reported(old, SCREENING)
    upcast = upcast_problem({"code": "turn_failed", "detail": detail})

    assert recorded.detail == shown
    assert recorded.details["agent_message"] == SCREENED
    assert isinstance(upcast, dict)
    assert upcast["detail"] == shown


def test_words_screened_on_write_read_the_same_whatever_the_patterns() -> None:
    """Sol round 1, P2-5: a marker is longer than what it hides, and the cut at the bound can
    leave a match a pattern anchors at the end. What the log keeps reads back unchanged."""
    expanding = SecretScreening(
        (
            SecretPatternSetting(name="hidden", pattern="secret"),
            SecretPatternSetting(name="tail", pattern="[a-z]+$"),
        )
    )
    words = "0" * (AGENT_MESSAGE_MAXIMUM - 9) + "secret"

    written = RecordedProblem.of_reported(_reported({"agent_message": words}), expanding)

    assert written.screened(expanding) == written
    assert len(str(written.details.get("agent_message", ""))) <= AGENT_MESSAGE_MAXIMUM
    assert "secret" not in str(written.details)


def test_a_pattern_matching_its_own_marker_keeps_the_rest_of_the_words() -> None:
    """Sol fix check, P2-8: a marker is never screened again, so the safe words around it
    stay, on write and on every read."""
    matching = SecretScreening(
        (SecretPatternSetting(name="test_secret", pattern="(?i)test_secret"),)
    )
    words = "Retry after 09:00. The key test_secret was refused."

    written = RecordedProblem.of_reported(_reported({"agent_message": words}), matching)

    assert written.details == {
        "agent_message": "Retry after 09:00. The key [redacted: test_secret] was refused."
    }
    assert written.screened(matching) == written


@pytest.mark.parametrize(
    "token",
    [
        # Lowercase only, as an issued token can be: it fits a pattern name's spelling.
        TokenPurpose.JOIN_LINK.value + "fictional_join_token_0123456789",
        SecretToken.issue(TokenPurpose.JOIN_LINK).value,
    ],
    ids=["lowercase", "issued"],
)
def test_a_look_alike_marker_in_the_words_does_not_shield_a_token(token: str) -> None:
    """Orchestrator, 3 Dec, on the P2-8 fix: only a marker this screening writes is kept
    whole; the agent's words may hold `[redacted: <a token>]`."""
    screened = SCREENING.screen_agent_words({"agent_message": f"See [redacted: {token}] now."})

    assert screened == {"agent_message": "See [redacted: [redacted: dmw_token]] now."}


def test_the_cut_at_the_bound_never_splits_a_marker() -> None:
    words = "0" * (AGENT_MESSAGE_MAXIMUM - 11) + " " + FICTIONAL_KEY

    screened = SCREENING.screen_agent_words({"agent_message": words})

    assert screened == {"agent_message": "0" * (AGENT_MESSAGE_MAXIMUM - 11) + " "}


def test_a_kept_result_is_screened_as_it_enters_the_log() -> None:
    """Sol round 1, P1-3: a result an earlier server kept with the words unscreened."""
    kept = RecordedProblem.of(error_from_problem(_reported({"agent_message": WORDS})))
    log = LogBuilder().started(workflow=False)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=None), outcome=TurnOutcome.FAILED)
    payload = log.entries[-1].payload
    assert isinstance(payload, TurnFinishedPayload)
    finished = payload.model_copy(update={"problem": kept})

    screened = screened_completion(finished, SCREENING)

    assert screened.problem is not None
    assert screened.problem.details["agent_message"] == SCREENED
