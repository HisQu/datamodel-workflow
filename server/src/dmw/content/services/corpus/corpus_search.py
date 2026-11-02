"""DMW's one search over corpus versions (content.md D-16, F20, F31).

One operation for every caller: the documents page, Thread inputs and the agents' tool.
It parses Simeon's syntax into the typed query, lets the configured engine find and rank
documents over one or several corpus versions, then reads each hit's document and names
the segment and snippet where it matches, the same way for every engine. Permissions are
the caller's: the API checks them on each corpus's project.
"""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from dmw.content.corpus.corpus_repository import (
    indexed_documents,
    read_corpus_manifest,
    read_document_version,
)
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.document_keys import keys_written, short_key
from dmw.content.domain.documents import CorpusSearchHit, CorpusSearchResult
from dmw.content.search.attached import ExceptDocuments, OnlyDocuments
from dmw.content.search.matching import locate_hit, matched_terms, text_matches, text_snippet
from dmw.content.search.ports import DocumentMatch, SearchedCorpus, SearchFeature
from dmw.content.search.query import AllTerms, PhraseTerm, SearchQuery, parse_search_query
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.domain.document_keys import KeyForm
    from dmw.content.search.attached import (
        AttachedFilter,
        DocumentAttachments,
        DocumentRestriction,
    )
    from dmw.content.search.ports import SearchEngineDescription
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.document_attachments import DocumentAttachmentsService
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef


