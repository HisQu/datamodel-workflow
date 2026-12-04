"""What every submission through the MCP endpoint shares: the running turn it belongs to, and
the error for one that records nothing (mcp-endpoint.md, Handling one tool call)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.domain.turn_entries import TurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord


@dataclass(frozen=True, slots=True)
class ActiveTurn:
    turn: TurnRecord
    request: TurnRequestedPayload


def invalid_submission(problems: list[JsonValue]) -> DmwError:
    return DmwError(
        ErrorCode.OUTPUT_INVALID,
        "The submission is invalid; nothing was recorded. Correct the listed items or lines.",
        details={"problems": problems},
    )
