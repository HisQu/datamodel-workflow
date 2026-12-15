"""Reading rounds over the document-collection port: `data_reading_rounds` (one per round),
`data_reading_verdicts` (one per round, annotator, item and statement; the newest replaces
it) and `data_document_readings` (one per round, annotator and item). Each stores its
domain value whole; the top-level fields are what the queries and indexes use."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.data.knowledge.domain.reading_rounds import (
    DocumentReading,
    ReadingRound,
    RoundState,
    StatementVerdict,
)
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

READING_ROUNDS_COLLECTION_NAME: Final = "data_reading_rounds"
READING_VERDICTS_COLLECTION_NAME: Final = "data_reading_verdicts"
DOCUMENT_READINGS_COLLECTION_NAME: Final = "data_document_readings"


class _RoundDocument(StoredDocument):
    id: str = Field(alias="_id")
    project_id: str
    people: tuple[str, ...]
    """The lead and the annotators: whose rounds a person is listed."""
    state: RoundState
    round: dict[str, JsonValue]


class _PersonalDocument(StoredDocument):
    id: str = Field(alias="_id")
    round_id: str
    annotator: str
    value: dict[str, JsonValue]


async def _replace(collection: DocumentCollection, document: Document) -> None:
    if await collection.insert_one(document) is InsertOutcome.DUPLICATE_KEY:
        key = document.pop("_id")
        await collection.update_one({"_id": key}, {"$set": document})


_ROUND_ANNOTATOR: Final = (
    IndexDefinition(
        name="round_annotator",
        keys=(("round_id", SortDirection.ASCENDING), ("annotator", SortDirection.ASCENDING)),
    ),
)


@final
class MongoReadingRoundRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="project_people",
            keys=(("project_id", SortDirection.ASCENDING), ("people", SortDirection.ASCENDING)),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, reading_round: ReadingRound) -> None:
        await self._collection.insert_one(_round_document(reading_round).to_document())

    async def find(self, round_id: str) -> ReadingRound | None:
        document = await self._collection.find_one({"_id": round_id})
        return None if document is None else _round(document)

    async def of_person(self, project_id: str, person: str) -> list[ReadingRound]:
        documents = await self._collection.find_many(
            {"project_id": project_id, "people": person},
            sort=[("round.opened_at", SortDirection.DESCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_round(document) for document in documents]

    async def close(self, reading_round: ReadingRound) -> bool:
        stored = _round_document(reading_round)
        return await self._collection.update_one(
            {"_id": stored.id, "state": RoundState.OPEN.value},
            {"$set": {"state": stored.state.value, "round": stored.round}},
        )


@final
class MongoReadingVerdictRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = _ROUND_ANNOTATOR

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def store(self, verdict: StatementVerdict) -> None:
        key = f"{verdict.round_id}|{verdict.annotator}|{verdict.item}|{verdict.number}"
        if verdict.part is not None:
            key = f"{key}|{verdict.part}"
        await _replace(
            self._collection, _personal(key, verdict.round_id, verdict.annotator, verdict)
        )

    async def list_for(self, round_id: str, annotator: str | None) -> list[StatementVerdict]:
        return [
            stored_value(StatementVerdict, _PersonalDocument.from_document(document).value)
            for document in await _of_round(self._collection, round_id, annotator)
        ]


@final
class MongoDocumentReadingRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = _ROUND_ANNOTATOR

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def store(self, reading: DocumentReading) -> None:
        key = f"{reading.round_id}|{reading.annotator}|{reading.item}"
        await _replace(
            self._collection, _personal(key, reading.round_id, reading.annotator, reading)
        )

    async def list_for(self, round_id: str, annotator: str | None) -> list[DocumentReading]:
        return [
            stored_value(DocumentReading, _PersonalDocument.from_document(document).value)
            for document in await _of_round(self._collection, round_id, annotator)
        ]


async def _of_round(
    collection: DocumentCollection, round_id: str, annotator: str | None
) -> list[Document]:
    query: Document = {"round_id": round_id}
    if annotator is not None:
        query["annotator"] = annotator
    return await collection.find_many(query, sort=[("_id", SortDirection.ASCENDING)], limit=None)


def _personal(
    key: str, round_id: str, annotator: str, value: StatementVerdict | DocumentReading
) -> Document:
    return _PersonalDocument(
        id=key, round_id=round_id, annotator=annotator, value=value.model_dump(mode="json")
    ).to_document()


def _round_document(reading_round: ReadingRound) -> _RoundDocument:
    return _RoundDocument(
        id=reading_round.round_id,
        project_id=reading_round.project_id,
        people=(reading_round.lead, *reading_round.annotators),
        state=reading_round.state,
        round=reading_round.model_dump(mode="json"),
    )


def _round(document: Document) -> ReadingRound:
    return stored_value(ReadingRound, _RoundDocument.from_document(document).round)
