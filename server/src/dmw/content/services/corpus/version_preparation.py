"""Prepare corpus versions for reading outside people's requests (D-16): entry summaries
when an import is committed, and the full-text search in the background.

`SearchPreparation` owns only the work under way. Whether a version is prepared is the
engine's to say (`CorpusSearch.unprepared`), from its own store, so it holds across
restarts. Work comes from three places: the server's start, for every corpus's latest
version (`SearchPreparation.request_latest`), which also covers a deploy that changes the index
definition; a version that becomes current (`prepare_new_version`); and a search that meets
a version not yet prepared, which asks for it and answers at once (`corpus_search.py`).
One version is prepared at a time, so `mongot` builds one thing at once.
"""

from __future__ import annotations

import asyncio
import logging
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.corpus.corpus_repository import indexed_documents
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.documents import SearchIndexState
from dmw.content.search.ports import SearchedCorpus
from dmw.content.services.context import in_worker_thread
from dmw.kernel.background_tasks import BackgroundTasks
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.persistence.ports import ContentRecords
    from dmw.content.search.ports import CorpusSearch
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import ReferenceName, VersionStore
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId

_logger: Final = logging.getLogger(__name__)


@final
class SearchPreparation:
    """Prepares each requested corpus version once, in the background, one at a time."""

    __slots__ = (
        "_engine",
        "_main_branch",
        "_open_store",
        "_records",
        "_requested",
        "_tasks",
        "_turn",
    )

    def __init__(
        self,
        engine: CorpusSearch,
        open_store: Callable[[CollectionId], VersionStore],
        records: ContentRecords,
        main_branch: ReferenceName,
    ) -> None:
        self._engine = engine
        self._open_store = open_store
        self._records = records
        self._main_branch = main_branch
        self._requested: set[CollectionVersionRef] = set()
        self._tasks = BackgroundTasks()
        self._turn = asyncio.Lock()

    def request(self, version: CollectionVersionRef) -> None:
        """Prepare `version` in the background unless that is under way; returns at once.
        Call from the event loop. A preparation that fails is logged, and the next request
        tries again."""
        if version in self._requested:
            return
        self._requested.add(version)
        self._tasks.start(self._prepare(version))

    async def request_latest(self) -> None:
        """At the server's start: request every live corpus's latest version, which also
        prepares a deploy that changes the index definition. Returns once each is
        requested; an older version is prepared when it is first searched."""
        await self._records.ensure_ready()
        for record in await self._records.collections.list_of_kind(CollectionKind.CORPUS):
            if record.archived_at is not None:
                continue
            head = await in_worker_thread(partial(self._head, record.collection_id))
            if head is not None:
                self.request(CollectionVersionRef(collection_id=record.collection_id, commit=head))

    def _head(self, corpus_id: CollectionId) -> GitObjectId | None:
        return self._open_store(corpus_id).read_reference(self._main_branch)

    async def state(self, versions: Sequence[CollectionVersionRef]) -> SearchIndexState:
        """`PREPARING` if a version's text can't be searched yet, which is then requested;
        for a search, which doesn't wait for it."""
        if not versions:
            return SearchIndexState.READY
        waiting = await self._engine.unprepared(versions)
        for version in waiting:
            self.request(version)
        return SearchIndexState.PREPARING if waiting else SearchIndexState.READY

    async def until_prepared(self, timeout_seconds: float | None = None) -> None:
        """Wait until nothing requested is under way; after `timeout_seconds` the rest is
        stopped, which leaves those versions unprepared, never half-prepared. For shutdown
        and tests."""
        await self._tasks.wait(timeout_seconds)

    async def _prepare(self, version: CollectionVersionRef) -> None:
        try:
            async with self._turn:
                store = self._open_store(version.collection_id)
                corpus = SearchedCorpus(version, partial(indexed_documents, store, version.commit))
                await self._engine.prepare(corpus)
        except DmwError as error:
            _logger.warning(
                "The search of a corpus version was not prepared; its next search asks again",
                extra=log_fields(
                    collection_id=str(version.collection_id),
                    commit=str(version.commit),
                    error_code=error.code.identifier,
                ),
            )
        finally:
            self._requested.discard(version)


async def prepare_new_version(
    context: ContentContext,
    version: CollectionVersionRef,
    *,
    superseded: GitObjectId | None = None,
) -> None:
    """A corpus version became current: its entry summaries now, its search in the
    background. Best effort: both are disposable, and a version without either is prepared
    when it is next used. A failure is logged and never fails the committed import."""
    context.search_preparation.request(version)
    try:
        await in_worker_thread(
            lambda: context.corpus_entry_index.index_entries(
                version,
                lambda: indexed_documents(
                    context.open_store(version.collection_id), version.commit
                ),
                superseded=superseded,
            )
        )
    except DmwError as error:
        _logger.warning(
            "Entry summaries were not prepared; the first selection prepares them",
            extra=log_fields(
                collection_id=str(version.collection_id),
                commit=str(version.commit),
                error_code=error.code.identifier,
            ),
        )
