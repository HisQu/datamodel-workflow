"""A tool turn's frozen request for the synthetic logs of `log_builder`: a built-in tool, so
no agent, prompt, session or runtime. Fictional IDs only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain.tool_turn_entries import (
    BuiltinToolRoute,
    ToolRunPlan,
    ToolTurnFinishedPayload,
    ToolTurnRequestedPayload,
    ToolVersionsUsed,
)
from dmw.threads.protocol.tool_turns import ToolModelUse
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome, TurnUsage, UsageTotals
from tests.threads.log_builder import CONTENT_VERSION, WORKFLOW

if TYPE_CHECKING:
    from dmw.kernel.ids import TurnId


def built_in_tool_request(
    turn_id: TurnId,
    *,
    step_key: str | None,
    based_on_entry: int,
    called_in: TurnId | None = None,
) -> ToolTurnRequestedPayload:
    """`step_key` `None`: a run without a step, the agent's inside `called_in` (W2-6)."""
    tool = "builtin:fictional_convert@1"
    step = str(WORKFLOW) if step_key is not None else None
    return ToolTurnRequestedPayload(
        kind="tool_turn_requested",
        turn_id=str(turn_id),
        step_key=step_key,
        step=step,
        based_on_entry=based_on_entry,
        route=BuiltinToolRoute(kind="built_in"),
        permission_profile=None,
        run=ToolRunPlan(
            tool=tool,
            tool_name="fictional_convert",
            model_use=ToolModelUse.NONE,
            parameters={},
            inputs={},
            outputs={},
            limits=None,
            run_digest=jcs_digest({}),
        ),
        versions_used=ToolVersionsUsed(
            workflow=None,
            step=step,
            tool=tool,
            content_version=str(CONTENT_VERSION),
            corpus_version=None,
            subject=None,
            inputs=(),
            server_version="0.1.0-test",
        ),
        proposes=None,
        requested_by=None,
        called_in=str(called_in) if called_in is not None else None,
    )


def tool_turn_finished(turn_id: TurnId, request_entry: int) -> ToolTurnFinishedPayload:
    """A completed tool turn with no outputs, as the server records it."""
    return ToolTurnFinishedPayload(
        kind="tool_turn_finished",
        turn_id=str(turn_id),
        request_entry=request_entry,
        outcome=TurnOutcome.COMPLETED,
        output_entries=(),
        runtime=None,
        memoized=False,
        usage=TurnUsage(
            records=[],
            total=UsageTotals(
                input_tokens=None,
                output_tokens=None,
                cached_input_tokens=None,
                reasoning_tokens=None,
                cost=None,
            ),
        ),
        provider_contact=ProviderContact.NONE,
        problem=None,
        connector_id=None,
        started_at=None,
        finished_at=None,
        reported_by="server",
    )
