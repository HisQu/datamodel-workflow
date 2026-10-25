"""Prepare entry-selection summaries at the import boundary, outside picker requests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.corpus.corpus_repository import indexed_documents
from dmw.content.services.context import in_worker_thread

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.kernel.refs import CollectionVersionRef


async def prepare_entry_index(context: ContentContext, version: CollectionVersionRef) -> None:
    await in_worker_thread(
        lambda: context.corpus_search.index_entries(
            version,
            lambda: indexed_documents(context.open_store(version.collection_id), version.commit),
        )
    )
