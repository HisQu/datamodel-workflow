"""A failure carries its cause typed (M1): a connector's problem must fit the cause type the
kernel registry gives its code, the details stay exactly as sent, and codes without a cause
type keep free details."""

from __future__ import annotations

from typing import Final

import pytest
from pydantic import JsonValue, ValidationError

from dmw.kernel.problem_causes import AGENT_MESSAGE_MAXIMUM
from dmw.threads.protocol.values import Problem

MESSAGE_ID: Final = "0192f0d0-0000-7000-8000-000000000016"


def _problem(code: str, details: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {
        "type": f"urn:dmw:error:{code}",
        "title": "Fictional title",
        "status": 502,
        "detail": "Fictional detail.",
        "instance": f"urn:dmw:connector-message:{MESSAGE_ID}",
        "code": code,
        "request_id": MESSAGE_ID,
        "details": details,
    }


@pytest.mark.parametrize(
    "details",
    [
        # Connector 0.1.14: the reason and the agent, no usage-limit facts.
        {"reason": "exited", "agent_error_code": -32603, "agent_id": "claude"},
        # Any number an agent sends as its error code is forwarded as it is (Sol r1 F1).
        {"reason": "error", "agent_error_code": 1e21},
        # Connector 0.1.15: a usage limit, with a reset it could not place in time.
        {"reason": "usage_limit", "limit": "weekly", "resets_at": None, "agent_id": "codex"},
        # A session that did not open, with the program that ran.
        {
            "stage": "session_new",
            "reason": "error",
            "agent_id": "codex",
            "program_choice": "own",
            "program_version": "0.167.2",
            "tested_version": None,
        },
        # A failure to prepare the session names nothing.
        {},
    ],
)
def test_released_connectors_agent_failures_are_accepted_and_kept_as_sent(
    details: dict[str, JsonValue],
) -> None:
    problem = Problem.model_validate(_problem("agent_failed", details))

    assert problem.details == details


def test_an_agent_failure_whose_details_break_its_cause_is_refused_naming_only_the_field() -> None:
    words = "fictional words the agent wrote"
    details: dict[str, JsonValue] = {
        "reason": "usage_limit",
        "limit": "monthly",
        "agent_message": words,
    }

    with pytest.raises(ValidationError) as refused:
        Problem.model_validate(_problem("agent_failed", details))

    # What the codec sends back to the connector: each error's location and message.
    said = " ".join(f"{error['loc']} {error['msg']}" for error in refused.value.errors())
    assert "limit" in said
    assert words not in said
    assert "monthly" not in said


def test_the_agents_own_words_are_bounded() -> None:
    within = {"reason": "error", "agent_message": "x" * AGENT_MESSAGE_MAXIMUM}
    beyond = {"reason": "error", "agent_message": "x" * (AGENT_MESSAGE_MAXIMUM + 1)}

    Problem.model_validate(_problem("agent_failed", dict(within)))
    with pytest.raises(ValidationError):
        Problem.model_validate(_problem("agent_failed", dict(beyond)))


def test_a_code_without_a_cause_type_keeps_free_details() -> None:
    # `limit` is a number for size limits; only `agent_failed` names a usage-limit window.
    details: dict[str, JsonValue] = {"setting": "content.maximum_import_bytes", "limit": 1024}

    problem = Problem.model_validate(_problem("content_limit_exceeded", details))

    assert problem.details == details
