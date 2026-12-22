"""Reading rounds over the document-collection port: `data_reading_rounds` (one per round),
`data_reading_verdicts` (one per round, annotator, item and statement; the newest replaces
it), `data_document_readings` and `data_staged_readings` (each one per round, annotator and
item). Each stores its
domain value whole; the top-level fields are what the queries and indexes use.

Rounds stored before 18 Dec name one `lead` and the round's `annotators`; reads take them as
`leads` and each document's `readers` (`_current_round`), and `upgrade_stored`, run at every
start, rewrites them so. Temporary: once a deploy's log reads "Reading rounds: nothing to
upgrade", delete `_current_round` and `upgrade_stored`."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.data.knowledge.domain.reading_round_changes import changed_meanwhile
from dmw.data.knowledge.domain.reading_rounds import (
    DocumentReading,
    ReadingRound,
    RoundRerun,
    RoundState,
    StagedReading,
    StatementVerdict,
    round_not_found,
)
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.data.knowledge.domain.reading_round_changes import RoundRule
    from dmw.kernel.persistence.documents import Document, DocumentCollection

type PersonalValue = StatementVerdict | DocumentReading | StagedReading

_logger: Final = logging.getLogger(__name__)
_FORMER: Final[Document] = {"round.lead": {"$exists": True}}
"""A round stored before 18 Dec: one lead, and the round's annotators."""
READING_ROUNDS_COLLECTION_NAME: Final = "data_reading_rounds"
READING_VERDICTS_COLLECTION_NAME: Final = "data_reading_verdicts"
DOCUMENT_READINGS_COLLECTION_NAME: Final = "data_document_readings"
STAGED_READINGS_COLLECTION_NAME: Final = "data_staged_readings"


