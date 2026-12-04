"""Spec: Sol audit at 18dcf7e58, item 3, with the brief's behaviour (Johannes, 25 Nov 14:16, in
`sources/johannes-intent-2026-10-27-frontend.md`): what a Run's route accepts is what it can do,
decided before work starts. An API-key route's tool loop offers DMW's tools only (connector.md
CN-6), so a turn that names skill servers is refused at preparation and says an agent route takes
them; the connector's admission refuses it too. Fictional data, no database."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId
from dmw.threads import ApiKeyRoute, CapabilityReport
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.services.turns.sessions import StoredReport, ensure_capable
from tests.threads.fictional_threads import capability_report
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.domain.path_types import PathView


def _request_naming_a_skill_server() -> TurnRequestedPayload:
    log = LogBuilder()
    log.message("Annotate the fictional charter of Sonstwo.")
    log.requested(TurnId.generate(), step_key="annotate")
    payload = log.entries[-1].payload
    assert isinstance(payload, TurnRequestedPayload)
    tools = payload.tools.model_copy(update={"skill_servers": ["fictional-notes"]})
    return payload.model_copy(update={"tools": tools})


@pytest.mark.asyncio
async def test_an_api_key_route_refuses_a_turn_that_names_a_skill_server() -> None:
    request = _request_naming_a_skill_server().model_copy(
        update={"route": ApiKeyRoute(kind="api_key", route_id="openai", model_id="fictional")}
    )
    stored = StoredReport(
        report=CapabilityReport.model_validate(capability_report()),
        received_at=datetime(2026, 11, 25, tzinfo=UTC),
    )
    view = cast("PathView", SimpleNamespace(attached_connector="fictional-pc"))
    with pytest.raises(DmwError) as refused:
        await ensure_capable(stored, view, request, (), cast("CapabilityChecker", None))
    assert refused.value.code is ErrorCode.CAPABILITY_MISMATCH
    assert refused.value.details["missing"] == ["skill_server:fictional-notes"]
    assert "agent route" in refused.value.message
