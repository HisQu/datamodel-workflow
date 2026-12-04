"""Spec: Sol audit at 18dcf7e58, item 3, with the brief's behaviour (Johannes, 25 Nov 14:16, in
`sources/johannes-intent-2026-10-27-frontend.md`): what a Run's host and route accept is what they
can actually do, decided before work starts. A turn that may run a DMW tool goes only to a host
that runs tools; a server host (and an older connector) is refused before anything is sent, and
the refusal points to a PC. Pure checks over fictional turn requests."""

from __future__ import annotations

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.connector_hub.input_features import unagreed_needs
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.preparation.given_tools import RUN_TOOL
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE
from tests.threads.log_builder import LogBuilder


def _request(dmw_tools: list[str]) -> TurnRequestedPayload:
    log = LogBuilder()
    log.message("Annotate the fictional charter of Sonstwo.")
    log.requested(TurnId.generate(), step_key="annotate")
    payload = log.entries[-1].payload
    assert isinstance(payload, TurnRequestedPayload)
    return payload.model_copy(update={"tools": payload.tools.model_copy(update={"dmw": dmw_tools})})


def test_a_turn_that_may_run_a_tool_needs_a_host_that_runs_tools() -> None:
    runs_tools = _request(["read_source_text", RUN_TOOL])
    refused = unagreed_needs(runs_tools, frozenset())
    assert refused is not None
    assert refused.code is ErrorCode.CAPABILITY_MISMATCH
    assert refused.details["missing"] == ["tool_runs"]
    assert "PC" in refused.message
    assert unagreed_needs(runs_tools, frozenset({TOOL_RUNS_V2_FEATURE})) is None
    assert unagreed_needs(_request(["read_source_text"]), frozenset()) is None, "no tool to run"
