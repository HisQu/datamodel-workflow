"""`read_source_text`, `search_corpus` and `describe_corpus` (mcp-endpoint.md, Tools)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Literal, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.content.public.corpus import describe_corpus_version
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, SegmentPath, SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.corpus import DocumentVersion, Segment
    from dmw.kernel.refs import SegmentStep


class ReadSourceTextInput(McpToolSchema):
    reference: Annotated[str, Field(min_length=1, max_length=300)]
    """A document `<item id>@<blob>`, a segment `<item id>@<blob>#<path>`, or a document
    key, resolved at the Thread's corpus version."""
    offset: Annotated[int, Field(ge=0)] = 0
    """Where to start, in code points of the text."""
    max_characters: Annotated[int, Field(ge=1)] | None = None
    include_segments: bool = False


class SegmentOutline(McpToolSchema):
    path: str
    segment: str
    start: int
    end: int


class ReadSourceTextOutput(McpToolSchema):
    document: str
    segment: str | None
    key: str
    metadata: dict[str, str]
    text: str
    offset: int
    total_characters: int
    truncated: bool
    segments: list[SegmentOutline] | None


class ReadSourceText(TypedTool[ReadSourceTextInput]):
    name: ClassVar[str] = "read_source_text"
    title: ClassVar[ToolTitle] = ToolTitle("Read a document", "Dokument lesen")
    description: ClassVar[str] = (
        "Read a document or one segment of it, at an exact version, in pages. Name it by "
        "version reference, segment reference or document key."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read {name} → {characters:character|characters}",
        de="{name} gelesen → {characters} Zeichen",
    )

    @property
    @override
    def input_model(self) -> type[ReadSourceTextInput]:
        return ReadSourceTextInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadSourceTextOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadSourceTextInput) -> ToolResult:
        version, segment_reference = await _resolve(context, arguments.reference)
        document = version.document
        segment: Segment = document.root_segment
        path: tuple[SegmentStep, ...] = ()
        if segment_reference is not None:
            found = document.root_segment.descendant(segment_reference.segment_path)
            if found is None:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "The document version has no segment at this path.",
                    details={"resource_kind": "segment"},
                )
            segment, path = found, segment_reference.segment_path.steps
        text = document.text_of(segment)
        limit = min(
            arguments.max_characters or context.settings.maximum_tool_result_characters,
            context.settings.maximum_tool_result_characters,
        )
        page = text[arguments.offset : arguments.offset + limit]
        truncated = arguments.offset + len(page) < len(text)
        output = ReadSourceTextOutput(
            document=str(version.reference),
            segment=str(segment_reference) if segment_reference is not None else None,
            key=document.key,
            metadata=dict(document.metadata),
            text=page,
            offset=arguments.offset,
            total_characters=len(text),
            truncated=truncated,
            segments=(
                _outline(version.reference, segment, path) if arguments.include_segments else None
            ),
        )
        read = str(segment_reference) if segment_reference is not None else str(version.reference)
        return ToolResult(
            output=output,
            recorded_arguments={
                "reference": arguments.reference,
                "offset": arguments.offset,
                "max_characters": arguments.max_characters,
            },
            result_summary={
                "name": document.metadata.get("title") or document.key,
                "reference": read,
                "kind": "document",
                "characters": len(page),
                "truncated": truncated,
            },
            references_read=(read,),
        )


def exact_reference(reference: str) -> VersionRef | SegmentRef | None:
    """The exact document version or segment `reference` names, or `None` when it is no such
    reference and so a document key, which may hold "@" (threads.md T-3a)."""
    try:
        return SegmentRef.parse(reference) if "#" in reference else VersionRef.parse(reference)
    except DmwError:
        return None


