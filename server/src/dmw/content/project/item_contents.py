"""What a project item holds, per kind (D-8 to D-10, workflows.md W-1).

Content models are validated values: the API takes them as they are, and the file formats
(`item_files.py`) store them. An RDF item's Turtle is the text a user sends; what is
stored is its canonical form. Prompts, label lists, steps and Workflows are defined in
`dmw.content.process`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final, Literal, Self

from pydantic import (
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from dmw.content.domain.item_values import ContentModel, ItemName
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.capability_overrides import CapabilityOverridesContent
from dmw.content.process.definition_values import ItemIdText, is_unset
from dmw.content.process.label_lists import AbsoluteIri, LabelListContent
from dmw.content.process.prompts import PromptContent
from dmw.content.process.skills import SkillContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.question_provenance import QuestionProvenance
from dmw.kernel.checks import (
    AtLeastOneSolution,
    BooleanAnswer,
    ExactSolutions,
    ExpectedAnswer,
    InferenceMode,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef, VersionRef

MAXIMUM_TAGS: Final = 50
MAXIMUM_FOLDED_QUESTIONS: Final = 500
MAXIMUM_RECORDED_SHAPES: Final = 50

type QuestionText = Annotated[
    str, StringConstraints(min_length=1, max_length=2000, strip_whitespace=True)
]
type Tag = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]
type VariableName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,99}$")]


class CheckedGraph(StrEnum):
    """The graph a shapes item or competency question checks (process-governance.md PG-3).
    Ontology checks never see process triples, and process checks never see model triples."""

    MODEL = "model"
    """The ontology modules and few-shot examples of a model version."""
    PROCESS = "process"
    """The process graph of the version, in the DMW process ontology."""


def is_model_graph(graph: CheckedGraph) -> bool:
    """`model` is left out of every dump, so items written before PG-3 keep their bytes."""
    return graph is CheckedGraph.MODEL


class OntologyModuleContent(ContentModel):
    kind: Literal["ontology_module"]
    name: ItemName
    turtle: str = Field(description="The module as Turtle; stored in canonical form.")
    graph: CheckedGraph = Field(
        default=CheckedGraph.MODEL,
        exclude_if=is_model_graph,
        description="What the module extends: the domain model, or the DMW process ontology "
        "(`process`: a release of it, or an extension of it, ADR-0029 V-c).",
    )

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.ONTOLOGY_MODULE


class ShapesContent(ContentModel):
    kind: Literal["shapes"]
    name: ItemName
    turtle: str = Field(description="The SHACL shapes graph as Turtle; stored in canonical form.")
    inference: InferenceMode = Field(
        default=InferenceMode.NONE,
        description="What the shapes see: the model as written (none) or with its OWL 2 RL "
        "closure.",
    )
    graph: CheckedGraph = Field(
        default=CheckedGraph.MODEL,
        exclude_if=is_model_graph,
        description="What the shapes check: the model, or the process graph (PG-3).",
    )
    recorded_shapes: tuple[AbsoluteIri, ...] = Field(
        default=(),
        exclude_if=lambda shapes: not shapes,
        max_length=MAXIMUM_RECORDED_SHAPES,
        description="Node shapes of this graph that judge the data as recorded, without "
        "reasoning or derivation rules, whatever `inference` says (checks.md DR-3).",
    )

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.SHAPES


class BooleanExpectedResult(ContentModel):
    kind: Literal["boolean"]
    value: bool

    def to_expected_answer(self) -> ExpectedAnswer:
        return BooleanAnswer(self.value)


class AtLeastOneSolutionExpectedResult(ContentModel):
    kind: Literal["at_least_one_solution"]

    def to_expected_answer(self) -> ExpectedAnswer:
        return AtLeastOneSolution()


class SolutionsExpectedResult(ContentModel):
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


class FoldedQuestion(ContentModel):
    """A question a curator folded into the one that records it (D6 fold, built
    provisionally, awaiting acceptance): its words and where it was imported from, so a CQ
    Manager re-import doesn't bring it back. Its versions stay in the content history."""

    item_id: ItemIdText
    question: QuestionText
    provenance: QuestionProvenance | None = Field(default=None, exclude_if=is_unset)


