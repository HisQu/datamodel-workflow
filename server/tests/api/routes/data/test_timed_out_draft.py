"""Spec (threads.md T-3b, "A turn that reaches its time limit"): when an agent step's turn
stops at its time limit and its draft's last check passed, that checked draft is the step's
result, recorded through the submission's own path and handed on like a submission; the
turn's result says the time limit ended it. Without such a draft the turn fails as before,
naming that nothing was handed in. MongoDB; the fake connector answers `draft.read`
(`tests.api.draft_support`). Fictional text only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.json_forms import compact_json_text
from tests.api.draft_support import draft_text, draft_tool
from tests.api.routes.data.test_instance_data_drafts import (
    _check_step_finished,
    _payloads,
    _statement,
    api_world,
)
from tests.api.routes.data.test_instance_data_routes import PREFIX_LINES
from tests.api.routes.threads.test_threads_routes import _started_turn
from tests.api.threads_setup import accept_turn, connected_connector, message, receive_until
from tests.support import at
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.api.threads_setup import ApiWorld

pytestmark = pytest.mark.mongo_integration
__all__ = ["api_world"]

TIMEOUT_SECONDS = 900


def _timed_out(turn_id: str) -> dict[str, JsonValue]:
    """The connector's result for a turn it stopped at its time limit (CN-11)."""
    payload = finished_payload(turn_id, outcome="failed")
    payload["problem"] = {
        "type": "urn:dmw:error:turn_timed_out",
        "title": "Turn timed out",
        "status": 504,
        "detail": "The turn ran past its time limit.",
        "instance": f"urn:dmw:connector-message:{turn_id}",
        "code": "turn_timed_out",
        "request_id": turn_id,
        "details": {"timeout_seconds": TIMEOUT_SECONDS},
    }
    return payload


def _broken() -> str:
    lines = (
        compact_json_text({"prefixes": PREFIX_LINES}),
        compact_json_text(_statement("ortwin")),
        "{not one JSON object",
    )
    return "".join(f"{line}\n" for line in lines)


def _run_until_time_limit(
    world: ApiWorld, drafts: list[str], *, next_step: bool = False
) -> dict[str, JsonValue] | None:
    """The agent checks each draft in turn, never submits, and the turn hits its limit;
    with `next_step`, the step after it once it finished, while the host is still online."""
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        accept_turn(connector, start)
        for text in drafts:
            draft_tool(world, connector, token, "check_instance_data", text)
        connector.send_text(message("turn.finished", _timed_out(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")
        if not next_step:
            return None
        finished = _payloads(world, "turn_finished")
        assert [at(payload, "outcome") for payload in finished] == ["completed"], finished
        return _check_step_finished(world)


def test_a_timed_out_turn_hands_in_its_last_clean_checked_draft(api_world: ApiWorld) -> None:
    world = api_world
    clean = [_statement(f"ortwin{number}") for number in range(5)]
    check_step = _run_until_time_limit(
        world, [_broken(), draft_text(clean, PREFIX_LINES)], next_step=True
    )

    (finished,) = _payloads(world, "turn_finished")
    turn_outputs = _payloads(world, "step_output")
    (output,) = (out for out in turn_outputs if out["turn_id"] == finished["turn_id"])
    assert at(finished, "outcome") == "completed", finished
    assert at(finished, "stop_reason") == "time_limit", "the Run says the time limit ended it"
    assert at(finished, "problem") is None
    assert at(finished, "output_entry") is not None, "the handed-in draft is the turn's output"
    statements = at(output, "output", "statements")
    assert isinstance(statements, list)
    assert len(statements) == len(clean)
    assert check_step is not None
    assert at(check_step, "outcome") == "completed", "the next step reads it like a submission"


def test_a_timed_out_turn_whose_last_check_found_problems_fails_as_before(
    api_world: ApiWorld,
) -> None:
    world = api_world
    clean = draft_text([_statement("ortwin")], PREFIX_LINES)
    _run_until_time_limit(world, [clean, _broken()])

    (finished,) = _payloads(world, "turn_finished")
    assert at(finished, "outcome") == "failed", finished
    assert at(finished, "problem", "code") == "turn_timed_out"
    assert at(finished, "problem", "details", "timeout_seconds") == TIMEOUT_SECONDS
    assert at(finished, "problem", "details", "draft_handed_in") is False
    assert _payloads(world, "step_output") == [], "an unchecked or faulty draft is not handed in"
