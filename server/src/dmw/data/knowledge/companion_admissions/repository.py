"""Durable admission and outbox records through the kernel collection port."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import Field, JsonValue

from dmw.data.knowledge.companion_admissions.models import (
    ADMISSION_STATE_MACHINE,
    Admission,
    AdmissionEvent,
    AdmissionState,
)
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

ADMISSIONS_COLLECTION: Final = "data_companion_admissions"


class _AdmissionDocument(StoredDocument):
    id: str = Field(alias="_id")
    app_id: str
    capture_id: str
    state: AdmissionState
    admission: dict[str, JsonValue]


class AdmissionRepository:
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

    async def ensure_ready(self) -> None:
        await self._collection.ensure_indexes(self.INDEXES)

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
        return same_capture(existing, proposal.payload_digest)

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

    async def of_lineage(self, app_id: str, entity_root: str) -> tuple[Admission, ...]:
        documents = await self._collection.find_many(
            {"app_id": app_id, "admission.proposal.base_results.entity_root": entity_root},
            sort=[
                ("admission.proposal.received_at", SortDirection.DESCENDING),
                ("_id", SortDirection.DESCENDING),
            ],
            limit=None,
        )
        return tuple(_admission(document) for document in documents)

    async def transition(  # noqa: PLR0913 - optional facts recorded by a delivery event
        self,
        admission: Admission,
        event: AdmissionEvent,
        *,
        answer_ref: str | None = None,
        failure: str | None = None,
        modelling_entry_ref: str | None = None,
        change_set_id: str | None = None,
    ) -> Admission:
        target = ADMISSION_STATE_MACHINE.apply(admission.state, event)
        changed = admission.model_copy(
            update={
                "state": target,
                "answer_ref": answer_ref,
                "delivery_failure": failure,
                "modelling_entry_ref": modelling_entry_ref or admission.modelling_entry_ref,
                "change_set_id": change_set_id or admission.change_set_id,
            }
        )
        proposal = admission.proposal
        document = await self._collection.find_one_and_update(
            {
                "app_id": proposal.app_id,
                "capture_id": proposal.delegation_ref,
                "state": admission.state.value,
            },
            {"$set": {"state": target.value, "admission": changed.model_dump(mode="json")}},
        )
        if document is None:
            current = await self.find(proposal.app_id, proposal.delegation_ref)
            if current == changed and event is not AdmissionEvent.OPEN_MODELLING:
                return current
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The admission moved on; read it again.",
                details={"state_machine": "companion_admission"},
            )
        return _admission(document)


def same_capture(admission: Admission, digest: str) -> Admission:
    if admission.proposal.payload_digest != digest:
        raise DmwError(
            ErrorCode.CAPTURE_CONFLICT,
            "This capture ID already names different capture bytes.",
        )
    return admission


def _admission(document: Document) -> Admission:
    return stored_value(Admission, _AdmissionDocument.from_document(document).admission)
