"""A person's correction asked in the chat while a review waits (Johannes, 25 Nov 14:16: "why
is that not possible for the agent by default"), folded once. Pure.

A reply that reads a request to correct the result a waiting review shows calls
`correct_reviewed_result`; once the reply has ended, the runner requests that review's talk
with the person's own messages as its request (F105): the step that made the result runs again
in its own session and submits a corrected one, which is checked and reviewed again. A reply
that only answers calls nothing, and the review keeps waiting. The call names the review it
was made for; anything that opens a turn or answers or asks a person step in between ends it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.threads.domain.entries import HumanInputPayload, HumanStepRequestedPayload
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.turn_entries import (
    ToolCallPayload,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.turns import TurnKind, TurnOutcome

if TYPE_CHECKING:
    from dmw.threads.domain.answering import UncoveredMessage
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import OpenTurn

CORRECT_RESULT_TOOL: Final = "correct_reviewed_result"
CORRECTION_REVIEW_ENTRY: Final = "review_entry"
"""The key of the call's result summary that names the review it was made for."""


@dataclass(frozen=True, slots=True)
class AskedCorrection:
    """A correction a finished reply handed to the waiting review's talk."""

    reply_entry: int
    """The reply's request entry."""
    review_entry: int
    requested_by: str
    """The person whose messages the reply answered: the talk is theirs."""
    request: str
    """Their messages, verbatim: the talk's request, as they would have typed it there."""


@dataclass(slots=True)
class PathCorrections:
    calling: tuple[str, int] | None = None
    """The open reply's turn ID and the review its successful call named."""
    asked: AskedCorrection | None = None

    def before(
        self,
        entry: ThreadEntry,
        open_turn: OpenTurn | None,
        covers: tuple[UncoveredMessage, ...],
    ) -> None:
        """Read `entry` before the fold applies it: `open_turn` and `covers` are still the
        turn it may finish and the messages that turn answers."""
        match entry.payload:
            case ToolCallPayload(tool=tool, outcome="ok", turn_id=turn_id) as call if (
                tool == CORRECT_RESULT_TOOL
                and open_turn is not None
                and open_turn.turn_id == turn_id
                and open_turn.turn_kind is TurnKind.REPLY
                and isinstance(review := call.result_summary.get(CORRECTION_REVIEW_ENTRY), int)
            ):
                self.calling = (turn_id, review)
            case TurnFinishedPayload(turn_id=turn_id, outcome=outcome) as finished:
                calling, self.calling = self.calling, None
                if calling is not None and calling[0] == turn_id and covers:
                    self.asked = (
                        AskedCorrection(
                            reply_entry=finished.request_entry,
                            review_entry=calling[1],
                            requested_by=covers[0].author_user_id,
                            request="\n\n".join(message.text for message in covers),
                        )
                        if outcome is TurnOutcome.COMPLETED
                        else None
                    )
            case ToolTurnRequestedPayload(called_in=str()):
                pass  # runs inside the open turn
            case (
                TurnRequestedPayload()
                | ToolTurnRequestedPayload()
                | HumanStepRequestedPayload()
                | HumanInputPayload()
            ):
                self.asked = None
            case _:
                pass