class _RoundDocument(StoredDocument):
    id: str = Field(alias="_id")
    project_id: str
    people: tuple[str, ...]
    """The leads and the readers: whose rounds a person is listed."""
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

    async def of_person(self, project_id: str, person: str | None) -> list[ReadingRound]:
        query: Document = {"project_id": project_id, "state": {"$ne": RoundState.DELETED}}
        if person is not None:
            query["people"] = person
        documents = await self._collection.find_many(
            query,
            sort=[("round.opened_at", SortDirection.DESCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_round(document) for document in documents]

    async def add_rerun(self, round_id: str, rerun: RoundRerun) -> bool:
        stored = rerun.model_dump(mode="json")
        taken = {key: stored[key] for key in ("item", "reader", "staged_at")}
        return await self._collection.update_one(
            {"_id": round_id, "round.reruns": {"$not": {"$elemMatch": taken}}},
            {"$push": {"round.reruns": stored}},
        )

    async def change(self, round_id: str, rule: RoundRule) -> ReadingRound:
        for _ in range(2):
            document = await self._collection.find_one({"_id": round_id})
            if document is None:
                raise round_not_found(round_id)
            changed = rule(_round(document))
            if await self._collection.update_one(*_replacement(document, changed)):
                return changed
        raise changed_meanwhile()

    async def upgrade_stored(self) -> int:
        """Rewrite each round stored before 18 Dec in today's shape; how many it rewrote."""
        documents = await self._collection.find_many(
            _FORMER, sort=[("_id", SortDirection.ASCENDING)], limit=None
        )
        former = [_RoundDocument.from_document(document) for document in documents]
        _logger.info(
            "Reading rounds: %s",
            f"{len(former)} to upgrade" if former else "nothing to upgrade",
            extra=log_fields(event="reading_rounds_upgrade", rounds=len(former)),
        )
        for stored in former:
            # Conditional on the former shape: a second start, or a people change first, finds none.
            await self._collection.update_one(
                {"_id": stored.id, **_FORMER}, {"$set": {"round": _current_round(stored.round)}}
            )
        return len(former)


@final
class MongoPersonalRecords[ValueT: PersonalValue]:
    """One kind of a person's records in a round, each stored whole under its key: a record
    for the same unit replaces the one stored."""

    __slots__ = ("_collection", "_key", "_kind")

    INDEXES: Final = _ROUND_ANNOTATOR

    def __init__(
        self, collection: DocumentCollection, kind: type[ValueT], key: Callable[[ValueT], str]
    ) -> None:
        self._collection = collection
        self._kind = kind
        self._key = key

    async def store(self, value: ValueT) -> None:
        await _replace(
            self._collection,
            _PersonalDocument(
                id=self._key(value),
                round_id=value.round_id,
                annotator=value.annotator,
                value=value.model_dump(mode="json"),
            ).to_document(),
        )

    async def remove(self, value: ValueT) -> None:
        await self._collection.delete_one({"_id": self._key(value)})

    async def list_for(self, round_id: str, annotator: str | None) -> list[ValueT]:
        return [
            stored_value(self._kind, _PersonalDocument.from_document(document).value)
            for document in await _of_round(self._collection, round_id, annotator)
        ]


def verdict_records(collection: DocumentCollection) -> MongoPersonalRecords[StatementVerdict]:
    return MongoPersonalRecords(collection, StatementVerdict, _verdict_key)


def item_records[ValueT: DocumentReading | StagedReading](
    collection: DocumentCollection, kind: type[ValueT]
) -> MongoPersonalRecords[ValueT]:
    """A record per round, annotator and item: readings, or staged readings."""
    return MongoPersonalRecords(collection, kind, lambda v: f"{v.round_id}|{v.annotator}|{v.item}")


async def _of_round(
    collection: DocumentCollection, round_id: str, annotator: str | None
) -> list[Document]:
    query: Document = {"round_id": round_id}
    if annotator is not None:
        query["annotator"] = annotator
    return await collection.find_many(query, sort=[("_id", SortDirection.ASCENDING)], limit=None)


def _round_document(reading_round: ReadingRound) -> _RoundDocument:
    return _RoundDocument(
        id=reading_round.round_id,
        project_id=reading_round.project_id,
        people=tuple(dict.fromkeys((*reading_round.leads, *reading_round.annotators))),
        state=reading_round.state,
        round=reading_round.model_dump(mode="json"),
    )


_CHANGED: Final = ("leads", "items", "state", "closed_at", "deleted")
"""What a change may set: not its reruns, which a lead adds meanwhile."""


def _replacement(document: Document, changed: ReadingRound) -> tuple[Document, Document]:
    """The query and update that store `changed` over the round read as `document`, if its state,
    leads and documents are still the values stored there, compared as stored, whatever shape
    wrote them. The fields of the shape before 18 Dec go, as leads and readers replace them."""
    read, stored = _RoundDocument.from_document(document), _round_document(changed)
    unchanged: Document = {
        "_id": read.id,
        "state": read.state.value,
        "round.leads": read.round.get("leads"),
        "round.items": read.round["items"],
    }
    return unchanged, {
        "$set": {
            "state": stored.state.value,
            "people": list(stored.people),
            **{f"round.{key}": stored.round[key] for key in _CHANGED if key in stored.round},
        },
        "$unset": {"round.lead": "", "round.annotators": ""},
    }


def _round(document: Document) -> ReadingRound:
    return stored_value(ReadingRound, _current_round(_RoundDocument.from_document(document).round))


def _current_round(stored: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """A round as stored before 18 Dec, one `lead` and the round's `annotators`, as today's:
    its lead the one lead, and every annotator a reader of every document. Others as they are."""
    if "lead" not in stored:
        return stored
    rest = {key: value for key, value in stored.items() if key not in {"lead", "annotators"}}
    items = stored["items"] if isinstance(stored["items"], list) else []
    return {
        **rest,
        "leads": [stored["lead"]],
        "items": [
            {**item, "readers": stored["annotators"]} for item in items if isinstance(item, dict)
        ],
    }


def _verdict_key(verdict: StatementVerdict) -> str:
    """One per statement and annotator, and one per mention of it judged on its own."""
    key = f"{verdict.round_id}|{verdict.annotator}|{verdict.item}|{verdict.number}"
    return key if verdict.part is None else f"{key}|{verdict.part}"
