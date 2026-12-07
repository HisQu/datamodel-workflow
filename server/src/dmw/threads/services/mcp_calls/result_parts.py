"""Tool results too large for one answer, held for their turn and read in parts
(mcp-endpoint.md, Results in parts).

In memory, as `ToolSupport`'s rate windows and the clean drafts are: the server runs one
process. A result is read only by the turn whose call made it, so it is gone for every other
turn once its own ends; the least recently used go beyond `HELD_RESULTS`. A result no longer
held, after a restart too, is answered with "call the tool again", never a failure."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import TurnId

HELD_RESULTS: Final = 64
"""At most this many results are held, each at most `maximum_tool_result_characters`."""


@dataclass(frozen=True, slots=True)
class HeldResult:
    result_id: str
    turn_id: TurnId
    tool: str
    parts: tuple[str, ...]


@final
class ResultParts:
    __slots__ = ("_held",)

    def __init__(self) -> None:
        self._held = BoundedCache[str, HeldResult](maximum=HELD_RESULTS)

    def hold(self, turn_id: TurnId, tool: str, parts: Sequence[str]) -> HeldResult:
        held = HeldResult(uuid.uuid4().hex, turn_id, tool, tuple(parts))
        self._held.put(held.result_id, held)
        return held

    def held(self, turn_id: TurnId, result_id: str, part: int) -> HeldResult:
        """The result whose `part` the turn reads: refused when another turn made it, when it
        is no longer held, or when it has no such part."""
        held = self._held.get(result_id)
        if held is None or held.turn_id != turn_id:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This result is no longer held: call the tool that gave it again.",
                details={"resource_kind": "result"},
            )
        if not 1 <= part <= len(held.parts):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"This result has parts 1 to {len(held.parts)}.",
                details={"field": "part", "parts": len(held.parts)},
            )
        return held
