"""Record browsing and export queries over the existing branch storage."""

from __future__ import annotations

import random
from datetime import date, datetime
from typing import Any, cast

from bson import ObjectId
from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI.database_connector import get_collection
from pymongo.asynchronous.collection import AsyncCollection

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
from datamodel_workflow.generation_placeholders import generation_placeholder_projection
from datamodel_workflow.record_views import RawRecord


async def read_raw(regest_id: str) -> RawRecord | None:
    return cast(RawRecord | None, await rg_raw.get_regest_raw_by_regest_id(regest_id))


def _serialize_bson_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _serialize_bson_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_serialize_bson_value(item) for item in value]
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _dedupe_docs_by_id(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for doc in docs:
        doc_id = str(doc.get("_id", ""))
        if doc_id in seen_ids:
            continue
        seen_ids.add(doc_id)
        deduped.append(doc)
    return deduped


def _metadata_page_stages(
    sort_by: str | None, offset: int, page_size: int
) -> list[dict[str, Any]]:
    ordering = (
        {"created_at": -1}
        if sort_by == "created_at"
        else {"regest_id": 1, "version": -1}
    )
    return [{"$sort": ordering}, {"$skip": offset}, {"$limit": page_size}]


async def _raw_regests_metadata(
    raw_collection: AsyncCollection[dict[str, Any]],
    branch_annotation_collection_name: str,
    regest_id: str | None,
    offset: int,
    page_size: int,
) -> tuple[list[dict[str, object]], int]:
    raw_match = {"id": regest_id} if regest_id else None
    excluded: list[dict[str, Any]] = [
        *([{"$match": raw_match}] if raw_match else []),
        {
            "$lookup": {
                "from": branch_annotation_collection_name,
                "let": {"rid": "$id"},
                "pipeline": [
                    {"$match": {"$expr": {"$eq": ["$regest_id", "$$rid"]}}},
                    {"$limit": 1},
                ],
                "as": "anns",
            }
        },
        {"$match": {"anns": {"$size": 0}}},
    ]
    pipeline: list[dict[str, Any]] = [
        *excluded,
        {"$project": {"_id": 0, "id": 1}},
        {"$skip": offset},
        {"$limit": page_size},
    ]

    cursor = await raw_collection.aggregate(pipeline)
    page_raw = await cursor.to_list(length=page_size)
    page_ids = [doc["id"] for doc in page_raw]

    count_cursor = await raw_collection.aggregate([*excluded, {"$count": "cnt"}])

    total_raw = await count_cursor.to_list(length=None)
    total = total_raw[0]["cnt"] if total_raw else 0

    items: list[dict[str, object]] = []
    for rid in page_ids:
        items.append({"id": rid, "type": "raw", "version": None})
    return items, total


async def _annotated_regests_metadata(
    ann_collection: AsyncCollection[dict[str, Any]],
    regest_id: str | None,
    sort_by: str | None,
    offset: int,
    page_size: int,
) -> tuple[list[dict[str, object]], int]:
    annotated_match: dict[str, Any] = {
        "ontology.ontology_collection_id": {"$exists": False}
    }
    if regest_id:
        annotated_match["regest_id"] = regest_id

    pipeline: list[dict[str, Any]] = [
        {"$match": annotated_match},
        {
            "$project": {
                "regest_id": 1,
                "version": 1,
                "created_at": 1,
                "generation_placeholder": generation_placeholder_projection(),
                "_id": 0,
            }
        },
    ]

    pipeline.extend(_metadata_page_stages(sort_by, offset, page_size))

    cursor = await ann_collection.aggregate(pipeline)
    page_docs = await cursor.to_list(length=page_size)

    if regest_id:
        total = await ann_collection.count_documents(annotated_match)
    else:
        count_pipeline = [
            {"$match": annotated_match},
            {"$group": {"_id": "$regest_id"}},
        ]

        count_cursor = await ann_collection.aggregate(count_pipeline)
        total_docs = await count_cursor.to_list(length=None)
        total = len(total_docs)

    items: list[dict[str, object]] = []
    for doc in page_docs:
        items.append(
            {
                "id": doc["regest_id"],
                "type": "annotated",
                "version": doc["version"],
                "generation_placeholder": bool(doc.get("generation_placeholder")),
            }
        )
    return items, total


async def _ontology_regests_metadata(
    ont_collection: AsyncCollection[dict[str, Any]],
    branch_annotation_collection_name: str,
    regest_id: str | None,
    sort_by: str | None,
    offset: int,
    page_size: int,
) -> tuple[list[dict[str, object]], int]:
    ontology_match = {"regest_id": regest_id} if regest_id else None
    pipeline: list[dict[str, Any]] = [
        *([{"$match": ontology_match}] if ontology_match else []),
        {
            "$lookup": {
                "from": branch_annotation_collection_name,
                "let": {"ont_id": {"$toString": "$_id"}},
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$eq": [
                                    "$ontology.ontology_collection_id",
                                    "$$ont_id",
                                ]
                            }
                        }
                    },
                    {"$project": {"version": 1, "created_at": 1, "_id": 0}},
                ],
                "as": "linked_annotations",
            }
        },
        {
            "$project": {
                "regest_id": 1,
                "version": 1,
                "created_at": 1,
                "linked_annotations": 1,
                "generation_placeholder": generation_placeholder_projection(),
                "_id": 0,
            }
        },
    ]

    pipeline.extend(_metadata_page_stages(sort_by, offset, page_size))

    cursor = await ont_collection.aggregate(pipeline)
    page_docs = await cursor.to_list(length=page_size)

    total_count = await ont_collection.count_documents(ontology_match or {})
    total = total_count

    items: list[dict[str, object]] = []
    for doc in page_docs:
        items.append(
            {
                "id": doc["regest_id"],
                "type": "ontology",
                "version": doc["version"],
                "linked_annotations": doc.get("linked_annotations", []),
                "generation_placeholder": bool(doc.get("generation_placeholder")),
            }
        )

    return items, total


