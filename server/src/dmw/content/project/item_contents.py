"""What a project item holds, per kind, and the edits a change set applies (D-8 to D-10).

Content models are validated values: the API takes them as they are, and the file formats
(`rdf_item_files.py`, `competency_question_files.py`) store them. An RDF item's Turtle is
the text a user sends; what is stored is its canonical form.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.checks import (
    AtLeastOneSolution,
    BooleanAnswer,
    ExactSolutions,
    ExpectedAnswer,
    InferenceMode,
)

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId

MAXIMUM_TAGS: Final = 50

type ItemName = Annotated[
    str,
    StringConstraints(
        pattern=r"^[^\s\x00-\x1f\x7f](?:[^\x00-\x1f\x7f]{0,198}[^\s\x00-\x1f\x7f])?$"
    ),
]
"""A display name: 1 to 200 characters on one line, no surrounding whitespace."""
type QuestionText = Annotated[
    str, StringConstraints(min_length=1, max_length=2000, strip_whitespace=True)
]
type Tag = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]
type VariableName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,99}$")]


class _Content(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class OntologyModuleContent(_Content):
    kind: Literal["ontology_module"]
    name: ItemName
    turtle: str = Field(description="The module as Turtle; stored in canonical form.")

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.ONTOLOGY_MODULE


class ShapesContent(_Content):
    kind: Literal["shapes"]
    name: ItemName
    turtle: str = Field(description="The SHACL shapes graph as Turtle; stored in canonical form.")
    inference: InferenceMode = Field(
        default=InferenceMode.NONE,
        description="What the shapes see: the model as written (none) or with its OWL 2 RL "
        "closure.",
    )

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.SHAPES


class BooleanExpectedResult(_Content):
    kind: Literal["boolean"]
    value: bool

    def to_expected_answer(self) -> ExpectedAnswer:
        return BooleanAnswer(self.value)


class AtLeastOneSolutionExpectedResult(_Content):
    kind: Literal["at_least_one_solution"]

    def to_expected_answer(self) -> ExpectedAnswer:
        return AtLeastOneSolution()


class SolutionsExpectedResult(_Content):
    """The exact multiset of solutions; terms in N-Triples syntax, `null` for unbound."""

    kind: Literal["solutions"]
    variables: tuple[VariableName, ...] = Field(min_length=1)
    rows: tuple[tuple[str | None, ...], ...]

    @model_validator(mode="after")
    def _rows_fit_the_variables(self) -> Self:
        if len(set(self.variables)) != len(self.variables):
            message = "variables must be unique"
            raise ValueError(message)
        if any(len(row) != len(self.variables) for row in self.rows):
            message = "every row has one term (or null) per variable"
            raise ValueError(message)
        return self

    def to_expected_answer(self) -> ExpectedAnswer:
        return ExactSolutions(variables=self.variables, rows=self.rows)


type ExpectedResult = Annotated[
    BooleanExpectedResult | AtLeastOneSolutionExpectedResult | SolutionsExpectedResult,
    Field(discriminator="kind"),
]


class CompetencyQuestionContent(_Content):
    kind: Literal["competency_question"]
    question: QuestionText
    sparql: str | None = Field(
        min_length=1,
        max_length=100_000,
        description="SPARQL 1.1 query that answers the question; checked by the check engine.",
    )
    example_answer: str | None = Field(
        max_length=10_000, description="An answer in words, for people; never compared."
    )
    expected_result: ExpectedResult | None = Field(
        description="What the query must give for the check to pass; null: it passes if it runs."
    )
    inference: InferenceMode = Field(
        default=InferenceMode.OWL_2_RL,
        description="Whether the query sees the model's OWL 2 RL closure.",
    )
    tags: tuple[Tag, ...] = Field(max_length=MAXIMUM_TAGS)

    @field_validator("tags", mode="after")
    @classmethod
    def _tags_are_sorted_and_unique(cls, tags: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(sorted(set(tags)))

    @model_validator(mode="after")
    def _expected_result_needs_a_query(self) -> Self:
        if self.expected_result is not None and self.sparql is None:
            message = "an expected result needs a SPARQL query"
            raise ValueError(message)
        return self

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.COMPETENCY_QUESTION


type RdfGraphContent = OntologyModuleContent | ShapesContent
type AnyItemContent = OntologyModuleContent | ShapesContent | CompetencyQuestionContent
type ItemContent = Annotated[AnyItemContent, Field(discriminator="kind")]
"""Any item's content, told apart by `kind`: the form API bodies accept."""


@dataclass(frozen=True, slots=True)
class CreateItem:
    """A new item; it gets a new item ID."""

    content: AnyItemContent


@dataclass(frozen=True, slots=True)
class ReplaceItem:
    """New content for an existing item of the same kind."""

    item_id: ItemId
    content: AnyItemContent


@dataclass(frozen=True, slots=True)
class RemoveItem:
    kind: ProjectItemKind
    item_id: ItemId


type ItemEdit = CreateItem | ReplaceItem | RemoveItem
