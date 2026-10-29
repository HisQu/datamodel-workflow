"""Open exact versions by reference: a document by `<item id>@<blob id>`, a segment by its
path in that document (FR-CORPUS-4, NFR-16); and find a document's latest version by its
ID alone. Reading needs `read_project` in the document's project.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter

from dmw.accounts import Action
from dmw.api.routes.content.bodies import (
    DocumentBody,
    LatestDocumentVersionBody,
    SegmentVersionBody,
)
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller, ContentCaller
from dmw.content.public.versioning import CollectionRecord
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import SegmentPath, SegmentRef, VersionRef

references_router = APIRouter(prefix="/content", tags=["content references"])


@references_router.get(
    "/documents/{document_id}/latest",
    summary="The version of a document in the latest version of its corpus",
    responses=CONTENT_READ_RESPONSES,
)
async def find_latest_document_version(
    document_id: str, caller: Caller
) -> LatestDocumentVersionBody:
    item_id = ItemId.parse(document_id)
    corpus = await caller.content.corpora.corpus_of_item(item_id)
    await caller.require(Action.READ_PROJECT, corpus.project_id)
    return LatestDocumentVersionBody.of(
        await caller.content.corpora.latest_document_version(item_id)
    )


@references_router.get(
    "/documents/{reference}",
    summary="The exact document version a reference names",
    responses=CONTENT_READ_RESPONSES,
)
async def open_document(reference: str, caller: Caller) -> DocumentBody:
    version_reference = VersionRef.parse(reference)
    corpus = await _permitted_corpus(version_reference, caller)
    return DocumentBody.of(
        await caller.content.corpora.open_document(version_reference), corpus.collection_id
    )


@references_router.get(
    "/documents/{reference}/segments/{segment_path:path}",
    summary="One segment of an exact document version, with its text",
    responses=CONTENT_READ_RESPONSES,
)
async def open_segment(reference: str, segment_path: str, caller: Caller) -> SegmentVersionBody:
    version_reference = VersionRef.parse(reference)
    await _permitted_corpus(version_reference, caller)
    segment_reference = SegmentRef(
        document=version_reference, segment_path=SegmentPath.parse(segment_path)
    )
    return SegmentVersionBody.of(await caller.content.corpora.open_segment(segment_reference))


async def _permitted_corpus(reference: VersionRef, caller: ContentCaller) -> CollectionRecord:
    """The corpus that holds the referenced document, once the caller may read its project."""
    corpus = await caller.content.corpora.corpus_of_item(reference.item_id)
    await caller.require(Action.READ_PROJECT, corpus.project_id)
    return corpus
