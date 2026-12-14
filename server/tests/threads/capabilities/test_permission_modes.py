"""One permission mode per Run (connector.md TA-3). Johannes, 2 Dec 17:22: "well the DMW
controls how much the user can do on the PC that is already a must we can'T restrictit
artificially, run picks that ceiling but auto is standard". The Run's choice is a start setting,
"Auto" by default; the ceiling is what the host's agent offers on their PC, as the PC reports it;
the choice reaches only a connector that can apply it. Fictional reports and records."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads import (
    AgentRoute,
    ApiKeyRoute,
    CapabilityReport,
    PermissionModeKind,
    ThreadSettings,
)
from dmw.threads.capabilities.permission_modes import (
    offered_permission_modes,
    require_offered_permission_mode,
)
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.protocol.capabilities import AgentProfileKind
from dmw.threads.protocol.turns import RUN_PERMISSION_MODES_FEATURE, AgentSetupKind
from tests.support import at
from tests.threads.fictional_threads import AGENT_ID, capability_report
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.threads.support import World

AUTO: Final = PermissionModeKind.AUTO_REVIEW
ASK_FIRST: Final = PermissionModeKind.STANDARD
FULL_ACCESS: Final = PermissionModeKind.FULL_ACCESS
EXTEND: Final = AgentSetupKind.EXTEND
DMW_ONLY: Final = AgentSetupKind.DMW_ONLY
AGENT: Final = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None)

SETTINGS_STORED_BEFORE: Final[dict[str, JsonValue]] = {
    "route": {"kind": "agent", "agent_id": AGENT_ID, "model_id": None},
    "step_routes": {},
    "fallback_routes": [],
    "permission_profile": "dmw_tools_only",
    "reply_tools": {"dmw": ["read_source_text"], "skill_servers": [], "agent_skills": []},
    "reply_item_kinds": [],
    "agent_instructions": None,
    "history_preamble": "full_history@1",
    "agent_setup": "extend",
    "stop_before_agent_steps": False,
}
"""A Run's settings as the server stored them before the Run chose its permission mode."""


def _report(
    *kinds: PermissionModeKind | None, profile: AgentProfileKind = AgentProfileKind.DEDICATED
) -> CapabilityReport:
    """The fictional PC's report; `kinds` its agent's offered modes, none for an older connector."""
    report = capability_report()
    agents = report["agents"]
    assert isinstance(agents, list)
    agent = agents[0]
    assert isinstance(agent, dict)
    agent["profile_kind"] = profile.value
    if kinds != (None,):
        agent["permission_modes"] = [
            {"kind": kind.value, "display_name": kind.value.title(), "description": None}
            for kind in kinds
            if kind is not None
        ]
    return CapabilityReport.model_validate(report)


def _settings(mode: PermissionModeKind) -> ThreadSettings:
    return ThreadSettings.model_validate(SETTINGS_STORED_BEFORE).model_copy(
        update={"permission_mode": mode}
    )


# Spec: the orchestrator's acceptance condition for this store addition (3 Dec): stored records
# from before read unchanged, and as "Auto", the default.
def test_settings_stored_before_read_as_auto_and_unchanged() -> None:
    settings = ThreadSettings.model_validate(SETTINGS_STORED_BEFORE)
    assert settings.permission_mode is AUTO
    assert settings.model_dump(mode="json") == SETTINGS_STORED_BEFORE
    chosen = _settings(ASK_FIRST).model_dump(mode="json")
    assert chosen["permission_mode"] == "standard"
    assert ThreadSettings.model_validate(chosen).permission_mode is ASK_FIRST


# Spec: "run picks that ceiling": a mode the host's agent doesn't offer there is refused when
# the host chooses it, naming what it offers.
def test_a_newly_chosen_mode_the_agent_does_not_offer_is_refused_naming_the_offered_ones() -> None:
    before, after = _settings(AUTO), _settings(FULL_ACCESS)
    with pytest.raises(DmwError) as refused:
        require_offered_permission_mode(before, after, _report(ASK_FIRST, AUTO))
    assert refused.value.code is ErrorCode.AGENT_UNAVAILABLE
    assert refused.value.details == {
        "reason": "permission_mode_unavailable",
        "agent_id": AGENT_ID,
        "permission_mode": "full_access",
        "offered_permission_modes": ["standard", "auto_review"],
    }
    require_offered_permission_mode(before, after, _report(ASK_FIRST, AUTO, FULL_ACCESS))


