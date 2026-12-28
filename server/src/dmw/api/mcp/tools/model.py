"""`search_ontology_terms`, `read_ontology_slice`, `select_ontology_slice` and
`read_competency_questions` (mcp-endpoint.md, Tools): the model at the Thread's content
version, read in parts."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Literal, Self, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.content.public.process import OntologyTermKind
from dmw.content.public.project import (
    CompetencyQuestionVersion,
    Direction,
    MatchedField,
    ProjectItemKind,
    Relation,
    SliceRequest,
    SliceWalk,
    TextUnit,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.project import Edge, OntologyTerm, TermHit


class OntologyModuleVersion(McpToolSchema):
    reference: str
    version: str
    """The blob ID alone, as an edit names it in `based_on`."""

    @classmethod
    def of(cls, reference: VersionRef) -> Self:
        return cls(reference=str(reference), version=str(reference.version))

    @classmethod
    def in_card(cls, card: JsonValue) -> JsonValue:
        """Adapt module references in the content owner's JSON cards at the MCP boundary."""
        if isinstance(card, dict) and isinstance(module := card.get("module"), str):
            return {**card, "module": cls.of(VersionRef.parse(module)).model_dump(mode="json")}
        return card


class TermMatch(McpToolSchema):
    field: MatchedField
    text: str
    """The matched form as `text@language`; a long definition only around the query."""


class TermCard(McpToolSchema):
    iri: str
    kind: OntologyTermKind
    labels: list[str]
    definition: str | None
    module: OntologyModuleVersion
    deprecated: bool
    replaced_by: list[str]


class TermSearchCard(TermCard):
    matched: TermMatch
    """Why the term matched."""


def _card(term: OntologyTerm) -> TermCard:
    return TermCard(
        iri=term.iri,
        kind=term.kind,
        labels=[
            f"{label.text}@{label.language}" if label.language else label.text
            for label in term.labels
        ],
        definition=term.definition,
        module=OntologyModuleVersion.of(term.module),
        deprecated=term.deprecated,
        replaced_by=list(term.replaced_by),
    )


def _search_card(hit: TermHit[OntologyTerm]) -> TermSearchCard:
    return TermSearchCard(
        **dict(_card(hit.term)), matched=TermMatch(field=hit.field, text=hit.matched.tagged())
    )


def _content_version(context: ToolContext) -> CollectionVersionRef:
    return CollectionVersionRef.parse(context.loaded.view.bindings.content_version)


class SearchTermsInput(McpToolSchema):
    query: Annotated[str, Field(min_length=1, max_length=500)]
    """An IRI, a CURIE, or a label, alternative label, abbreviation or definition text."""
    term_kinds: list[OntologyTermKind] | None = None
    limit: Annotated[int, Field(ge=1)] = 20


class SearchTermsOutput(McpToolSchema):
    content_version: str
    terms: list[TermSearchCard]


class SearchOntologyTerms(TypedTool[SearchTermsInput]):
    name: ClassVar[str] = "search_ontology_terms"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Search the data model's terms", "Begriffe im Datenmodell suchen"
    )
    description: ClassVar[str] = (
        "Find ontology terms by IRI, CURIE, label, abbreviation or definition at the "
        "Thread's model version; term cards, best first, each with why it matched."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Searched the ontology for "{query}" → {terms:term|terms}',
        de="Ontologie nach „{query}“ durchsucht → {terms:Begriff|Begriffe}",
    )

    @property
    @override
    def input_model(self) -> type[SearchTermsInput]:
        return SearchTermsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SearchTermsOutput

    @override
    async def run(self, context: ToolContext, arguments: SearchTermsInput) -> ToolResult:
        version = _content_version(context)
        result = await context.content.ontology.search_terms(
            version,
            arguments.query,
            term_kinds=frozenset(arguments.term_kinds) if arguments.term_kinds else None,
            triggers=await context.content.term_alignments.trigger_properties(version),
            limit=min(arguments.limit, context.settings.maximum_search_results),
        )
        modules = sorted({str(hit.term.module) for hit in result.hits})
        return ToolResult(
            output=SearchTermsOutput(
                content_version=str(version), terms=[_search_card(hit) for hit in result.hits]
            ),
            recorded_arguments={"query": arguments.query},
            result_summary={"terms": len(result.hits)},
            references_read=(str(version), *modules),
        )


