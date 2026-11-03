"""The question coverage record (workflow-design-proposal.md 0.4, Modelling step 8; §0, the
"Coverage artifact"): what a modelling change set does for the project's questions.

An `artifact` of schema `dmw-question-coverage/1` (`application/json`) that the propose step
adds to its change set, merged with the model. It names the entries modelled and has one row
for each reviewed question and each open question they bear on: what answers it (terms or
one-line axioms) and why, or why not, with the passages. A question the agent finds missing is
a row without an item, suggested by the agent; the coverage step stages it as a new question.
A row claims no check result: the check step after the coverage step gives that ("an argument
is not an executed check", §0).
"""

from __future__ import annotations

from typing import Annotated, Final, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.content.process.definition_values import DefinitionModel
from dmw.kernel.reference_texts import ItemIdText, SegmentRefText, VersionRefText

QUESTION_COVERAGE_SCHEMA: Final = "dmw-question-coverage/1"
MAXIMUM_COVERAGE_ROWS: Final = 500
MAXIMUM_ROW_PARTS: Final = 50

_Text = Annotated[str, StringConstraints(min_length=1, max_length=2000)]
_Argument = Annotated[str, StringConstraints(min_length=1, max_length=4000)]


class CoverageEvidence(DefinitionModel):
    """A passage that bears on the question: its segment and its raw quote."""

    segment: SegmentRefText
    quote: _Text


class CoverageRow(DefinitionModel):
    question: ItemIdText | None
    """The question's item; `None` for a question the agent suggests."""
    text: _Text
    origin: Literal["reviewed", "suggested_by_agent"]
    answer: Literal["answers", "partly", "open"]
    by: tuple[_Text, ...] = Field(max_length=MAXIMUM_ROW_PARTS)
    """The terms or one-line axioms that answer it."""
    argument: _Argument
    """Why the change answers it, or why not."""
    evidence: tuple[CoverageEvidence, ...] = Field(max_length=MAXIMUM_ROW_PARTS)

    @model_validator(mode="after")
    def _suggested_rows_have_no_item(self) -> Self:
        if (self.question is None) != (self.origin == "suggested_by_agent"):
            message = "a row names its question's item unless the agent suggests the question"
            raise ValueError(message)
        return self


class QuestionCoverage(DefinitionModel):
    entries: tuple[VersionRefText, ...] = Field(min_length=1, max_length=MAXIMUM_ROW_PARTS)
    """The entries' document versions the change set models."""
    questions: tuple[CoverageRow, ...] = Field(max_length=MAXIMUM_COVERAGE_ROWS)
