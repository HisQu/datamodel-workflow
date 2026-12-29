"""Companion admissions over the document-collection port (`data_companion_admissions`).

One admission per app and capture, by a unique index; it moves only by a write that names
the state it moves from.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.data.knowledge.companion_admissions.models import (
    REPLAYABLE_ADMISSION_EVENTS,
    Admission,
    AdmissionState,
)
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.data.knowledge.companion_admissions.models import AdmissionEvent
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.documents import Document, DocumentCollection

ADMISSIONS_COLLECTION_NAME: Final = "data_companion_admissions"


class _AdmissionDocument(StoredDocument):
    id: str = Field(alias="_id")
    app_id: str
    capture_id: str
    state: AdmissionState
    admission: dict[str, JsonValue]


@final
class MongoAdmissionRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="app_capture",
            keys=(("app_id", SortDirection.ASCENDING), ("capture_id", SortDirection.ASCENDING)),
            unique=True,
        ),
        IndexDefinition(name="state", keys=(("state", SortDirection.ASCENDING),)),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def find(self, app_id: str, capture_id: str) -> Admission | None:
        document = await self._collection.find_one({"app_id": app_id, "capture_id": capture_id})
        return _admission(document) if document is not None else None

    async def insert(self, admission: Admission) -> Admission:
        proposal = admission.proposal
        stored = _AdmissionDocument(
            id=proposal.proposal_id,
            app_id=proposal.app_id,
            capture_id=proposal.delegation_ref,
            state=admission.state,
            admission=admission.model_dump(mode="json"),
        )
        if await self._collection.insert_one(stored.to_document()) is InsertOutcome.INSERTED:
            return admission
        existing = await self.find(proposal.app_id, proposal.delegation_ref)
        if existing is None:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "An admission ID collided.")
        return existing

    async def pending(self) -> tuple[Admission, ...]:
        documents = await self._collection.find_many(
            {
                "state": {
                    "$in": [AdmissionState.RECORDED.value, AdmissionState.MODELLING_OPENING.value]
                }
            },
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return tuple(_admission(document) for document in documents)

    async def of_lineage(
        self, app_id: str, project_id: ProjectId, entity_root: str
    ) -> tuple[Admission, ...]:
        documents = await self._collection.find_many(
            {
                "app_id": app_id,
                "admission.proposal.project_id": str(project_id),
                "admission.proposal.base_results.entity_root": entity_root,
            },
            sort=[
                ("admission.proposal.received_at", SortDirection.DESCENDING),
                ("_id", SortDirection.DESCENDING),
            ],
            limit=None,
        )
        return tuple(_admission(document) for document in documents)

    async def transition(
        self, admission: Admission, event: AdmissionEvent, changed: Admission
    ) -> Admission:
        proposal = admission.proposal
        document = await self._collection.find_one_and_update(
            {
                "app_id": proposal.app_id,
                "capture_id": proposal.delegation_ref,
                "state": admission.state.value,
            },
            {"$set": {"state": changed.state.value, "admission": changed.model_dump(mode="json")}},
        )
        if document is None:
            current = await self.find(proposal.app_id, proposal.delegation_ref)
            if current == changed and event in REPLAYABLE_ADMISSION_EVENTS:
                return current
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The admission moved on; read it again.",
                details={"state_machine": "companion_admission"},
            )
        return _admission(document)


def _admission(document: Document) -> Admission:
    return stored_value(Admission, _AdmissionDocument.from_document(document).admission)