class CorpusSearchService:
    def __init__(self, context: ContentContext, attachments: DocumentAttachmentsService) -> None:
        self._context = context
        self._attachments = attachments

    @property
    def engine(self) -> SearchEngineDescription:
        """The installation's engine and what its queries may use beyond the basics."""
        return self._context.corpus_search.description

    async def search(  # noqa: PLR0913 - one query, where its words are matched, and its filter
        self,
        corpus_versions: Sequence[CollectionVersionRef],
        query: str,
        *,
        segment_type: str | None,
        limit: int,
        attached: AttachedFilter | None = None,
        in_statements: bool = False,
    ) -> CorpusSearchResult:
        """Documents of the corpus versions that match `query`, best first, each with the
        segment where it matches most, a snippet with the matches in `[` `]` and what is
        attached to it. With `attached`, only the documents that filter leaves. A query that
        is a document's key finds it even where it isn't search syntax (`Letter~1`). With
        `in_statements`, the words are matched in what the documents' statements say instead
        (F141), after the document a key names, and `segment_type` is not used."""
        self._check_length(query)
        try:
            parsed: SearchQuery | None = self._checked_query(query)
            refusal: DmwError | None = None
        except DmwError as error:
            parsed, refusal = None, error
        versions = tuple(dict.fromkeys(corpus_versions))
        if not versions:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A search reads at least one corpus.",
                details={"field": "corpora"},
            )
        page_size = self._context.checked_page_size(limit)
        projects = {
            (
                await self._context.collection(version.collection_id, CollectionKind.CORPUS)
            ).project_id
            for version in versions
        }
        if in_statements:
            segment_type = None
        restriction, attachments = await self._attachments.across(
            projects, attached, segment_type=segment_type
        )
        if isinstance(restriction, OnlyDocuments) and not restriction.item_ids:
            if refusal is not None:
                raise refusal
            return CorpusSearchResult(corpus_versions=versions, hits=(), attachments={})
        corpora = await in_worker_thread(lambda: [self._searched(version) for version in versions])
        forms = await in_worker_thread(
            lambda: {corpus.version: self._key_forms(corpus) for corpus in corpora}
        )
        keyed = await in_worker_thread(
            lambda: self._key_matches(corpora, forms, query, restriction)
        )
        if parsed is None and refusal is not None and not keyed:
            raise refusal
        matches: list[DocumentMatch] = []
        stated: list[CorpusSearchHit] = []
        if parsed is not None and in_statements:
            said = parsed
            accepted_only = attached is not None and attached.accepted_only
            stated = await in_worker_thread(
                lambda: self._statement_hits(
                    corpora, forms, said, attachments, restriction, accepted_only=accepted_only
                )
            )
        elif parsed is not None:
            matches = await self._context.corpus_search.search(
                corpora, parsed, segment_type=segment_type, limit=page_size, restriction=restriction
            )
        named = {match.document for match in keyed}
        found = [*keyed, *(match for match in matches if match.document not in named)]
        hits = await in_worker_thread(
            lambda: [
                replace(
                    self._hit(match, parsed or _key_query(match.document_key), segment_type),
                    by_key=match.document in named,
                    short_key=short_key(match.document_key, forms[match.corpus_version]),
                )
                for match in found[:page_size]
            ]
        )
        hits += [hit for hit in stated if hit.document not in named]
        return _result(versions, hits[:page_size], attachments)

    def _statement_hits(  # noqa: PLR0913 - the corpora, their key forms, the query and its filter
        self,
        corpora: Sequence[SearchedCorpus],
        forms: Mapping[CollectionVersionRef, Sequence[KeyForm]],
        query: SearchQuery,
        attachments: Mapping[ItemId, DocumentAttachments],
        restriction: DocumentRestriction | None,
        *,
        accepted_only: bool,
    ) -> list[CorpusSearchHit]:
        """The documents whose attached statements say the query's words (F141; Simeon's
        T-/A-box search), the best matching first: a phrase within one statement, the words
        across the document's statements; with `accepted_only`, accepted statements alone.
        Each hit's snippet is its statement that matches most. A project's statements are few
        and read with every search anyway, so they are matched here, as artifact search
        matches a model version's few items, not indexed."""
        best: dict[ItemId, tuple[int, str]] = {}
        for document, attached in attachments.items():
            texts = sorted(attached.texts_counted(accepted_only=accepted_only))
            if texts and text_matches(query, texts):
                text = max(texts, key=lambda each: matched_terms(query, each))
                best[document] = (matched_terms(query, text), text)
        kept = _within(frozenset(best), restriction)
        hits: list[CorpusSearchHit] = []
        for corpus in corpora if kept else ():
            listing = self._context.corpus_entry_index.search_entries(
                corpus.version,
                corpus.documents,
                query="",
                offset=0,
                limit=len(kept),
                restriction=OnlyDocuments(kept),
            )
            for entry in listing.documents:
                score, text = best[entry.reference.item_id]
                hits.append(
                    CorpusSearchHit(
                        corpus_version=corpus.version,
                        document=entry.reference,
                        segment=None,
                        document_key=entry.key,
                        snippet=text_snippet(query, text) or text,
                        score=float(score),
                        short_key=short_key(entry.key, forms[corpus.version]),
                    )
                )
        return sorted(hits, key=lambda hit: (-hit.score, hit.document_key))

    def _key_forms(self, corpus: SearchedCorpus) -> tuple[KeyForm, ...]:
        """The other ways the corpus version writes its keys (`document_keys.py`)."""
        store = self._context.open_store(corpus.version.collection_id)
        return read_corpus_manifest(store, corpus.version.commit).segmentation.key_forms

    def _key_matches(
        self,
        corpora: Sequence[SearchedCorpus],
        forms: Mapping[CollectionVersionRef, Sequence[KeyForm]],
        query: str,
        restriction: DocumentRestriction | None,
    ) -> list[DocumentMatch]:
        """The documents whose key the whole query is, in full or in a short form its corpus
        declares (`document_keys.py`; TR-B5-02, TR-B4-03): they come first."""
        found: list[DocumentMatch] = []
        for corpus in corpora:
            for key in keys_written(query, forms[corpus.version]):
                listing = self._context.corpus_entry_index.search_entries(
                    corpus.version,
                    corpus.documents,
                    query=key,
                    offset=0,
                    limit=1,
                    restriction=restriction,
                )
                found.extend(
                    DocumentMatch(corpus.version, entry.reference, entry.key, score=0.0)
                    for entry in listing.documents
                    if entry.key == key
                )
        return found

    def _check_length(self, query: str) -> None:
        """Refused before anything is looked up, keys included: no lookup ran, so this is
        never a key miss (Sol N2)."""
        maximum = self._context.maximum_search_query_characters
        if len(query) > maximum:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A search query has at most {maximum} characters.",
                details={
                    "field": "query",
                    "setting": "content.maximum_search_query_characters",
                    "maximum_characters": maximum,
                },
            )

    def _checked_query(self, query: str) -> SearchQuery:
        """The query's search syntax; refused only where no document has it as a key."""
        parsed = parse_search_query(query)
        if parsed is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A search query has at least one word.",
                details={"field": "query"},
            )
        engine = self.engine
        if parsed.is_fuzzy and SearchFeature.FUZZY not in engine.features:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Fuzzy words (~1, ~2) need MongoDB Search; this installation runs the light "
                "search without it.",
                details={
                    "field": "query",
                    "search_feature": SearchFeature.FUZZY.value,
                    "search_engine": engine.engine.value,
                },
            )
        return parsed

    def _searched(self, version: CollectionVersionRef) -> SearchedCorpus:
        store = self._context.open_store(version.collection_id)
        if store.commit_summary(version.commit) is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The corpus has no version with this commit.",
                details={"resource_kind": "collection_version", "version": str(version)},
            )
        return SearchedCorpus(version, partial(indexed_documents, store, version.commit))

    def _hit(
        self, match: DocumentMatch, query: SearchQuery, segment_type: str | None
    ) -> CorpusSearchHit:
        store = self._context.open_store(match.corpus_version.collection_id)
        document_version = read_document_version(store, match.document)
        if document_version is None:
            message = f"The search index names {match.document}, which the corpus lacks."
            raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
        located = locate_hit(document_version.document, query, segment_type=segment_type)
        return CorpusSearchHit(
            corpus_version=match.corpus_version,
            document=match.document,
            segment=(
                None
                if located.segment_path is None
                else SegmentRef(document=match.document, segment_path=located.segment_path)
            ),
            document_key=match.document_key,
            snippet=located.snippet,
            score=match.score,
        )


def _result(
    versions: tuple[CollectionVersionRef, ...],
    hits: Sequence[CorpusSearchHit],
    attachments: Mapping[ItemId, DocumentAttachments],
) -> CorpusSearchResult:
    """The hits with what is attached to their documents."""
    return CorpusSearchResult(
        corpus_versions=versions,
        hits=tuple(hits),
        attachments={
            hit.document.item_id: attachments[hit.document.item_id]
            for hit in hits
            if hit.document.item_id in attachments
        },
    )


def _within(
    documents: frozenset[ItemId], restriction: DocumentRestriction | None
) -> frozenset[ItemId]:
    """The documents the attached-data filter leaves."""
    if isinstance(restriction, OnlyDocuments):
        return documents & restriction.item_ids
    if isinstance(restriction, ExceptDocuments):
        return documents - restriction.item_ids
    return documents


def _key_query(key: str) -> SearchQuery:
    """A query for the snippet of a document found by a key that is no search syntax."""
    return SearchQuery((AllTerms((PhraseTerm(key),)),))
