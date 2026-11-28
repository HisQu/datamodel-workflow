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
)
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.document_keys import keys_written, short_key
from dmw.content.domain.documents import (
    CorpusSearchHit,
    CorpusSearchResult,
    SearchIndexState,
    SearchSnippet,
)
from dmw.content.search.attached import OnlyDocuments, without_documents
from dmw.content.search.commands import (
    SearchCommands,
    read_commands,
    segment_types_by_role,
    with_commands,
)
from dmw.content.search.matching import text_snippet
from dmw.content.search.ports import (
    DocumentMatch,
    EntryOrder,
    SearchedCorpus,
    SearchFeature,
    SearchScoring,
    SearchTarget,
)
from dmw.content.search.query import SearchQuery, parse_search_query
from dmw.content.search.ranking import keys_first, most_matched_first
from dmw.content.search.statement_search import statement_matches
from dmw.content.services.context import in_worker_thread
from dmw.content.services.corpus.corpus_search_hits import document_start, key_query, read_hit
from dmw.content.services.corpus.corpus_search_request import (
    FoundPage,
    SearchPage,
    check_unit,
    chosen_scoring,
)
from dmw.kernel.errors import DmwError, ErrorCode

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
    from dmw.kernel.refs import CollectionVersionRef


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

    async def search(  # noqa: PLR0913 - one query, where its words are matched, its unit and page
        self,
        corpus_versions: Sequence[CollectionVersionRef],
        query: str,
        *,
        segment_type: str | None,
        limit: int,
        offset: int = 0,
        unit_type: str | None = None,
        attached: AttachedFilter | None = None,
        target: SearchTarget = SearchTarget.TEXT,
        scoring: SearchScoring | None = None,
    ) -> CorpusSearchResult:
        """The hits of the corpus versions that match `query`, best first, the `limit` after
        the first `offset`, each with the segment where it matches most, a snippet with its
        matches' spans and what is attached to its document. A hit is a document, or with
        `unit_type` one unit of that type (#218; `segment_texts.IndexedUnit`), with its
        context's snippet. With `attached`, only the documents that filter leaves. Three
        strategies, merged in the search guide's ranking order: `_by_key`, a query that is a
        document's key finds it even where it isn't search syntax (`Letter~1`), as a document
        hit; then `_in_text`, or with `SearchTarget.STATEMENTS` `_in_statements`, where the
        words are matched in what the documents' statements say (F141) and `segment_type`
        is unused. `scoring` is how the text's matches are scored (R-1); BM25 by default
        (built provisionally, awaiting Johannes; v1's default is `constant`).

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
        scoring = chosen_scoring(scoring, commands.scoring)
        if commands.in_statements:
            target = SearchTarget.STATEMENTS
        labels_alone = read.labels_alone
        check_unit(unit_type, segment_type, target, labels_alone=labels_alone)
        page = self._page(offset, limit)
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
                lambda: self._labelled(corpora, forms, restriction, page)
            )
            return _result(versions, labelled, attachments, total)
        # A key is the whole text typed, commands or not (`folder/clear`, F135).
        keyed = await in_worker_thread(lambda: self._by_key(corpora, forms, typed, restriction))
        if parsed is None and refusal is not None and not keyed:
            raise refusal
        in_text = versions if parsed is not None and target is SearchTarget.TEXT else ()
        index = await self._context.search_preparation.state(in_text)  # nobody waits (SG-8)
        parsed = None if index is SearchIndexState.PREPARING else parsed  # keys are still found
        if parsed is not None and target is SearchTarget.STATEMENTS:
            said = parsed
            accepted_only = attached is not None and attached.accepted_only
            stated = await in_worker_thread(
                lambda: self._in_statements(
                    corpora, forms, said, attachments, restriction, accepted_only=accepted_only
                )
            )
            key_hits = await in_worker_thread(lambda: self._key_hits(keyed, forms, said))
            listed = keys_first(key_hits, stated)
            result = _result(versions, listed[page.offset : page.end], attachments, len(listed))
            return replace(result, index=index)
        found = await self._in_text(
            corpora,
            parsed,
            keyed,
            unit_type=unit_type,
            segment_type=segment_type,
            page=page,
            restriction=restriction,
            scoring=scoring,
        )
        searched = parsed
        hits = await in_worker_thread(
            lambda: [
                replace(
                    read_hit(
                        self._store_of(match),
                        match,
                        searched or key_query(match.document_key),
                        segment_type,
                    ),
                    by_key=match.unit_path is None and match in keyed,
                    short_key=short_key(match.document_key, forms[match.corpus_version]),
                )
                for match in found.matches
            ]
        )
        return replace(_result(versions, hits, attachments, found.total), index=index)

    async def _in_text(  # noqa: PLR0913 - the query, the keys found, the unit, page and filter
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery | None,
        keyed: Sequence[DocumentMatch],
        *,
        unit_type: str | None,
        segment_type: str | None,
        page: SearchPage,
        restriction: DocumentRestriction | None,
        scoring: SearchScoring,
    ) -> FoundPage:
        """The page of the key matches, then of the hits whose text matches, as the engine
        ranks them (R-1 to R-3), and how many there are in all. A document a key found is no
        document hit again, so pages and the total count it once; its units still are hits
        (#218). The engine counts what it matches (v1's total)."""
        listed_keys = list(keyed[page.offset : page.end])
        if query is None:
            return FoundPage(listed_keys, len(keyed))
        if unit_type is None:
            restriction = without_documents(
                restriction, frozenset(match.document.item_id for match in keyed)
            )
        if isinstance(restriction, OnlyDocuments) and not restriction.item_ids:
            return FoundPage(listed_keys, len(keyed))
        engine = self._context.corpus_search
        wanted = page.limit - len(listed_keys)
        matches = (
            await engine.search(
                corpora,
                query,
                segment_type=segment_type,
                unit_type=unit_type,
                offset=max(0, page.offset - len(keyed)),
                limit=wanted,
                restriction=restriction,
                scoring=scoring,
            )
            if wanted
            else []
        )
        matched = await engine.count(
            corpora, query, segment_type=segment_type, unit_type=unit_type, restriction=restriction
        )
        return FoundPage([*listed_keys, *matches], len(keyed) + matched)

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
                        snippet=text_snippet(query, match.statement)
                        or SearchSnippet(match.statement),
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
        page: SearchPage,
    ) -> tuple[list[CorpusSearchHit], int]:
        """Labels alone: every document the labels leave, each corpus's in key order as its
        entry index orders them, corpus after corpus, all scoring the same, and the page of
        them; with no words to show, the snippet is the document's own start."""
        hits: list[CorpusSearchHit] = []
        total = 0
        for corpus in corpora:
            skipped = max(0, page.offset - total)
            wanted = page.limit - len(hits)
            listing = self._context.corpus_entry_index.search_entries(
                corpus.version,
                corpus.documents,
                query="",
                offset=skipped,
                limit=max(wanted, 1),  # one at least, for its count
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
                    snippet=document_start(store, entry.reference),
                    score=1.0,
                    short_key=short_key(entry.key, forms[corpus.version]),
                )
                for entry in listing.documents[:wanted]
            )
        return hits, total

    def _key_hits(
        self,
        keyed: Sequence[DocumentMatch],
        forms: Mapping[CollectionVersionRef, Sequence[KeyForm]],
        query: SearchQuery,
    ) -> list[CorpusSearchHit]:
        return [
            replace(
                read_hit(self._store_of(match), match, query, None),
                by_key=True,
                short_key=short_key(match.document_key, forms[match.corpus_version]),
            )
            for match in keyed
        ]

    def _page(self, offset: int, limit: int) -> SearchPage:
        """The page asked for; a search reaches as deep as one page may be long, as the
        listing before it did (`content.maximum_listed_items`)."""
        maximum = self._context.maximum_listed_items
        if offset < 0 or offset + self._context.checked_page_size(limit) > maximum:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A search lists its first {maximum} hits; narrow it to see others.",
                details={
                    "field": "offset",
                    "setting": "content.maximum_listed_items",
                    "offset": offset,
                    "limit": limit,
                },
            )
        return SearchPage(offset, limit)

    def _store_of(self, match: DocumentMatch) -> VersionStore:
        return self._context.open_store(match.corpus_version.collection_id)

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