class SliceInput(McpToolSchema):
    iris: Annotated[list[str], Field(min_length=1)]
    """IRIs or CURIEs."""
    depth: Annotated[int, Field(ge=0, le=3)] = 1
    format: Literal["turtle", "term_cards"] = "term_cards"
    relations: list[Relation] | None = None
    """Widen only along these relations; none: parents, children and properties by domain or
    range."""
    direction: Direction = Direction.BOTH
    connect: bool = False
    """Add the shortest paths (at most four edges) joining the requested terms."""


class EdgeCard(McpToolSchema):
    source: str
    relation: Relation
    target: str
    via: str | None


def _edge(edge: Edge) -> EdgeCard:
    return EdgeCard(source=edge.source, relation=edge.relation, target=edge.target, via=edge.via)


class SliceOutput(McpToolSchema):
    content_version: str
    modules: list[OntologyModuleVersion]
    turtle: str | None
    terms: list[TermCard] | None
    edges: list[EdgeCard]
    paths: list[list[EdgeCard]]
    missing_iris: list[str]
    truncated: bool


class ReadOntologySlice(TypedTool[SliceInput]):
    name: ClassVar[str] = "read_ontology_slice"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Read part of the data model", "Teil des Datenmodells lesen"
    )
    description: ClassVar[str] = (
        "Read part of the ontology around some terms: depth 0 is the terms themselves, 1 "
        "adds parents, children and properties, 2 one more step. Name relations and a "
        "direction to walk only those (properties by domain or range, parents, restrictions), "
        "and set connect to add the shortest paths between the terms. Lists the edges."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read part of the ontology → {triples:statement|statements}",
        de="Teil der Ontologie gelesen → {triples:Aussage|Aussagen}",
    )

    @property
    @override
    def input_model(self) -> type[SliceInput]:
        return SliceInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SliceOutput

    @override
    async def run(self, context: ToolContext, arguments: SliceInput) -> ToolResult:
        settings = context.settings
        if len(arguments.iris) > settings.maximum_slice_iris or (
            arguments.depth > settings.maximum_slice_depth
        ):
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"A slice names at most {settings.maximum_slice_iris} IRIs and depth "
                f"{settings.maximum_slice_depth}.",
                details={"setting": "threads.mcp_endpoint.maximum_slice_iris"},
            )
        version = _content_version(context)
        walk = SliceWalk(
            relations=frozenset(arguments.relations) if arguments.relations else None,
            direction=arguments.direction,
            connect=arguments.connect,
        )
        sliced = await context.content.ontology.slice(
            version, arguments.iris, depth=arguments.depth, modules=None, walk=walk
        )
        content = sliced.content
        limit = settings.maximum_tool_result_characters
        turtle = content.turtle[:limit] if arguments.format == "turtle" else None
        truncated = arguments.format == "turtle" and len(content.turtle) > limit
        modules = [str(module) for module in sliced.modules_read]
        return ToolResult(
            output=SliceOutput(
                content_version=str(version),
                modules=[OntologyModuleVersion.of(module) for module in sliced.modules_read],
                turtle=turtle,
                terms=[_card(term) for term in content.terms]
                if arguments.format == "term_cards"
                else None,
                edges=[_edge(edge) for edge in content.edges],
                paths=[[_edge(edge) for edge in path] for path in content.paths],
                missing_iris=list(content.missing_iris),
                truncated=truncated,
            ),
            recorded_arguments={
                "iris": list(arguments.iris),
                "depth": arguments.depth,
                "format": arguments.format,
                "relations": [str(r) for r in arguments.relations or ()],
                "direction": str(arguments.direction),
                "connect": arguments.connect,
            },
            result_summary={"triples": content.triple_count, "truncated": truncated},
            references_read=(str(version), *modules),
        )


class SelectSliceInput(McpToolSchema):
    text: Annotated[str, Field(max_length=20_000)] = ""
    """A passage to find the terms of: the entry, a segment, or its expanded reading."""
    iris: Annotated[tuple[str, ...], Field(max_length=20)] = ()
    """Terms to include as anchors."""


class SliceTermCard(McpToolSchema):
    iri: str
    tier: str
    why: list[str]


class SelectSliceOutput(McpToolSchema):
    content_version: str
    modules: list[OntologyModuleVersion]
    slice: str
    """The slice as compact cards grouped by tier, each with why it is there."""
    terms: list[SliceTermCard]
    candidates: list[str]
    status: str


