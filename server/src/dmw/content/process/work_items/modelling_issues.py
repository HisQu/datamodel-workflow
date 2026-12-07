"""A modelling issue: an `artifact` of schema `dmw-modelling-issue/1` (`application/json`), one
card on a project's work board (J-XD1 A). The artifact's own fields carry its title (`name`),
its preview (`description`) and its pinned sources (`derived_from`); the payload adds:

    {"problem": "No state class for holding an office.",
     "occurrences": [{"statement": "<thread id>#4/r1/statements/3", "quote": "…"}],
     "cqs": ["<question item id>@<blob id>"],
     "resolution": {"reason": "Modelled as …", "evidence": ["<content id>@<commit id>"]}}

An issue is open until it holds a `resolution`, which needs a reason and at least one exact
piece of evidence. That is the one status rule (`modelling_issue_status`); a Run's state and
an item's lifecycle mean other things. Pure.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.content.process.definition_values import DefinitionModel, is_unset
from dmw.kernel.reference_texts import (
    CollectionVersionRefText,
    ResultKeyText,
    StatementRefText,
    VersionRefText,
)

MODELLING_ISSUE_SCHEMA: Final = "dmw-modelling-issue/1"
MAXIMUM_OCCURRENCES: Final = 500
MAXIMUM_ISSUE_REFERENCES: Final = 50
MAXIMUM_QUOTE_LENGTH: Final = 2000
"""In code points; the web cuts a captured quote to it."""

_Text = Annotated[str, StringConstraints(max_length=20_000, pattern=r"\S")]
"""Free text with at least one character that is not white space."""
_Quote = Annotated[str, StringConstraints(min_length=1, max_length=MAXIMUM_QUOTE_LENGTH)]

EvidenceRefText = Annotated[
    StatementRefText | ResultKeyText | VersionRefText | CollectionVersionRefText,
    Field(union_mode="left_to_right"),
]
"""What shows an issue resolved: a statement, a Run's result, an item version or a content
version (the import that brought the change)."""


class ModellingIssueStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"


class IssueOccurrence(DefinitionModel):
    """One sighting: the statement it was seen in, with the words it rests on."""

    statement: StatementRefText
    quote: Annotated[_Quote | None, Field(exclude_if=is_unset)] = None


class IssueResolution(DefinitionModel):
    reason: _Text
    evidence: tuple[EvidenceRefText, ...] = Field(min_length=1, max_length=MAXIMUM_ISSUE_REFERENCES)


class ModellingIssue(DefinitionModel):
    problem: _Text
    """What is missing, and the distinction expected."""
    occurrences: tuple[IssueOccurrence, ...] = Field(default=(), max_length=MAXIMUM_OCCURRENCES)
    cqs: tuple[VersionRefText, ...] = Field(default=(), max_length=MAXIMUM_ISSUE_REFERENCES)
    """The competency question versions it bears on."""
    resolution: Annotated[IssueResolution | None, Field(exclude_if=is_unset)] = None

    @model_validator(mode="after")
    def _each_statement_once(self) -> Self:
        statements = [occurrence.statement for occurrence in self.occurrences]
        if len(set(statements)) != len(statements):
            message = "a statement is listed as an occurrence twice"
            raise ValueError(message)
        return self


def modelling_issue_status(issue: ModellingIssue) -> ModellingIssueStatus:
    return ModellingIssueStatus.OPEN if issue.resolution is None else ModellingIssueStatus.RESOLVED
