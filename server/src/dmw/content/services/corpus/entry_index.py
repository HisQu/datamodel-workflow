"""Prepare entry-selection summaries at the import boundary, outside picker requests."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

from dmw.content.corpus.corpus_repository import indexed_documents
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId

_logger: Final = logging.getLogger(__name__)


async def prepare_entry_index(
    context: ContentContext,
    version: CollectionVersionRef,
    *,
    superseded: GitObjectId | None = None,
) -> None:
    """Best effort: the summaries are a disposable cache, and a selection of a version that
    has none indexes it. A failure is logged and never fails the committed import."""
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