# Spec: "we can'T restrictit artificially": what the report can't tell, DMW doesn't refuse; the
# PC decides at the turn.
def test_a_mode_the_report_cannot_judge_is_left_to_the_pc() -> None:
    before, after = _settings(AUTO), _settings(FULL_ACCESS)
    for report in (None, _report(None), _report()):
        require_offered_permission_mode(before, after, report)


def test_a_kept_mode_and_route_are_not_judged_again() -> None:
    kept = _settings(FULL_ACCESS)
    require_offered_permission_mode(kept, kept, _report(AUTO))


# Spec: Sol round 1, F3: a mode chosen without a PC, or on another one, is judged by what the
# agent offers on the PC the Run newly runs on (an attach, a hand-off, a batch).
def test_on_a_pc_the_run_newly_runs_on_nothing_is_kept() -> None:
    with pytest.raises(DmwError) as refused:
        require_offered_permission_mode(None, _settings(FULL_ACCESS), _report(ASK_FIRST, AUTO))
    assert refused.value.code is ErrorCode.AGENT_UNAVAILABLE
    require_offered_permission_mode(None, _settings(AUTO), _report(ASK_FIRST, AUTO))


def test_only_an_agent_route_of_a_connector_that_reports_them_has_offered_modes() -> None:
    api_route = ApiKeyRoute(kind="api_key", route_id="fictional-key", model_id="fake-model-a")
    assert offered_permission_modes(api_route, _report(AUTO), EXTEND) is None
    assert offered_permission_modes(AGENT, _report(None), EXTEND) is None
    offered = offered_permission_modes(AGENT, _report(AUTO), EXTEND) or ()
    assert [mode.kind for mode in offered] == [AUTO]


# Spec: Sol round 1, F4: the PC sees a user-profile agent's modes in the user's own setup; a
# DMW-only Run reads DMW's folder, which may offer others, so the PC decides at its turn.
def test_an_offer_seen_in_the_users_setup_does_not_judge_a_dmw_only_run() -> None:
    users_setup = _report(ASK_FIRST, AUTO, profile=AgentProfileKind.USER)
    dmw_only = _settings(FULL_ACCESS).model_copy(update={"agent_setup": DMW_ONLY})
    assert offered_permission_modes(AGENT, users_setup, DMW_ONLY) == ()
    require_offered_permission_mode(None, dmw_only, users_setup)
    with pytest.raises(DmwError):
        require_offered_permission_mode(dmw_only, _settings(FULL_ACCESS), users_setup)


# Spec: the compatibility table of the shape note (orchestrator's OK, 3 Dec): connectors 0.1.14
# and 0.1.15 get no `permission_mode` and run their owner's mode; one with the feature gets the
# Run's choice.
@pytest.mark.mongo_integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("features", "sent"), [([RUN_PERMISSION_MODES_FEATURE], "standard"), ([], None)]
)
async def test_the_runs_mode_reaches_only_a_connector_that_applies_it(
    world: World, features: list[str], sent: str | None
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate the fictional entry, asking first",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings().model_copy(update={"permission_mode": ASK_FIRST}),
        actor=world.host,
        client_key=f"start-ask-first-{len(features)}",
    )
    async with connected(world, features=features) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
    assert isinstance(start, dict)
    assert start.get("permission_mode") == sent
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    requested = next(e.payload for e in entries if isinstance(e.payload, TurnRequestedPayload))
    assert requested.permission_mode is ASK_FIRST


# Spec: Sol round 1, F3: a Run started on Full access without a PC does not go live on a PC
# whose agent doesn't offer it; nothing is written and it stays saved.
@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_run_does_not_go_live_on_a_pc_that_does_not_offer_its_mode(world: World) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate the fictional entry with full access",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings().model_copy(update={"permission_mode": FULL_ACCESS}),
        actor=world.host,
        client_key="start-full-access",
    )
    offers = _report(ASK_FIRST, AUTO).model_dump(mode="json")
    async with connected(world, features=[RUN_PERMISSION_MODES_FEATURE], report=offers):
        with pytest.raises(DmwError) as refused:
            await world.threads.hosting.attach(
                loaded.thread.thread_id, world.connector_id, world.host
            )
    assert refused.value.details["reason"] == "permission_mode_unavailable"
    after = await world.threads.runner.load(loaded.thread.thread_id)
    assert after.view.last_number == loaded.view.last_number