class CompetencyQuestionContent(ContentModel):
    kind: Literal["competency_question"]
    question: QuestionText
    provenance: QuestionProvenance | None = None
    folded: tuple[FoldedQuestion, ...] = Field(
        default=(),
        max_length=MAXIMUM_FOLDED_QUESTIONS,
        exclude_if=lambda folded: not folded,
        description="The questions folded into this one, in the order folded; left out "
        "when none, so questions stored before folds keep their bytes.",
    )
    sparql: str | None = Field(
        min_length=1,
        max_length=100_000,
        description="SPARQL 1.1 query that answers the question; checked by the check engine.",
    )
    example_answer: str | None = Field(
        max_length=10_000, description="An answer in words, for people; never compared."
    )
    expected_result: ExpectedResult | None = Field(
        description="What the query must give for the check to pass; null: the query runs, "
        "but the question is not checked and never passes (H-01)."
    )
    test_data: ItemIdText | None = Field(
        default=None,
        exclude_if=is_unset,
        description="The few-shot example with expected violations, by item ID, that the "
        "question is asked over, alone with the model (X-05); null: the model with its "
        "other examples.",
    )
    inference: InferenceMode = Field(
        default=InferenceMode.OWL_2_RL,
        description="Whether the query sees the model's OWL 2 RL closure.",
    )
    graph: CheckedGraph = Field(
        default=CheckedGraph.MODEL,
        exclude_if=is_model_graph,
        description="What the query asks: the model, or the process graph (PG-4).",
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


class ExpectedViolation(ContentModel):
    """A violation the shapes must report on test data: the focus node, an IRI in N-Triples
    syntax, and the SHACL constraint component that finds it."""

    focus: Annotated[str, StringConstraints(pattern=r"^<[^<>\s\"{}|^`\\]+>$")]
    rule: Annotated[str, StringConstraints(pattern=r"^sh:[A-Za-z]+ConstraintComponent$")]


class FewShotExampleContent(ContentModel):
    """An input text and the output a step should give for it (reviews.md R-6)."""

    kind: Literal["few_shot_example"]
    name: ItemName
    input_text: str = Field(
        min_length=1, max_length=100_000, description="The text the example shows."
    )
    source: str | None = Field(
        description="Where the input comes from: a SegmentRef or a VersionRef, or null."
    )
    output_turtle: str = Field(
        description="The expected output graph as Turtle; stored in canonical form."
    )
    notes: str = Field(max_length=10_000, description="For people; Markdown, may be empty.")
    tags: tuple[Tag, ...] = Field(max_length=MAXIMUM_TAGS)
    expected_violations: tuple[ExpectedViolation, ...] | None = Field(
        default=None,
        exclude_if=is_unset,
        max_length=1000,
        description="Test data (X-05): the example is checked alone with the model, and the "
        "shapes must report exactly these violations; empty: it must conform. Null: an "
        "ordinary example, checked with the model and the other examples.",
    )

    @field_validator("tags", mode="after")
    @classmethod
    def _tags_are_sorted_and_unique(cls, tags: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(sorted(set(tags)))

    @field_validator("source", mode="after")
    @classmethod
    def _source_is_a_reference(cls, source: str | None) -> str | None:
        if source is None:
            return None
        try:
            parsed: SegmentRef | VersionRef = (
                SegmentRef.parse(source)
                if SEGMENT_SEPARATOR in source
                else VersionRef.parse(source)
            )
        except DmwError as error:
            message = f"source must be a SegmentRef or VersionRef: {error.message}"
            raise ValueError(message) from error
        return str(parsed)

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.FEW_SHOT_EXAMPLE


class DerivationRuleContent(ContentModel):
    """A SPARQL CONSTRUCT that adds derived triples to the model's closure in every check
    (checks.md DR-1): the derived graph is rebuilt from it, never stored."""

    kind: Literal["derivation_rule"]
    name: ItemName
    sparql: str = Field(
        min_length=1,
        max_length=100_000,
        description="A SPARQL 1.1 CONSTRUCT query whose template has no blank nodes; checked "
        "by the check engine. Rules run in the order of their names.",
    )

    @field_validator("sparql", mode="after")
    @classmethod
    def _sparql_has_lf_line_ends(cls, sparql: str) -> str:
        """As stored: LF line ends, no blank lines around it, so a file reads back equal."""
        return sparql.replace("\r\n", "\n").replace("\r", "\n").strip("\n")

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.DERIVATION_RULE


type RdfGraphContent = OntologyModuleContent | ShapesContent
type ProcessDefinitionContent = (
    PromptContent
    | LabelListContent
    | StepContent
    | WorkflowContent
    | ToolContent
    | SkillContent
    | ArtifactContent
    | CapabilityOverridesContent
)
type AnyItemContent = (
    OntologyModuleContent
    | ShapesContent
    | CompetencyQuestionContent
    | FewShotExampleContent
    | DerivationRuleContent
    | PromptContent
    | LabelListContent
    | StepContent
    | WorkflowContent
    | ToolContent
    | SkillContent
    | ArtifactContent
    | CapabilityOverridesContent
)
type ItemContent = Annotated[AnyItemContent, Field(discriminator="kind")]
"""Any item's content, told apart by `kind`: the form API bodies accept."""
