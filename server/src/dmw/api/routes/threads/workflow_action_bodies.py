"""The body of a Thread's workflow action (threads.md T-7): skip a step, leave or resume the
Workflow, attach one, or run it to a step (F100) with the current step's typed values (PC-3)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue

from dmw.api.routes.threads.bodies import VersionRefText
from dmw.threads import WorkflowEventKind


class WorkflowActionBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event: Literal[
        WorkflowEventKind.SKIPPED,
        WorkflowEventKind.LEFT,
        WorkflowEventKind.RESUMED,
        WorkflowEventKind.STARTED,
        WorkflowEventKind.RUN_TO,
    ]
    step_key: str | None = None
    workflow: VersionRefText | None = None
    input_values: dict[str, JsonValue] | None = None
    """With `run_to`: the values typed into the current step's inputs, by name, which its run
    takes as Run's do (PC-3)."""
    expected_last_entry_number: int
