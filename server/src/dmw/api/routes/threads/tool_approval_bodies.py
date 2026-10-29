"""The host's answer in the Thread to a tool version waiting on their PC (connector.md
TA-6)."""

from pydantic import BaseModel, ConfigDict, Field

from dmw.threads import PcRequestUnanswered, ToolApprovalChoice, ToolApprovalOutcome


class ToolApprovalAnswerBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    request_id: str = Field(description="The waiting request, as the Thread shows it.")
    answer: ToolApprovalChoice


class ToolApprovalAnsweredBody(BaseModel):
    """What came of the answer, as the PC's connector reports it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    outcome: ToolApprovalOutcome | PcRequestUnanswered = Field(
        description=(
            "The connector's answer; `no_answer` when it gave none in time, "
            "`update_needed` when its version cannot be asked."
        )
    )
