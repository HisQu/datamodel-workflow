"""DMW's one search over corpus versions (content.md D-16, F20, F31).

One operation for every caller: the documents page, Thread inputs and the agents' tool.
It parses Simeon's syntax into the typed query, lets the configured engine find and rank
documents over one or several corpus versions, then reads each hit's document and names
the segment and snippet where it matches, the same way for every engine. Permissions are
the caller's: the API checks them on each corpus's project.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING

from dmw.content.corpus.corpus_repository import (
    indexed_documents,
    read_corpus_manifest,
    read_document_version,
)
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.document_keys import keys_written, short_key
from dmw.content.domain.documents import CorpusSearchHit, CorpusSearchResult, SearchIndexState
from dmw.content.search.attached import OnlyDocuments
from dmw.content.search.commands import (
    SearchCommands,
    read_commands,
    segment_types_by_role,
    with_commands,
)
from dmw.content.search.matching import locate_hit, text_snippet, text_start
from dmw.content.search.ports import (
    DocumentMatch,
    EntryOrder,
    SearchedCorpus,
    SearchFeature,
    SearchScoring,
    SearchTarget,
)
from dmw.content.search.query import AllTerms, PhraseTerm, SearchQuery, parse_search_query
from dmw.content.search.ranking import keys_first, most_matched_first
from dmw.content.search.statement_search import statement_matches
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SegmentRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.domain.document_keys import KeyForm
    from dmw.content.domain.segmentation import SegmentationConfiguration
    from dmw.content.search.attached import (
        AttachedFilter,
        DocumentAttachments,
        DocumentRestriction,
    )
    from dmw.content.search.ports import SearchEngineDescription
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.document_attachments import DocumentAttachmentsService
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@dataclass(frozen=True, slots=True)
class _ReadQuery:
    commands: SearchCommands
    parsed: SearchQuery | None
    refusal: DmwError | None
    """Why the words are no search syntax; a key may still match them."""

    @property
    def labels_alone(self) -> bool:
        return self.refusal is None and not self.commands.words and bool(self.commands.labels)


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
        target: SearchTarget = SearchTarget.TEXT,
        scoring: SearchScoring | None = None,
    ) -> CorpusSearchResult:
        """Documents of the corpus versions that match `query`, best first, each with the
        segment where it matches most, a snippet with the matches in `[` `]` and what is
        attached to it. With `attached`, only the documents that filter leaves. Three
        strategies, merged in the search guide's ranking order: `_by_key`, a query that is a
        document's key finds it even where it isn't search syntax (`Letter~1`); then
        `_in_text`, or with `SearchTarget.STATEMENTS` `_in_statements`, where the words are
        matched in what the documents' statements say (F141) and `segment_type` is unused.
        `scoring` is how the text's matches are scored (R-1); BM25 by default (built
        provisionally, awaiting Johannes; v1's default is `constant`).

        The query's search-field commands (`commands.py`) add to these settings; `/clear`
        searches nothing. Labels named there need no words (Simeon's labels alone)."""
        self._check_length(query)
        versions = tuple(dict.fromkeys(corpus_versions))
        if not versions:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A search reads at least one corpus.",
                details={"field": "corpora"},
            )
        read = self._read(query)
        commands, parsed, refusal = read.commands, read.parsed, read.refusal
        if commands.clear and not commands.words:
            return CorpusSearchResult(
                corpus_versions=versions, hits=(), attachments={}, cleared=True
            )
        typed, query = query, commands.words
        scoring = _chosen_scoring(scoring, commands.scoring)
        if commands.in_statements:
            target = SearchTarget.STATEMENTS
        labels_alone = read.labels_alone
        page_size = self._context.checked_page_size(limit)
        corpora = await in_worker_thread(lambda: [self._searched(version) for version in versions])
        segmentations = await in_worker_thread(
            lambda: {corpus.version: self._segmentation(corpus) for corpus in corpora}
        )
        # Roles are read only for a label command: corpora that give one type both roles refuse it.
        roles = segment_types_by_role(segmentations.values()) if commands.labels else {}
        attached = with_commands(attached, commands, roles)
        projects = {
            (
                await self._context.collection(version.collection_id, CollectionKind.CORPUS)
            ).project_id
            for version in versions
        }
        if target is SearchTarget.STATEMENTS:
            segment_type = None
        restriction, attachments = await self._attachments.across(
            projects, attached, segment_type=segment_type
        )
        if isinstance(restriction, OnlyDocuments) and not restriction.item_ids:
            if refusal is not None:
                raise refusal
            return CorpusSearchResult(corpus_versions=versions, hits=(), attachments={})
        forms = {version: found.key_forms for version, found in segmentations.items()}
        if labels_alone and isinstance(restriction, OnlyDocuments):
            labelled, total = await in_worker_thread(
                lambda: self._labelled(corpora, forms, restriction, page_size)
            )
            return _result(versions, labelled, attachments, total)
        # A key is the whole text typed, commands or not (`folder/clear`, F135).
        keyed = await in_worker_thread(lambda: self._by_key(corpora, forms, typed, restriction))
        if parsed is None and refusal is not None and not keyed:
            raise refusal
        matches: list[DocumentMatch] = []
        stated: list[CorpusSearchHit] = []
        index = await self._index_state(versions, parsed, target)
        parsed = None if index is SearchIndexState.PREPARING else parsed  # keys are still found
        if parsed is not None and target is SearchTarget.STATEMENTS:
            said = parsed
            accepted_only = attached is not None and attached.accepted_only
            stated = await in_worker_thread(
                lambda: self._in_statements(
                    corpora, forms, said, attachments, restriction, accepted_only=accepted_only
                )
            )
        elif parsed is not None:
            matches = await self._in_text(
                corpora,
                parsed,
                segment_type=segment_type,
                limit=page_size,
                restriction=restriction,
                scoring=scoring,
            )
        named = {match.document for match in keyed}
        hits = await in_worker_thread(
            lambda: [
                replace(
                    self._hit(match, parsed or _key_query(match.document_key), segment_type),
                    by_key=match.document in named,
                    short_key=short_key(match.document_key, forms[match.corpus_version]),
                )
                for match in keys_first(keyed, matches)[:page_size]
            ]
        )
        if parsed is not None and target is SearchTarget.TEXT:
            total = await self._total(corpora, parsed, segment_type, restriction, keyed)
        else:  # every key and statement hit is at hand, the page aside
            total = len(keyed) + sum(hit.document not in named for hit in stated)
        result = _result(versions, keys_first(hits, stated)[:page_size], attachments, total)
        return replace(result, index=index)

    async def _index_state(
        self,
        versions: Sequence[CollectionVersionRef],
        parsed: SearchQuery | None,
        target: SearchTarget,
    ) -> SearchIndexState:
        """`PREPARING` if the words are to be matched in a version's text that can't be
        searched yet; each such version is then prepared in the background
        (`version_preparation.py`), and this search doesn't wait for it."""
        if parsed is None or target is not SearchTarget.TEXT:
            return SearchIndexState.READY
        waiting = await self._context.corpus_search.unprepared(versions)
        for version in waiting:
            self._context.search_preparation.request(version)
        return SearchIndexState.PREPARING if waiting else SearchIndexState.READY

    async def _total(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        segment_type: str | None,
        restriction: DocumentRestriction | None,
        keyed: Sequence[DocumentMatch],
    ) -> int:
        """v1's total, counted as the hits are listed (`keys_first`): every key match, then the
        word matches the engine counts, less those of a document a key found. A document is one
        version of an item (Sol r1, slice 3), and a key match is one per corpus version holding
        it (Sol r2), so both sides count matches, not documents."""
        engine = self._context.corpus_search
        matched = await engine.count(
            corpora, query, segment_type=segment_type, restriction=restriction
        )
        if not keyed:
            return matched
        keyed_versions = {match.document for match in keyed}
        named = OnlyDocuments(frozenset(version.item_id for version in keyed_versions))
        # Each corpus version holds one version of an item, so this limit reads them all.
        texts = await engine.search(
            corpora,
            query,
            segment_type=segment_type,
            limit=len(named.item_ids) * len(corpora),
            restriction=named,
        )
        listed_by_key = sum(match.document in keyed_versions for match in texts)
        return len(keyed) + matched - listed_by_key

    async def _in_text(  # noqa: PLR0913 - the corpora, the query and how it is narrowed and scored
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        limit: int,
        restriction: DocumentRestriction | None,
        scoring: SearchScoring,
    ) -> list[DocumentMatch]:
        """The documents whose text matches, as the engine ranks them (R-1, R-2)."""
        return await self._context.corpus_search.search(
            corpora,
            query,
            segment_type=segment_type,
            limit=limit,
            restriction=restriction,
            scoring=scoring,
        )

    def _in_statements(  # noqa: PLR0913 - the corpora, their key forms, the query and its filter
        self,
        corpora: Sequence[SearchedCorpus],
        forms: Mapping[CollectionVersionRef, Sequence[KeyForm]],
        query: SearchQuery,
        attachments: Mapping[ItemId, DocumentAttachments],
        restriction: DocumentRestriction | None,
        *,
        accepted_only: bool,
    ) -> list[CorpusSearchHit]:
        """The documents whose attached statements say the query's words
        (`statement_search.py`), the most matched terms first (R-4); each hit's snippet is its
        statement that matches most."""
        found = statement_matches(query, attachments, restriction, accepted_only=accepted_only)
        hits: list[CorpusSearchHit] = []
        for corpus in corpora if found else ():
            listing = self._context.corpus_entry_index.search_entries(
                corpus.version,
                corpus.documents,
                query="",
                offset=0,
                limit=len(found),
                restriction=OnlyDocuments(frozenset(found)),
            )
            for entry in listing.documents:
                match = found[entry.reference.item_id]
                hits.append(
                    CorpusSearchHit(
                        corpus_version=corpus.version,
                        document=entry.reference,
                        segment=None,
                        document_key=entry.key,
                        snippet=text_snippet(query, match.statement) or match.statement,
                        score=float(match.matched_terms),
                        short_key=short_key(entry.key, forms[corpus.version]),
                    )
                )
        return most_matched_first(hits)

    def _labelled(
        self,
        corpora: Sequence[SearchedCorpus],
        forms: Mapping[CollectionVersionRef, Sequence[KeyForm]],
        restriction: OnlyDocuments,
        limit: int,
    ) -> tuple[list[CorpusSearchHit], int]:
        """Labels alone: every document the labels leave, each corpus's in key order as its
        entry index orders them, corpus after corpus, all scoring the same; with no words to
        show, the snippet is the document's own start."""
        hits: list[CorpusSearchHit] = []
        total = 0
        for corpus in corpora:
            listing = self._context.corpus_entry_index.search_entries(
                corpus.version,
                corpus.documents,
                query="",
                offset=0,
                limit=limit,
                restriction=restriction,
                order=EntryOrder.KEY,
            )
            total += listing.total_document_count
            store = self._context.open_store(corpus.version.collection_id)
            hits.extend(
                CorpusSearchHit(
                    corpus_version=corpus.version,
                    document=entry.reference,
                    segment=None,
                    document_key=entry.key,
                    snippet=_document_start(store, entry.reference),
                    score=1.0,
                    short_key=short_key(entry.key, forms[corpus.version]),
                )
                for entry in listing.documents
            )
        return hits[:limit], total

    def _segmentation(self, corpus: SearchedCorpus) -> SegmentationConfiguration:
        """How the corpus version segments its documents and writes its keys short."""
        store = self._context.open_store(corpus.version.collection_id)
        return read_corpus_manifest(store, corpus.version.commit).segmentation

    def _by_key(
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

    def _read(self, query: str) -> _ReadQuery:
        """The query's commands and its words' search syntax, or why it has none. A refused
        command still lets a key match: `folder/letter` is no command but may be a key."""
        try:
            commands = read_commands(query)
        except DmwError as error:
            return _ReadQuery(SearchCommands(words=query), None, error)
        if not commands.words and (commands.clear or commands.labels):
            return _ReadQuery(commands, None, None)
        try:
            return _ReadQuery(commands, self._checked_query(commands.words), None)
        except DmwError as error:
            return _ReadQuery(commands, None, error)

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


def _chosen_scoring(
    requested: SearchScoring | None, commanded: SearchScoring | None
) -> SearchScoring:
    """The request's scoring or the field's `/scoring:`, BM25 if neither names one."""
    if requested is not None and commanded is not None and requested is not commanded:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The search asks for {requested.value} scoring and its field for "
            f"{commanded.value}; name one.",
            details={"field": "scoring"},
        )
    return requested or commanded or SearchScoring.BM25


def _result(
    versions: tuple[CollectionVersionRef, ...],
    hits: Sequence[CorpusSearchHit],
    attachments: Mapping[ItemId, DocumentAttachments],
    total: int,
) -> CorpusSearchResult:
    """The hits with what is attached to their documents."""
    return CorpusSearchResult(
        corpus_versions=versions,
        total=total,
        hits=tuple(hits),
        attachments={
            hit.document.item_id: attachments[hit.document.item_id]
            for hit in hits
            if hit.document.item_id in attachments
        },
    )


def _document_start(store: VersionStore, reference: VersionRef) -> str:
    document_version = read_document_version(store, reference)
    if document_version is None:
        message = f"The entry index names {reference}, which the corpus lacks."
        raise DmwError(ErrorCode.STORED_CONTENT_INVALID, message)
    return text_start(document_version.document.text)


def _key_query(key: str) -> SearchQuery:
    """A query for the snippet of a document found by a key that is no search syntax."""
    return SearchQuery((AllTerms((PhraseTerm(key),)),))