async def _resolve(
    context: ToolContext, reference: str
) -> tuple[DocumentVersion, SegmentRef | None]:
    corpora = context.content.corpora
    exact = exact_reference(reference)
    if exact is not None:
        # The agent names an exact version: it must be this project's (security review M-3).
        project_id = context.loaded.thread.project_id
        await context.content.collection_versions.require_in_project(project_id, exact)
        if isinstance(exact, SegmentRef):
            return await corpora.open_document(exact.document), exact
        return await corpora.open_document(exact), None
    corpus_text = context.loaded.view.bindings.corpus_version
    if corpus_text is None:
        return await _by_key_in_project(context, reference), None
    corpus_version = CollectionVersionRef.parse(corpus_text)
    document = await corpora.find_document_by_key(corpus_version, reference)
    if document is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The Thread's corpus version has no document with this key, and it is no exact "
            "version reference ('<item id>@<blob>').",
            details={"resource_kind": "document", "key": reference},
        )
    return document, None


async def _by_key_in_project(context: ToolContext, key: str) -> DocumentVersion:
    """A Run that binds no corpus reads what its person may read (threads.md T-3a): the
    document with this key in the project's corpora, each at its latest version. One must
    match; several are named by exact reference, for the agent to pick."""
    corpora = context.content.corpora
    found: list[DocumentVersion] = []
    for latest in await _project_corpus_versions(context):
        document = await corpora.find_document_by_key(latest, key)
        if document is not None:
            found.append(document)
    if len(found) == 1:
        return found[0]
    if not found:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No corpus of the project has a document with this key, and it is no exact "
            "version reference ('<item id>@<blob>').",
            details={"resource_kind": "document", "key": key},
        )
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        "Several corpora of the project have a document with this key; name one by its exact "
        "reference.",
        details={
            "field": "reference",
            "rule": "ambiguous_key",
            "references": [str(document.reference) for document in found],
        },
    )


async def _readable_corpus_versions(context: ToolContext) -> list[CollectionVersionRef]:
    """The corpus versions a Run reads (threads.md T-3a): the one it binds, or each of the
    project's (`_project_corpus_versions`) where it binds none."""
    bound = context.loaded.view.bindings.corpus_version
    if bound is not None:
        return [CollectionVersionRef.parse(bound)]
    return await _project_corpus_versions(context)


async def _project_corpus_versions(context: ToolContext) -> list[CollectionVersionRef]:
    """The latest version of each of the project's corpora that is not archived: what a Run
    that binds no corpus reads (threads.md T-3a)."""
    corpora = context.content.corpora
    return [
        await corpora.latest_version(record.collection_id)
        for record in await corpora.list_corpora(context.loaded.thread.project_id)
        if record.archived_at is None
    ]


def _outline(
    reference: VersionRef, segment: Segment, path: tuple[SegmentStep, ...]
) -> list[SegmentOutline]:
    outline: list[SegmentOutline] = []

    def walk(current: Segment, steps: tuple[SegmentStep, ...]) -> None:
        for child in current.children:
            child_steps = (*steps, child.step)
            child_path = SegmentPath(child_steps)
            outline.append(
                SegmentOutline(
                    path=str(child_path),
                    segment=str(SegmentRef(document=reference, segment_path=child_path)),
                    start=child.start,
                    end=child.end,
                )
            )
            walk(child, child_steps)

    walk(segment, path)
    return outline


class SearchCorpusInput(McpToolSchema):
    query: Annotated[
        str,
        Field(
            min_length=1,
            max_length=500,
            description="Words, all required in a document; a bare word matches the words it "
            'starts; "…" a phrase of whole words within one segment; OR between alternatives; '
            "word~1 or word~2 fuzzy where the installation has it. Commands narrow it: "
            "/type:raw|annotated|ontology, /scoring:constant, /search_ontology, "
            "/header_label:[key,key=value], /subentry_label:[…].",
        ),
    ]
    segment_type: str | None = None
    limit: Annotated[int, Field(ge=1)] = 20


class CorpusHit(McpToolSchema):
    segment: str | None
    document: str
    document_key: str
    snippet: str
    score: float


