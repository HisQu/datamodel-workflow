"""Reads of the reference vocabularies a project binds by role (mcp-endpoint.md, Reference
vocabularies; checks.md TA-1).

The vocabularies are found through the project's bindings at a content version, never by
name, and parsed once per artifact version: a vocabulary's artifact version is immutable,
so its index is kept for the few most recently read. No model is involved.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.project.term_alignments import bound_vocabularies
from dmw.content.term_alignment.vocabulary_index import vocabulary_index
from dmw.content.term_alignment.vocabulary_search import concept_read, search_vocabularies
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.services.context import ContentContext
    from dmw.content.term_alignment.context_graphs import BoundVocabulary
    from dmw.content.term_alignment.vocabulary_index import VocabularyIndex
    from dmw.content.term_alignment.vocabulary_search import ReferenceSearch, ReferenceSearchPage
    from dmw.kernel.refs import CollectionVersionRef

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
    __slots__ = ("_cache", "_cache_lock", "_context")

    def __init__(self, context: ContentContext) -> None:
        self._context = context
        self._cache: OrderedDict[str, VocabularyIndex] = OrderedDict()
        self._cache_lock = threading.Lock()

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
        if vocabulary.reference is None or vocabulary.turtle is None:
            return None
        key = f"{vocabulary.reference}|{vocabulary.name}|{','.join(vocabulary.trigger_properties)}"
        with self._cache_lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                return cached
        rdf = self._context.item_files.rdf
        parsed = rdf.syntax.parse_turtle(
            vocabulary.turtle.encode(), maximum_triples=rdf.limits.maximum_item_triples
        )
        index = vocabulary_index(
            vocabulary.name,
            str(vocabulary.reference),
            parsed.triples,
            vocabulary.trigger_properties,
        )
        with self._cache_lock:
            self._cache[key] = index
            while len(self._cache) > CACHED_VOCABULARIES:
                self._cache.popitem(last=False)
        return index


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
