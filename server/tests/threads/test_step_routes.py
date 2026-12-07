"""Which LLM route an agent step runs on (F106, Design C): the Thread's settings are the one
owner; a step's own choice wins over the Thread's default, and a route without a reasoning
effort keeps the bytes routes were stored with before efforts existed. Fictional values."""

from __future__ import annotations

import pytest

from dmw.threads import AgentRoute, ApiKeyRoute, ThreadSettings, TurnTools

_DEFAULT = AgentRoute(kind="agent", agent_id="codex", model_id=None)
_OWN = ApiKeyRoute(kind="api_key", route_id="fictional-key", model_id="fictional-large")


def _settings(**changes: object) -> ThreadSettings:
    fields: dict[str, object] = {
        "route": _DEFAULT,
        "step_routes": {},
        "permission_profile": "standard",
        "reply_tools": TurnTools(dmw=[], skill_servers=[], agent_skills=[]),
        "reply_item_kinds": (),
        "agent_instructions": None,
        "history_preamble": "full_history@1",
    }
    return ThreadSettings.model_validate({**fields, **changes})


@pytest.mark.parametrize(
    ("settings", "step", "route", "own"),
    [
        (_settings(step_routes={"tag": _OWN}), "tag", _OWN, True),
        (_settings(step_routes={"tag": _OWN}), "check", _DEFAULT, False),
        (_settings(route=None), "tag", None, False),  # without a default, no route
    ],
    ids=["its own route", "the Thread's default", "no default"],
)
def test_a_step_runs_on_its_own_route_else_the_threads_default(
    settings: ThreadSettings, step: str, route: AgentRoute | ApiKeyRoute | None, *, own: bool
) -> None:
    found = settings.step_route(step)

    assert (found.route, found.own) == (route, own)
    assert settings.route_for(step) == route


def test_a_route_without_an_effort_keeps_its_stored_bytes_and_one_with_it_round_trips() -> None:
    plain = AgentRoute(kind="agent", agent_id="codex", model_id="fictional-model")
    effort = plain.model_copy(update={"reasoning_effort": "high"})

    assert plain.model_dump(mode="json") == {
        "kind": "agent",
        "agent_id": "codex",
        "model_id": "fictional-model",
    }
    assert AgentRoute.model_validate(effort.model_dump(mode="json")) == effort
