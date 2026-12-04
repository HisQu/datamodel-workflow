"""Which entry text a memory's source may point into, and anchoring a quote in it
(memory.md MEM-1). Pure functions: no I/O."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.domain.turn_entries import TurnFinishedPayload

if TYPE_CHECKING:
    from dmw.threads.domain.entries import ThreadEntry


def source_text(entry: ThreadEntry) -> str | None:
    """The text a source may span: a message, an agent's answer, a human step's comment.
    Tool results and step outputs are reproducible from versions, so `None`."""
    payload = entry.payload
    match payload:
        case MessagePayload():
            return payload.text
        case TurnFinishedPayload() if payload.agent_messages:
            return payload.agent_messages[-1]
        case HumanInputPayload() if payload.comment:
            return payload.comment
        case _:
            return None


def anchor_quote(text: str, quote: str, occurrence: int, *, maximum_characters: int) -> int:
    """The start of the `occurrence`-th (from 1) appearance of `quote` in `text`."""
    if not quote or len(quote) > maximum_characters:
        raise invalid_source(reason=f"A quote has 1 to {maximum_characters} characters.")
    start = -1
    for _ in range(occurrence):
        start = text.find(quote, start + 1)
        if start < 0:
            raise invalid_source(
                reason="The quote does not occur in the entry as often as asked; quote the entry's "
                "text exactly."
            )
    return start


def invalid_source(*, reason: str) -> DmwError:
    return DmwError(ErrorCode.INVALID_VALUE, reason, details={"field": "sources"})
