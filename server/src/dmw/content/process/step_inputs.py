"""What fills a step's inputs: input slots wired by a Workflow, and placeholder sources
(W-4, W-7). Agent steps fill prompt placeholders from them; tool steps fill tool inputs
(processes.md P-1)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from dmw.content.process.definition_values import DefinitionModel, KeyName
from dmw.content.process.selectors import Selector
from dmw.content.process.value_kinds import ValueKind


class InputSlot(DefinitionModel):
    accepts: tuple[ValueKind, ...] = Field(min_length=1)
    required: bool


class SelectorSource(DefinitionModel):
    source: Literal["selector"]
    selector: Selector


class InputSource(DefinitionModel):
    source: Literal["input"]
    input: KeyName
    """The input slot whose bound part fills the placeholder."""


type PlaceholderSource = Annotated[SelectorSource | InputSource, Field(discriminator="source")]
