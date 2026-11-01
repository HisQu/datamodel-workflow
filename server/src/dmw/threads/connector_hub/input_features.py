"""What an agent turn's input needs of a connector beyond the protocol's base
(connector-protocol.md, Versioning and features). A block of a purpose added later goes only to a
connector that agreed its feature: an older connector's generated validation rejects a purpose it
doesn't know, so the turn is refused here before anything is sent or any provider is contacted."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.protocol.turns import INPUT_PURPOSE_FEATURES

if TYPE_CHECKING:
    from dmw.threads.domain.turn_entries import TurnRequestedPayload


def unagreed_input(request: TurnRequestedPayload, features: frozenset[str]) -> DmwError | None:
    """Why the connector with `features` can't take this turn's input; `None` if it can."""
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
