"""`search_dmw_vocabulary` and `read_dmw_term` (mcp-endpoint.md, DMW vocabularies): DMW's
process ontology `dmwp:` and terms vocabulary `dmwt:`, read in parts, so an agent finds
the class a project term should extend without reading the files whole. The process
ontology is the core of the Thread's pinned closure, as the checks and the type model read
it (`model_closure.py`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Literal, override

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
from dmw.content.public.process import (
    dmw_vocabulary_summaries,
    read_dmw_term,
    search_dmw_vocabularies,
)
from dmw.content.public.reviews import ReferenceSearch, ReferenceTermKind
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.process import OntologyCore
    from dmw.threads import ToolCallLine

DEFAULT_TOKEN_BUDGET: Final = 1500
MAXIMUM_TOKEN_BUDGET: Final = 8000

type DmwVocabularyName = Literal["dmw-process", "dmw-terms"]


class DmwVocabulary(McpToolSchema):
    name: str
    version: str
    """The exact version read: the name and the file's SHA-256."""
    namespace: str
    terms: int


async def _core(context: ToolContext) -> OntologyCore:
    """The DMW process ontology of the Thread's pinned closure."""
    version = CollectionVersionRef.parse(context.loaded.view.bindings.content_version)
    return await context.content.model_closures.core(version)


def _vocabularies(core: OntologyCore) -> list[DmwVocabulary]:
    return [
        DmwVocabulary(
            name=summary.name,
            version=summary.reference,
            namespace=summary.namespace,
            terms=summary.terms,
        )
        for summary in dmw_vocabulary_summaries(core)
    ]


class SearchDmwVocabularyInput(McpToolSchema):
    query: Annotated[str, Field(min_length=1, max_length=500)]
    """Label, another field's word for the term (alternative label), IRI local name or
    definition text; case and accents are ignored."""
    vocabularies: list[DmwVocabularyName] | None = None
    """Both if omitted."""
    kinds: list[ReferenceTermKind] | None = None
    offset: Annotated[int, Field(ge=0)] = 0
    limit: Annotated[int, Field(ge=1)] = 10
    token_budget: Annotated[int, Field(ge=200, le=MAXIMUM_TOKEN_BUDGET)] = DEFAULT_TOKEN_BUDGET
    """At most this many tokens of cards (estimated); the first card always comes."""


class SearchDmwVocabularyOutput(McpToolSchema):
    vocabularies: list[DmwVocabulary]
    total_matches: int
    cards: list[JsonValue]
    """Per hit: iri, vocabulary, kind, labels, a definition excerpt, parents (iri and
    label), what matched; `abstract` or `reserved_for` on a `dmwp:` term that is no type
    to use."""
    next_offset: int | None
    """Pass as `offset` for the next page; `None` after the last match."""
    cut_by_budget: bool


class SearchDmwVocabulary(TypedTool[SearchDmwVocabularyInput]):
    name: ClassVar[str] = "search_dmw_vocabulary"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Search DMW's vocabularies", "DMW-Vokabulare durchsuchen"
    )
    description: ClassVar[str] = (
        "Search DMW's own vocabularies, the process ontology dmwp: and the terms "
        "vocabulary dmwt:, by label, another field's word (such as pipeline or pull request), "
        "local name or definition; compact cards, paged, "
        "within a token budget. Use to find the DMW class a project term extends."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Searched DMW vocabularies for "{query}" → {matches:match|matches}, {cards:card|cards}',
        de="DMW-Vokabulare nach „{query}“ durchsucht → {matches} Treffer, {cards:Karte|Karten}",
    )

    @property
    @override
    def input_model(self) -> type[SearchDmwVocabularyInput]:
        return SearchDmwVocabularyInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SearchDmwVocabularyOutput

    @override
    async def run(self, context: ToolContext, arguments: SearchDmwVocabularyInput) -> ToolResult:
        settings = context.settings
        characters_per_token = context.threads.settings.preparation.estimated_characters_per_token
        core = await _core(context)
        page = search_dmw_vocabularies(
            core,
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
        vocabularies = _vocabularies(core)
        return ToolResult(
            output=SearchDmwVocabularyOutput(
                vocabularies=vocabularies,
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
            references_read=tuple(vocabulary.version for vocabulary in vocabularies),
        )


class ReadDmwTermInput(McpToolSchema):
    iri: Annotated[str, Field(min_length=1, max_length=2000)]


class ReadDmwTermOutput(McpToolSchema):
    vocabularies: list[DmwVocabulary]
    term: JsonValue | None
    """All labels and definitions, and the neighbourhood: parents, children, siblings and
    the properties that take it as domain or range (each list at most 50, with its total).
    `None` if no DMW vocabulary declares the IRI: never invent one."""


class ReadDmwTerm(TypedTool[ReadDmwTermInput]):
    name: ClassVar[str] = "read_dmw_term"
    title: ClassVar[ToolTitle] = ToolTitle("Look up a DMW term", "DMW-Begriff nachschlagen")
    description: ClassVar[str] = (
        "Read one term of DMW's own vocabularies (dmwp:, dmwt:) by IRI, with its parents, "
        "children, siblings and the properties that use it. The core only: for a project's "
        "or library's type, or a type as this Thread's pinned closure has it, read_data_type."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Looked up DMW term {iri} → {outcome}",
        de="DMW-Begriff {iri} nachgeschlagen → {outcome}",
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
    def input_model(self) -> type[ReadDmwTermInput]:
        return ReadDmwTermInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadDmwTermOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadDmwTermInput) -> ToolResult:
        core = await _core(context)
        term = read_dmw_term(core, arguments.iri)
        vocabularies = _vocabularies(core)
        return ToolResult(
            output=ReadDmwTermOutput(vocabularies=vocabularies, term=term),
            recorded_arguments={"iri": arguments.iri},
            result_summary={"found": term is not None},
            references_read=tuple(vocabulary.version for vocabulary in vocabularies),
        )
