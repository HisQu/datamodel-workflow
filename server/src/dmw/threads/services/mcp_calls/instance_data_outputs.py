"""An agent step's draft file, read from its host's connector (threads.md T-3b). The check
of what it holds is output_checks' (`instance_data_draft_checks`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.protocol.draft_messages import DraftText, DraftUnavailable, DraftUnavailableReason
from dmw.threads.services.output_checks.instance_data_drafts import read_instance_data_draft

if TYPE_CHECKING:
    from dmw.threads.services.dependencies import HubControl
    from dmw.threads.services.mcp_calls.mcp_tool_calls import ActiveTurn
    from dmw.threads.services.output_checks.instance_data_drafts import InstanceDataDraft

_UNAVAILABLE = {
    DraftUnavailableReason.NO_TURN: "The host's PC runs no turn with this draft any more.",
    DraftUnavailableReason.NO_FILE: (
        "The draft file is not there, or is not a plain file: write it at the path this turn names."
    ),
    DraftUnavailableReason.TOO_LARGE: "The draft file is larger than DMW reads in one turn.",
    DraftUnavailableReason.NOT_TEXT: "The draft file is not UTF-8 text.",
}


async def read_draft(hub: HubControl, active: ActiveTurn) -> InstanceDataDraft:
    """The turn's draft file, as its host's connector reads it."""
    if active.request.draft is None:
        raise DmwError(
            ErrorCode.TOOL_NOT_ALLOWED,
            "This turn's step writes no draft file.",
            details={"tool": "check_instance_data"},
        )
    connector = active.turn.connector_id
    if connector is None:
        raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The turn's connector is not connected now.")
    answer = await hub.read_draft(connector, str(active.turn.turn_id))
    if isinstance(answer, DraftText):
        return read_instance_data_draft(
            answer.text, sha256=answer.sha256, size_bytes=answer.size_bytes
        )
    if isinstance(answer, DraftUnavailable):
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            _UNAVAILABLE[answer.reason],
            details={"problems": [{"line": None, "reason": _UNAVAILABLE[answer.reason]}]},
        )
    raise DmwError(
        ErrorCode.CONNECTOR_OFFLINE,
        "The host's connector did not answer for the draft file; try again.",
        details={"reason": answer.value},
    )
