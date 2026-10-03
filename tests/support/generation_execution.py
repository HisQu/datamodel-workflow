"""Shared offline stage inputs and correction behavior for execution tests."""

from dataclasses import dataclass, field

from datamodel_workflow.core.completion import Message
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.core.reports import Issue, StageReport
from datamodel_workflow.generation.context import CompletionSelection


@dataclass(frozen=True)
class Prepared:
    selection: CompletionSelection = field(
        default_factory=lambda: CompletionSelection(provider="test", model="test"),
    )
    messages: tuple[Message, ...] = (
        Message(role="user", content="Explain the petition"),
    )
    feedback_limit: int = 1
    max_provider_calls_per_stage: int = 12
    max_output_tokens: int | None = None
    estimated_output_tokens: int = 1
    request_token_budget: int | None = None
    temperature: float | None = None

    @property
    def run_limits(self) -> RunLimits:
        return RunLimits(
            feedback_limit=self.feedback_limit,
            max_provider_calls_per_stage=self.max_provider_calls_per_stage,
            max_output_tokens=self.max_output_tokens,
            estimated_output_tokens=self.estimated_output_tokens,
            request_token_budget=self.request_token_budget,
        )


async def evaluate(raw: str) -> tuple[str, StageReport]:
    return raw, StageReport(
        valid=raw == "final",
        issues=()
        if raw == "final"
        else (
            Issue(
                code="invalid",
                location="draft",
                message="revise draft",
            ),
        ),
    )


def feedback(_issues: tuple[Issue, ...]) -> str:
    return "Revise the draft"