async def metadata_page(
    db_name: str,
    raw_collection_name: str,
    context: branch_storage.BranchContext,
    *,
    regest_type: str | None,
    regest_id: str | None,
    sort_by: str | None,
    offset: int,
    page_size: int,
) -> tuple[list[dict[str, object]], int]:
    if regest_type in (None, "raw"):
        collection = await get_collection(db_name, raw_collection_name)
        return await _raw_regests_metadata(
            collection, context.annotation_collection, regest_id, offset, page_size
        )
    if regest_type == "annotated":
        collection = await get_collection(db_name, context.annotation_collection)
        return await _annotated_regests_metadata(
            collection, regest_id, sort_by, offset, page_size
        )
    collection = await get_collection(db_name, context.ontology_collection)
    return await _ontology_regests_metadata(
        collection, context.annotation_collection, regest_id, sort_by, offset, page_size
    )


async def random_record(
    db_name: str,
    raw_collection_name: str,
    seed: int | None,
) -> tuple[str, RawRecord, int, int, int]:
    collection = await get_collection(db_name, raw_collection_name)
    if collection is None:
        raise IntegrityViolation("Raw record collection is unavailable.")
    total = await collection.count_documents({})
    if total <= 0:
        raise ResourceNotFound("No raw records are available.")
    if seed is None:
        seed = random.SystemRandom().randrange(0, 2**31 - 1)
    index = seed % total
    docs = (
        await collection.find({}, {"id": 1, "_id": 0})
        .sort("id", 1)
        .skip(index)
        .limit(1)
        .to_list(length=1)
    )
    if not docs:
        raise ResourceNotFound("The selected raw record is unavailable.")
    regest_id = docs[0]["id"]
    raw = await read_raw(regest_id)
    if raw is None:
        raise ResourceNotFound("The selected raw record is unavailable.")
    return regest_id, raw, index + 1, total, seed


async def neighbors(
    db_name: str,
    raw_collection_name: str,
    regest_id: str,
) -> tuple[str | None, str | None]:
    collection = await get_collection(db_name, raw_collection_name)
    if collection is None:
        raise IntegrityViolation("Raw record collection is unavailable.")
    if not await collection.find_one({"id": regest_id}, {"_id": 1}):
        raise ResourceNotFound("Raw record does not exist.")
    previous = (
        await collection.find({"id": {"$lt": regest_id}}, {"id": 1, "_id": 0})
        .sort("id", -1)
        .limit(1)
        .to_list(length=1)
    )
    following = (
        await collection.find({"id": {"$gt": regest_id}}, {"id": 1, "_id": 0})
        .sort("id", 1)
        .limit(1)
        .to_list(length=1)
    )
    return previous[0]["id"] if previous else None, following[0][
        "id"
    ] if following else None


async def export_documents(
    db_name: str,
    raw_collection_name: str,
    context: branch_storage.BranchContext,
    regest_ids: list[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    raw_collection = await get_collection(db_name, raw_collection_name)
    ann_collection = await get_collection(db_name, context.annotation_collection)
    ont_collection = await get_collection(db_name, context.ontology_collection)
    if raw_collection is None or ann_collection is None or ont_collection is None:
        raise IntegrityViolation("Record export collections are unavailable.")
    raw_docs = await raw_collection.find({"id": {"$in": regest_ids}}).to_list(
        length=None
    )
    annotation_docs = await ann_collection.find(
        {"regest_id": {"$in": regest_ids}}
    ).to_list(length=None)
    ontology_docs = await ont_collection.find(
        {"regest_id": {"$in": regest_ids}}
    ).to_list(length=None)
    raw_by_id = {
        str(doc["id"]).strip(): _serialize_bson_value(doc)
        for doc in _dedupe_docs_by_id(raw_docs)
        if str(doc.get("id", "")).strip()
    }
    annotations_by_id: dict[str, list[dict[str, Any]]] = {}
    ontologies_by_id: dict[str, list[dict[str, Any]]] = {}
    for documents, grouped in (
        (annotation_docs, annotations_by_id),
        (ontology_docs, ontologies_by_id),
    ):
        for doc in _dedupe_docs_by_id(documents):
            regest_id = str(doc.get("regest_id", "")).strip()
            if regest_id:
                grouped.setdefault(regest_id, []).append(_serialize_bson_value(doc))
    items = []
    missing = []
    for regest_id in regest_ids:
        raw = raw_by_id.get(regest_id)
        annotations = annotations_by_id.get(regest_id, [])
        ontologies = ontologies_by_id.get(regest_id, [])
        if raw is None and not annotations and not ontologies:
            missing.append(regest_id)
        items.append(
            {
                "regest_id": regest_id,
                "raw": raw,
                "annotations": annotations,
                "ontologies": ontologies,
            }
        )
    return items, missing