class SelectOntologySlice(TypedTool[SelectSliceInput]):
    name: ClassVar[str] = "select_ontology_slice"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Select the data model slice", "Datenmodell-Ausschnitt wählen"
    )
    description: ClassVar[str] = (
        "A first search through the ontology for a passage: the terms its words and the "
        "project's trigger forms name, their parents and the properties around them, each "
        "with why; small, so the context stays low. Widen with read_ontology_slice."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Selected an ontology slice → {terms:term|terms}",
        de="Ontologie-Ausschnitt gewählt → {terms:Begriff|Begriffe}",
    )

    @property
    @override
    def input_model(self) -> type[SelectSliceInput]:
        return SelectSliceInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SelectSliceOutput

    @override
    async def run(self, context: ToolContext, arguments: SelectSliceInput) -> ToolResult:
        passage = arguments.text.strip()
        if not passage and not arguments.iris:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A slice needs a passage or at least one IRI.",
                details={"field": "text", "rule": "required"},
            )
        version = _content_version(context)
        triggers = await context.content.term_alignments.trigger_properties(version)
        units = (TextUnit(text=arguments.text, segment=None, expanded=False),) if passage else ()
        request = SliceRequest(units=units, hints=tuple(arguments.iris))
        entry = await context.content.ontology.select_slice(version, request, triggers)
        modules = [str(module) for module in entry.modules_read]
        return ToolResult(
            output=SelectSliceOutput(
                content_version=str(version),
                modules=[OntologyModuleVersion.of(module) for module in entry.modules_read],
                slice=entry.text,
                terms=[
                    SliceTermCard(
                        iri=term.term.iri,
                        tier=str(term.tier),
                        why=[reason.detail for reason in term.reasons],
                    )
                    for term in entry.selected.terms
                ],
                candidates=[candidate.iri for candidate in entry.selected.candidates],
                status=str(entry.selected.status),
            ),
            recorded_arguments={"text": arguments.text, "iris": list(arguments.iris)},
            result_summary={"terms": len(entry.selected.terms)},
            references_read=(str(version), *modules),
        )


class QuestionsInput(McpToolSchema):
    tags: list[str] | None = None
    query: str | None = None
    include_sparql: bool = False
    limit: Annotated[int, Field(ge=1)] = 50


class QuestionCard(McpToolSchema):
    question_ref: str
    question: str
    tags: list[str]
    sparql: str | None
    example_answer: str | None
    expected_result: JsonValue
    """What the query must give for the question to pass; null: it is not checked (H-01)."""
    inference: str
    graph: str
    test_data: str | None
    """The test data, by item ID, the question is asked over; null: the model's examples."""


class QuestionsOutput(McpToolSchema):
    content_version: str
    questions: list[QuestionCard]


class ReadCompetencyQuestions(TypedTool[QuestionsInput]):
    name: ClassVar[str] = "read_competency_questions"
    title: ClassVar[ToolTitle] = ToolTitle("Read competency questions", "Kompetenzfragen lesen")
    description: ClassVar[str] = (
        "Read the competency questions at the Thread's model version, by tags or text."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read competency questions → {questions:question|questions}",
        de="Kompetenzfragen gelesen → {questions:Frage|Fragen}",
    )

    @property
    @override
    def input_model(self) -> type[QuestionsInput]:
        return QuestionsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return QuestionsOutput

    @override
    async def run(self, context: ToolContext, arguments: QuestionsInput) -> ToolResult:
        version = _content_version(context)
        project_content = context.content.project_content
        wanted = min(arguments.limit, context.settings.maximum_search_results)
        needle = (arguments.query or "").casefold()
        cards: list[QuestionCard] = []
        async for item in project_content.iter_items(version):
            if item.kind is not ProjectItemKind.COMPETENCY_QUESTION:
                continue
            opened = await project_content.open_item(item.reference)
            if not isinstance(opened, CompetencyQuestionVersion):
                continue
            question = opened.content
            if arguments.tags and not set(arguments.tags) & set(question.tags):
                continue
            if needle and needle not in question.question.casefold():
                continue
            cards.append(
                QuestionCard(
                    question_ref=str(item.reference),
                    question=question.question,
                    tags=list(question.tags),
                    sparql=question.sparql if arguments.include_sparql else None,
                    example_answer=question.example_answer,
                    expected_result=(
                        question.expected_result.model_dump(mode="json")
                        if question.expected_result is not None
                        else None
                    ),
                    inference=question.inference.value,
                    graph=question.graph.value,
                    test_data=question.test_data,
                )
            )
            if len(cards) >= wanted:
                break
        return ToolResult(
            output=QuestionsOutput(content_version=str(version), questions=cards),
            recorded_arguments={"tags": list(arguments.tags or []), "query": arguments.query},
            result_summary={"questions": len(cards)},
            references_read=(str(version), *(card.question_ref for card in cards)),
        )
