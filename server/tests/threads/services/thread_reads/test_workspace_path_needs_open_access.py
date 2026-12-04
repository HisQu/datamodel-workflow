"""Spec: Q-81 with the Sol audit at 18dcf7e58, item 4: a step's path in the host's workspace is
taken only while the Run's permission profile, as its PC last reported it, opens the workspace
to tools; otherwise the tool that reads it would be refused later. The refusal names what is
missing; a profile the PC no longer lists opens nothing. With no report, the turn decides.
Fictional data, a stand-in for the report store."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId
from dmw.threads import CapabilityReport
from dmw.threads.services.turns.sessions import require_workspace_open_to_tools
from tests.threads.fictional_threads import PROFILE, capability_report

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.persistence.storage import ThreadsStorage

PC: str = str(ConnectorId.generate())


def _storage(item_tools_workspace: str | None) -> ThreadsStorage:
    """The PC's report, its one profile opening the workspace as given; `None`: no report."""
    report = capability_report()
    profiles = report["permission_profiles"]
    assert isinstance(profiles, list)
    assert isinstance(profiles[0], dict)
    profile = {**profiles[0], "item_tools_workspace": item_tools_workspace or "none"}
    stored = SimpleNamespace(
        capability_report=lambda: CapabilityReport.model_validate(
            {**report, "permission_profiles": [profile]}
        ),
        received_at=datetime(2026, 11, 25, tzinfo=UTC),
    )

    async def find(_connector: ConnectorId) -> object:
        return None if item_tools_workspace is None else stored

    return cast("ThreadsStorage", SimpleNamespace(reports=SimpleNamespace(find=find)))


def _view(profile: str = PROFILE) -> PathView:
    settings = SimpleNamespace(permission_profile=profile)
    return cast("PathView", SimpleNamespace(attached_connector=PC, settings=settings))


@pytest.mark.asyncio
async def test_a_workspace_path_is_refused_while_the_runs_profile_keeps_the_workspace_closed() -> (
    None
):
    with pytest.raises(DmwError) as refused:
        await require_workspace_open_to_tools(_storage("none"), _view())
    assert refused.value.code is ErrorCode.CAPABILITY_MISMATCH
    assert refused.value.details["missing"] == ["item_tools_workspace"]

    await require_workspace_open_to_tools(_storage("read"), _view())
    # No report: the turn's own checks decide. A profile the PC no longer lists: refused.
    await require_workspace_open_to_tools(_storage(None), _view())
    with pytest.raises(DmwError):
        await require_workspace_open_to_tools(_storage("read"), _view("not-on-this-pc"))
