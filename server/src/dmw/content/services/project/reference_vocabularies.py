"""Reads of the reference vocabularies a project binds by role (mcp-endpoint.md, Reference
vocabularies; checks.md TA-1).

The vocabularies are found through the project's bindings at a content version, never by
name, and parsed once per artifact version: a vocabulary's artifact version is immutable,
so its index is kept for the few most recently read. No model is involved.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.project.term_alignments import bound_vocabularies
from dmw.content.term_alignment.vocabulary_index import vocabulary_index
from dmw.content.term_alignment.vocabulary_search import concept_read, search_vocabularies
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.services.context import ContentContext
    from dmw.content.term_alignment.context_graphs import BoundVocabulary
    from dmw.content.term_alignment.vocabulary_index import VocabularyIndex
    from dmw.content.term_alignment.vocabulary_search import ReferenceSearch, ReferenceSearchPage
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

CACHED_VOCABULARIES: Final = 8


@dataclass(frozen=True, slots=True)
class BoundVocabularySummary:
    """A vocabulary the project binds, as a search result names it."""

    name: str
    reference: str | None
    """The artifact version read; `None` if it could not be read."""
    terms: int
    triples: int
    problem: str | None


@dataclass(frozen=True, slots=True)
class BoundVocabularies:
    content_version: CollectionVersionRef
    summaries: tuple[BoundVocabularySummary, ...]
    indexes: tuple[VocabularyIndex, ...]
    """The readable ones, in binding order."""


@dataclass(frozen=True, slots=True)
class VocabularyText:
    """A bound vocabulary's Turtle and the artifact version that holds it, as a tool reads it
    by reference (`reference_vocabularies@1`)."""

    name: str
    reference: VersionRef
    turtle: str


@dataclass(frozen=True, slots=True)
class ReferenceSearchResult:
    vocabularies: BoundVocabularies
    page: ReferenceSearchPage


@dataclass(frozen=True, slots=True)
class ReferenceConceptResult:
    vocabularies: BoundVocabularies
    concept: JsonValue | None
    """`None` if no bound vocabulary declares the IRI."""


@final
class ReferenceVocabularyService:
    __slots__ = ("_context", "_indexes")

    def __init__(self, context: ContentContext) -> None:
        self._context = context
        self._indexes: BoundedCache[str, VocabularyIndex] = BoundedCache(CACHED_VOCABULARIES)

    async def bound(self, content_version: CollectionVersionRef) -> BoundVocabularies:
        """Every vocabulary bound to the role at the version, read and indexed."""
        await self._context.collection(
            content_version.collection_id, CollectionKind.PROJECT_CONTENT
        )
        return await in_worker_thread(lambda: self._read_bound(content_version))

    async def search(
        self, content_version: CollectionVersionRef, search: ReferenceSearch
    ) -> ReferenceSearchResult:
        if not search.query.strip():
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A reference search needs a query.",
                details={"field": "query", "rule": "required"},
            )
        bound = await self.bound(content_version)
        unknown = (search.vocabularies or frozenset()) - {
            summary.name for summary in bound.summaries
        }
        if unknown:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The project binds no reference vocabulary with this name.",
                details={"field": "vocabularies", "name": min(unknown)},
            )
        page = await in_worker_thread(lambda: search_vocabularies(bound.indexes, search))
        return ReferenceSearchResult(vocabularies=bound, page=page)

    async def concept(
        self, content_version: CollectionVersionRef, iri: str, vocabulary: str | None
    ) -> ReferenceConceptResult:
        """The first bound vocabulary (in binding order) that declares `iri`."""
        bound = await self.bound(content_version)
        for index in bound.indexes:
            if vocabulary is not None and index.name != vocabulary:
                continue
            term = index.terms.get(iri)
            if term is not None:
                return ReferenceConceptResult(vocabularies=bound, concept=concept_read(index, term))
        return ReferenceConceptResult(vocabularies=bound, concept=None)

    async def texts(self, content_version: CollectionVersionRef) -> tuple[VocabularyText, ...]:
        """Every vocabulary bound to the role at the version, with its Turtle, in binding
        order; `INVALID_VALUE` naming the first that cannot be read, so a tool never reads
        part of them."""
        await self._context.collection(
            content_version.collection_id, CollectionKind.PROJECT_CONTENT
        )
        vocabularies = await in_worker_thread(
            lambda: bound_vocabularies(self._context, content_version)
        )
        texts: list[VocabularyText] = []
        for vocabulary in vocabularies:
            if vocabulary.reference is None or vocabulary.turtle is None:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    f"The reference vocabulary {vocabulary.name} cannot be read: "
                    f"{vocabulary.problem or 'its artifact holds no turtle block'}.",
                    details={"field": "reference_vocabularies", "vocabulary": vocabulary.name},
                )
            texts.append(VocabularyText(vocabulary.name, vocabulary.reference, vocabulary.turtle))
        return tuple(texts)

    async def text_of(self, content_version: CollectionVersionRef, reference: VersionRef) -> str:
        """The Turtle of the vocabulary that `reference` holds at the version."""
        for vocabulary in await self.texts(content_version):
            if vocabulary.reference == reference:
                return vocabulary.turtle
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "The content version binds no reference vocabulary in this artifact version.",
            details={"resource_kind": "reference_vocabulary", "reference": str(reference)},
        )

    def _read_bound(self, content_version: CollectionVersionRef) -> BoundVocabularies:
        summaries: list[BoundVocabularySummary] = []
        indexes: list[VocabularyIndex] = []
        for vocabulary in bound_vocabularies(self._context, content_version):
            try:
                index = self._index(vocabulary)
            except DmwError as error:
                summaries.append(_summary(vocabulary, None, error.message))
                continue
            if index is None:
                summaries.append(_summary(vocabulary, None, vocabulary.problem))
                continue
            indexes.append(index)
            summaries.append(_summary(vocabulary, index, None))
        return BoundVocabularies(
            content_version=content_version, summaries=tuple(summaries), indexes=tuple(indexes)
        )

    def _index(self, vocabulary: BoundVocabulary) -> VocabularyIndex | None:
        turtle = vocabulary.turtle
        if vocabulary.reference is None or turtle is None:
            return None
        key = f"{vocabulary.reference}|{vocabulary.name}|{','.join(vocabulary.trigger_properties)}"
        rdf = self._context.item_files.rdf

        def parsed() -> VocabularyIndex:
            parsed = rdf.syntax.parse_turtle(
                turtle.encode(), maximum_triples=rdf.limits.maximum_item_triples
            )
            return vocabulary_index(
                vocabulary.name,
                str(vocabulary.reference),
                parsed.triples,
                vocabulary.trigger_properties,
                prefixes=parsed.prefixes,
            )

        return self._indexes.get_or_build(key, parsed)


def _summary(
    vocabulary: BoundVocabulary, index: VocabularyIndex | None, problem: str | None
) -> BoundVocabularySummary:
    return BoundVocabularySummary(
        name=vocabulary.name,
        reference=None if index is None else index.reference,
        terms=0 if index is None else len(index.terms),
        triples=0 if index is None else index.triple_count,
        problem=problem,
    )
