"""What an agent turn needs of a connector beyond the protocol's base (connector-protocol.md,
Versioning and features), checked before anything is sent or any provider is contacted.

- A block of a purpose added later goes only to a connector that agreed its feature: an older
  connector's generated validation rejects a purpose it doesn't know.
- A turn that may run a DMW tool version (`run_tool`) needs a host that runs tools
  (`tool_runs/2`): a server host, or an older connector, would take the turn and fail the
  tool when the agent calls it (Sol audit at 18dcf7e58, item 3).
- A turn whose step writes a draft file (threads.md T-3b) needs a host that keeps one
  in its Run's box (`run_boxes/1`, T-3c): elsewhere the agent could neither write nor
  submit its output.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.preparation.given_tools import RUN_TOOL
from dmw.threads.protocol.draft_messages import RUN_BOXES_FEATURE
from dmw.threads.protocol.tool_runs import TOOL_RUNS_V2_FEATURE
from dmw.threads.protocol.turns import INPUT_PURPOSE_FEATURES

if TYPE_CHECKING:
    from dmw.threads.domain.turn_entries import TurnRequestedPayload


def unagreed_needs(request: TurnRequestedPayload, features: frozenset[str]) -> DmwError | None:
    """Why the connector with `features` can't take this turn; `None` if it can."""
    if RUN_TOOL in request.tools.dmw and TOOL_RUNS_V2_FEATURE not in features:
        return DmwError(
            ErrorCode.CAPABILITY_MISMATCH,
            "This host can't run DMW tools, and this turn may run one. Run it on a PC whose "
            "connector runs tools.",
            details={"missing": ["tool_runs"], "features": TOOL_RUNS_V2_FEATURE},
        )
    if request.draft is not None and RUN_BOXES_FEATURE not in features:
        return DmwError(
            ErrorCode.CAPABILITY_MISMATCH,
            "This step writes its output into a draft file on the host's PC, and this host "
            "keeps none. Run it on a PC whose connector is 0.1.13 or newer.",
            details={"missing": ["run_boxes"], "features": RUN_BOXES_FEATURE},
        )
    needed = {
        INPUT_PURPOSE_FEATURES[block.purpose]
        for block in request.input
        if block.purpose in INPUT_PURPOSE_FEATURES
    }
    missing = sorted(needed - features)
    if not missing:
        return None
    return DmwError(
        ErrorCode.AGENT_UNAVAILABLE,
        "The host's connector can't take this turn's input; update it to a version that "
        f"speaks {', '.join(missing)}.",
        details={"features": ", ".join(missing)},
    )
