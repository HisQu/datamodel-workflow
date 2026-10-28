"""A tool turn's frozen request for the synthetic logs of `log_builder`: a built-in tool, so
no agent, prompt, session or runtime. Fictional IDs only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.json_forms import jcs_digest
from dmw.threads.domain.tool_turn_entries import (
    BuiltinToolRoute,
    ToolRunPlan,
    ToolTurnRequestedPayload,
    ToolVersionsUsed,
)
from dmw.threads.protocol.tool_turns import ToolModelUse
from tests.threads.log_builder import CONTENT_VERSION, WORKFLOW

if TYPE_CHECKING:
    from dmw.kernel.ids import TurnId


def built_in_tool_request(
    turn_id: TurnId, *, step_key: str, based_on_entry: int
) -> ToolTurnRequestedPayload:
    tool = "builtin:fictional_convert@1"
    return ToolTurnRequestedPayload(
        kind="tool_turn_requested",
        turn_id=str(turn_id),
        step_key=step_key,
        step=str(WORKFLOW),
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
            step=str(WORKFLOW),
            tool=tool,
            content_version=str(CONTENT_VERSION),
            corpus_version=None,
            subject=None,
            inputs=(),
            server_version="0.1.0-test",
        ),
        proposes=None,
        requested_by=None,
    )
