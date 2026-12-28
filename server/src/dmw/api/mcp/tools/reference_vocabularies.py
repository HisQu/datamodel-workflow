"""`search_reference_vocabularies` and `read_reference_concept` (mcp-endpoint.md, Reference
vocabularies): the vocabularies the project binds to the role `reference_vocabularies`
(checks.md TA-1), read in parts at the Thread's content version, without a model."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import (
    CallLine,
    McpToolSchema,
    ToolResult,
    ToolTitle,
    TypedTool,
    found_call_line,
)
from dmw.content.public.reviews import ReferenceSearch, ReferenceTermKind
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.services import BoundVocabularies
    from dmw.threads import ToolCallLine

DEFAULT_TOKEN_BUDGET: Final = 1500
MAXIMUM_TOKEN_BUDGET: Final = 8000

NameText = Annotated[str, Field(min_length=1, max_length=200)]


def _content_version(context: ToolContext) -> CollectionVersionRef:
    return CollectionVersionRef.parse(context.loaded.view.bindings.content_version)


class VocabularySummary(McpToolSchema):
    name: str
    version: str | None
    """The artifact version read; `None` if it could not be read."""
    terms: int
    problem: str | None


def _summaries(bound: BoundVocabularies) -> list[VocabularySummary]:
    return [
        VocabularySummary(
            name=summary.name,
            version=summary.reference,
            terms=summary.terms,
            problem=summary.problem,
        )
        for summary in bound.summaries
    ]


def _references(bound: BoundVocabularies) -> tuple[str, ...]:
    return (
        str(bound.content_version),
        *(summary.reference for summary in bound.summaries if summary.reference is not None),
    )


class SearchReferenceInput(McpToolSchema):
    query: Annotated[str, Field(min_length=1, max_length=500)]
    """Label, alternative label, trigger form, IRI local name or definition text, in any
    language; case and accents are ignored."""
    vocabularies: Annotated[list[NameText], Field(max_length=4)] | None = None
    """Vocabulary names as the result lists them; all bound vocabularies if omitted."""
    kinds: list[ReferenceTermKind] | None = None
    offset: Annotated[int, Field(ge=0)] = 0
    limit: Annotated[int, Field(ge=1)] = 10
    token_budget: Annotated[int, Field(ge=200, le=MAXIMUM_TOKEN_BUDGET)] = DEFAULT_TOKEN_BUDGET
    """At most this many tokens of cards (estimated); the first card always comes."""


class SearchReferenceOutput(McpToolSchema):
    content_version: str
    vocabularies: list[VocabularySummary]
    total_matches: int
    cards: list[JsonValue]
    """Per hit: iri, vocabulary, kind, labels, a definition excerpt, parents (iri and
    label), what matched, and up to five alternative labels and trigger forms."""
    next_offset: int | None
    """Pass as `offset` for the next page; `None` after the last match."""
    cut_by_budget: bool


class SearchReferenceVocabularies(TypedTool[SearchReferenceInput]):
    name: ClassVar[str] = "search_reference_vocabularies"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Search reference vocabularies", "Referenzvokabulare durchsuchen"
    )
    description: ClassVar[str] = (
        "Search the reference vocabularies the project binds (consulted, never imported) by "
        "label, alternative label, trigger form or definition, in any language; compact "
        "cards, paged, within a token budget. Use before proposing a term, to find the "
        "concept it should map to and avoid duplicates."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en=(
            'Searched reference vocabularies for "{query}" → '
            "{matches:match|matches}, {cards:card|cards}"
        ),
        de="Referenzvokabulare nach „{query}“ durchsucht → {matches} Treffer, {cards:Karte|Karten}",
    )

    @property
    @override
    def input_model(self) -> type[SearchReferenceInput]:
        return SearchReferenceInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SearchReferenceOutput

    @override
    async def run(self, context: ToolContext, arguments: SearchReferenceInput) -> ToolResult:
        settings = context.settings
        characters_per_token = context.threads.settings.preparation.estimated_characters_per_token
        result = await context.content.reference_vocabularies.search(
            _content_version(context),
            ReferenceSearch(
                query=arguments.query,
                vocabularies=frozenset(arguments.vocabularies) if arguments.vocabularies else None,
                kinds=frozenset(arguments.kinds) if arguments.kinds else None,
                offset=arguments.offset,
                limit=min(arguments.limit, settings.maximum_search_results),
                maximum_characters=min(
                    arguments.token_budget * characters_per_token,
                    settings.maximum_tool_result_characters,
                ),
            ),
        )
        page = result.page
        bound = result.vocabularies
        return ToolResult(
            output=SearchReferenceOutput(
                content_version=str(bound.content_version),
                vocabularies=_summaries(bound),
                total_matches=page.total_matches,
                cards=list(page.cards),
                next_offset=page.next_offset,
                cut_by_budget=page.cut_by_budget,
            ),
            recorded_arguments={
                "query": arguments.query,
                "vocabularies": list(arguments.vocabularies or []),
                "kinds": [kind.value for kind in arguments.kinds or []],
                "offset": arguments.offset,
                "limit": arguments.limit,
                "token_budget": arguments.token_budget,
            },
            result_summary={"matches": page.total_matches, "cards": len(page.cards)},
            references_read=_references(bound),
        )


class ReadReferenceConceptInput(McpToolSchema):
    iri: Annotated[str, Field(min_length=1, max_length=2000)]
    vocabulary: NameText | None = None
    """Only this vocabulary; the first bound one that declares the IRI if omitted."""


class ReadReferenceConceptOutput(McpToolSchema):
    content_version: str
    vocabularies: list[VocabularySummary]
    concept: JsonValue | None
    """All labels, trigger forms, definitions, examples and notes, mappings, and the
    neighbourhood: parents, children, siblings, related terms and properties using it (each
    list at most 50, with its total). `None` if no bound vocabulary declares the IRI:
    never invent one."""


class ReadReferenceConcept(TypedTool[ReadReferenceConceptInput]):
    name: ClassVar[str] = "read_reference_concept"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Look up a reference concept", "Referenzbegriff nachschlagen"
    )
    description: ClassVar[str] = (
        "Read one concept of a bound reference vocabulary by IRI, in full, with its parents, "
        "children, siblings and related terms."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Looked up reference concept {iri} → {outcome}",
        de="Referenzbegriff {iri} nachgeschlagen → {outcome}",
    )

    @override
    def summarize(
        self, arguments: dict[str, JsonValue], result_summary: dict[str, JsonValue]
    ) -> ToolCallLine | None:
        if self.call_line is None:
            return None
        return found_call_line(self.call_line, arguments, result_summary)

    @property
    @override
    def input_model(self) -> type[ReadReferenceConceptInput]:
        return ReadReferenceConceptInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadReferenceConceptOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadReferenceConceptInput) -> ToolResult:
        result = await context.content.reference_vocabularies.concept(
            _content_version(context), arguments.iri, arguments.vocabulary
        )
        bound = result.vocabularies
        return ToolResult(
            output=ReadReferenceConceptOutput(
                content_version=str(bound.content_version),
                vocabularies=_summaries(bound),
                concept=result.concept,
            ),
            recorded_arguments={"iri": arguments.iri, "vocabulary": arguments.vocabulary},
            result_summary={"found": result.concept is not None},
            references_read=_references(bound),
        )
