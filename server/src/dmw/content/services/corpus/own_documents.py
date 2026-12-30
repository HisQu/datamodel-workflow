"""Whether a document is one of a project's own: asked before a reference written inside the
project's content is opened."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.collections import CollectionKind

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import CollectionId, ItemId


async def in_own_corpora(
    context: ContentContext, collection_id: CollectionId, document_id: ItemId
) -> bool:
    """Whether the document is in a corpus of the project `collection_id` belongs to. A reader
    of the project may read its corpora, never another project's (S2): so a document of
    another project and one that does not exist read alike, with the same record
    reads: neither another project's collection nor where its document lives is returned."""
    records = context.records
    await records.ensure_ready()
    own = await records.collections.find(collection_id)
    if own is None:
        return False
    corpora = await records.collections.list_for_project(own.project_id, CollectionKind.CORPUS)
    return await records.item_locations.lives_in(
        document_id, [corpus.collection_id for corpus in corpora]
    )
