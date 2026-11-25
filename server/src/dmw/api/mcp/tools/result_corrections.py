"""`correct_reviewed_result` (F105; Johannes, 25 Nov 14:16, "why is that not possible for the
agent by default"): a reply hands the person's correction to the talk of the review that
waits, so the agent that made the result submits a corrected one, checked and reviewed again.

The call only names the review; the runner requests its talk once the reply has ended
(`dmw.threads` `path_corrections`), through the same planning a person's own talk takes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, TypedTool
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads import CORRECT_RESULT_TOOL, CORRECTION_REVIEW_ENTRY, TurnKind, correctable_review

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext


class CorrectReviewedResultInput(McpToolSchema):
    """Nothing: the person's own messages go to the agent that made the result."""


class CorrectReviewedResultOutput(McpToolSchema):
    review: str
    """The waiting review the correction goes to (`<thread id>#<number>`)."""
    next: str


class CorrectReviewedResult(TypedTool[CorrectReviewedResultInput]):
    name: ClassVar[str] = CORRECT_RESULT_TOOL
    description: ClassVar[str] = (
        "Hand the person's request to correct the result their waiting review shows to the "
        "agent that made it. After your answer, that agent gets their messages in its own "
        "session and submits a corrected result, which is checked and reviewed again. Call it "
        "once, only when they ask for a change; answer a question without it."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Handed the correction to the agent that made the result",
        de="Korrektur an den Agenten übergeben, der das Ergebnis gemacht hat",
    )

    @property
    @override
    def input_model(self) -> type[CorrectReviewedResultInput]:
        return CorrectReviewedResultInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return CorrectReviewedResultOutput

    @override
    async def run(self, context: ToolContext, arguments: CorrectReviewedResultInput) -> ToolResult:
        loaded = context.loaded
        review = correctable_review(loaded.view, loaded.path)
        if context.active.request.turn_kind is not TurnKind.REPLY or review is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "No review waits now whose result a reply can hand a correction for.",
            )
        return ToolResult(
            output=CorrectReviewedResultOutput(
                review=f"{loaded.thread.thread_id}#{review}",
                next="Tell the person their correction goes to that agent after your answer.",
            ),
            recorded_arguments={},
            result_summary={CORRECTION_REVIEW_ENTRY: review},
            references_read=(),
        )
