"""What a Workflow promises (W-22, the product lead's brief of 30 Oct after Johannes's "Yes" to
D1): conditions on its steps' outputs that a run meets when it did what the Workflow is for.
A run whose Workflow declares none shows its completion only, never success.

The vocabulary is the smallest the library's Workflows need: a step's check report passes,
the change set a step's output names is merged, a person step's answer chose an option.
Module C evaluates them against the run's recorded evidence; module D's report status and
module B's change-set outcome stay as they wrote them.
"""

from __future__ import annotations

from typing import Annotated, Final, Literal

from pydantic import Field

from dmw.content.process.definition_values import DefinitionModel, KeyName, is_unset

MAXIMUM_OUTCOME_CONDITIONS: Final = 20


class CheckPasses(DefinitionModel):
    """The step's check report output passes: its status is `pass`, as module D wrote it."""

    kind: Literal["check_passes"]
    step: KeyName
    part: KeyName
    """The step's output part holding a check report."""


class ChangeSetMerged(DefinitionModel):
    """The change set the step's output names is merged, as module B recorded its outcome
    (ADR-0026-D4)."""

    kind: Literal["change_set_merged"]
    step: KeyName
    part: KeyName
    """The step's output part holding a change set."""


class ChoiceMade(DefinitionModel):
    """A person step's answer chose this option."""

    kind: Literal["choice_made"]
    step: KeyName
    choice: KeyName
    part: KeyName | None = Field(default=None, exclude_if=is_unset)
    """When `step` names a sub-workflow use: its export holding the person's choice
    (ADR-0043 D7). `None`, left out of the file, for a step's own choice."""


type OutcomeCondition = Annotated[
    CheckPasses | ChangeSetMerged | ChoiceMade, Field(discriminator="kind")
]