class SearchCorpusOutput(McpToolSchema):
    corpus_versions: list[str] = Field(
        description="The corpus versions searched: the Thread's, or each of the project's where "
        "it binds none. A hit's `document` is its exact version in one of them."
    )
    hits: list[CorpusHit]
    index: Literal["ready", "preparing"] = Field(
        default="ready",
        description="`preparing`: the version's search index is still being prepared, so its "
        "words were not searched yet and an empty list proves nothing; search again in a minute.",
    )


class SearchCorpus(TypedTool[SearchCorpusInput]):
    name: ClassVar[str] = "search_corpus"
    title: ClassVar[ToolTitle] = ToolTitle("Search the corpus", "Korpus durchsuchen")
    description: ClassVar[str] = (
        "Search the Thread's corpus version (each of the project's corpora where it binds "
        "none): documents that hold every word of the query, each with the segment where it "
        "matches most, a snippet and its exact version for read_source_text."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Searched the corpus for "{query}" → {hits:passage|passages}',
        de="Korpus nach „{query}“ durchsucht → {hits:Passage|Passagen}",
    )

    @property
    @override
    def input_model(self) -> type[SearchCorpusInput]:
        return SearchCorpusInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SearchCorpusOutput

    @override
    async def run(self, context: ToolContext, arguments: SearchCorpusInput) -> ToolResult:
        versions = await _readable_corpus_versions(context)
        result = await context.content.corpus_search.search(
            versions,
            arguments.query,
            segment_type=arguments.segment_type,
            limit=min(arguments.limit, context.settings.maximum_search_results),
        )
        hits = [
            CorpusHit(
                segment=str(hit.segment) if hit.segment is not None else None,
                document=str(hit.document),
                document_key=hit.document_key,
                snippet=hit.snippet.text,
                score=hit.score,
            )
            for hit in result.hits
        ]
        searched = [str(version) for version in versions]
        return ToolResult(
            output=SearchCorpusOutput(
                corpus_versions=searched, hits=hits, index=result.index.value
            ),
            recorded_arguments={"query": arguments.query, "segment_type": arguments.segment_type},
            result_summary={"hits": len(hits)},
            references_read=tuple(searched),
        )


class DescribeCorpusInput(McpToolSchema):
    pass


class CorpusDescriptionBody(McpToolSchema):
    corpus_version: str
    documents: int
    described_documents: int
    """The first documents `segment_types` and `metadata_keys` count."""
    segment_types: dict[str, int]
    metadata_keys: list[str]


class DescribeCorpusOutput(McpToolSchema):
    corpora: list[CorpusDescriptionBody]


class DescribeCorpus(TypedTool[DescribeCorpusInput]):
    name: ClassVar[str] = "describe_corpus"
    title: ClassVar[ToolTitle] = ToolTitle("Describe the corpus", "Korpus beschreiben")
    description: ClassVar[str] = (
        "What the Thread's corpus version holds (each of the project's corpora where it binds "
        "none), in counts and kinds only: documents, segments by type, metadata keys. No text. "
        "Segment types and metadata keys count the first `described_documents` of `documents`: "
        "where that is fewer, they describe a sample, so say so."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Described the corpus → {documents:document|documents}",
        de="Korpus beschrieben → {documents:Dokument|Dokumente}",
    )

    @property
    @override
    def input_model(self) -> type[DescribeCorpusInput]:
        return DescribeCorpusInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return DescribeCorpusOutput

    @override
    async def run(self, context: ToolContext, arguments: DescribeCorpusInput) -> ToolResult:
        versions = await _readable_corpus_versions(context)
        corpora = [
            await describe_corpus_version(context.content.corpora, version) for version in versions
        ]
        bodies = [
            CorpusDescriptionBody(
                corpus_version=str(corpus.version),
                documents=corpus.documents,
                described_documents=corpus.described_documents,
                segment_types=dict(corpus.segment_types),
                metadata_keys=list(corpus.metadata_keys),
            )
            for corpus in corpora
        ]
        return ToolResult(
            output=DescribeCorpusOutput(corpora=bodies),
            recorded_arguments={},
            result_summary={"documents": sum(corpus.documents for corpus in corpora)},
            references_read=tuple(str(version) for version in versions),
        )
