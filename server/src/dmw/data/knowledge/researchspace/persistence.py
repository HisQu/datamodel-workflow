"""Projects' ResearchSpace settings and publications over the document-collection port
(`data_researchspace_projects`, `data_researchspace_publications`). A publication moves only
along its state machine, by a write that names the state it moves from."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.data.knowledge.persistence.guarded_transitions import guarded_transition
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.data.knowledge.researchspace.domain import (
    OPEN_PUBLICATION_STATES,
    PUBLICATION_STATE_MACHINE,
    ProjectPublishing,
    Publication,
    PublicationState,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.values import DatasetId
    from dmw.data.knowledge.researchspace.domain import PublicationEvent
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.documents import Document, DocumentCollection

PROJECTS_COLLECTION_NAME: Final = "data_researchspace_projects"
PUBLICATIONS_COLLECTION_NAME: Final = "data_researchspace_publications"


class _ProjectDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    publishes: bool
    setting: dict[str, JsonValue]


class _PublicationDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    dataset_id: uuid.UUID
    version: int
    state: PublicationState
    requested_at: datetime
    publication: dict[str, JsonValue]


@final
class MongoProjectPublishing:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(name="publishes", keys=(("publishes", SortDirection.ASCENDING),)),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def ensure_ready(self) -> None:
        await self._collection.ensure_indexes(self.INDEXES)

    async def find(self, project_id: ProjectId) -> ProjectPublishing | None:
        document = await self._collection.find_one({"_id": project_id.value})
        return _setting(document) if document is not None else None

    async def publishing(self) -> list[ProjectPublishing]:
        documents = await self._collection.find_many(
            {"publishes": True}, sort=[("_id", SortDirection.ASCENDING)], limit=None
        )
        return [_setting(document) for document in documents]

    async def save(self, setting: ProjectPublishing) -> None:
        document = _ProjectDocument(
            id=uuid.UUID(setting.project_id),
            publishes=setting.publishes,
            setting=setting.model_dump(mode="json"),
        ).to_document()
        if await self._collection.insert_one(document) is InsertOutcome.DUPLICATE_KEY:
            await self._collection.update_one(
                {"_id": document["_id"]},
                {"$set": {"publishes": document["publishes"], "setting": document["setting"]}},
            )


@final
class MongoPublications:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="project_state",
            keys=(("project_id", SortDirection.ASCENDING), ("state", SortDirection.ASCENDING)),
        ),
        IndexDefinition(
            name="dataset_version",
            keys=(("dataset_id", SortDirection.ASCENDING), ("version", SortDirection.ASCENDING)),
        ),
        IndexDefinition(name="state", keys=(("state", SortDirection.ASCENDING),)),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def ensure_ready(self) -> None:
        await self._collection.ensure_indexes(self.INDEXES)

    async def insert(self, record: Publication) -> None:
        outcome = await self._collection.insert_one(_publication_document(record).to_document())
        if outcome is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "A publication with this ID already exists.",
                details={"resource_kind": "researchspace_publication"},
            )

    async def latest_published(self, project_id: ProjectId) -> Publication | None:
        """The project's live release: its newest finished publication."""
        documents = await self._collection.find_many(
            {"project_id": project_id.value, "state": PublicationState.PUBLISHED.value},
            sort=[("requested_at", SortDirection.DESCENDING)],
            limit=1,
        )
        return _publication(documents[0]) if documents else None

    async def list_of_version(self, dataset_id: DatasetId, number: int) -> list[Publication]:
        """Newest first."""
        documents = await self._collection.find_many(
            {"dataset_id": dataset_id.value, "version": number},
            sort=[("requested_at", SortDirection.DESCENDING)],
            limit=None,
        )
        return [_publication(document) for document in documents]

    async def list_of_project(self, project_id: ProjectId) -> list[Publication]:
        """Newest first."""
        documents = await self._collection.find_many(
            {"project_id": project_id.value},
            sort=[("requested_at", SortDirection.DESCENDING)],
            limit=None,
        )
        return [_publication(document) for document in documents]

    async def list_open(self) -> list[Publication]:
        """Publications not yet published or failed, oldest first."""
        documents = await self._collection.find_many(
            {"state": {"$in": [state.value for state in OPEN_PUBLICATION_STATES]}},
            sort=[("requested_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_publication(document) for document in documents]

    async def transition(
        self, record: Publication, event: PublicationEvent, changed: Publication
    ) -> Publication:
        updated = await guarded_transition(
            self._collection,
            PUBLICATION_STATE_MACHINE,
            key=uuid.UUID(record.publication_id),
            state=record.state,
            event=event,
            changed_state=changed.state,
            payload_field="publication",
            payload=changed.model_dump(mode="json"),
        )
        return _publication(updated)


def _setting(document: Document) -> ProjectPublishing:
    return stored_value(ProjectPublishing, _ProjectDocument.from_document(document).setting)


def _publication_document(record: Publication) -> _PublicationDocument:
    return _PublicationDocument(
        id=uuid.UUID(record.publication_id),
        project_id=uuid.UUID(record.project_id),
        dataset_id=uuid.UUID(record.dataset_id),
        version=record.version,
        state=record.state,
        requested_at=record.requested_at,
        publication=record.model_dump(mode="json"),
    )


def _publication(document: Document) -> Publication:
    return stored_value(Publication, _PublicationDocument.from_document(document).publication)
