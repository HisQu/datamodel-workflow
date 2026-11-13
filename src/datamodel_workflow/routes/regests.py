from __future__ import annotations

import asyncio
import logging
import random
from datetime import date, datetime
from typing import Any, Literal, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, field_validator

from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI.database_connector import get_collection

from .. import regest_search_parser

from .. import branch_storage
from ..annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
)
from ..auth import get_authorized_user, get_current_user
from ..generation_placeholders import (
    generation_placeholder_projection,
    is_generation_placeholder_entry,
)
from ..i18n import t as _t
from ..i18n import tr as _tr

logger = logging.getLogger(__name__)

MAX_EXPORT_REGEST_IDS = 2000


class RegestsExportRequest(BaseModel):
    regest_ids: list[str]
    branch: str = branch_storage.MAIN_BRANCH

    @field_validator("regest_ids")
    @classmethod
    def _validate_regest_ids(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []
        seen: set[str] = set()
        for raw_value in value:
            regest_id = str(raw_value).strip()
            if not regest_id:
                continue
            if not regest_id.isdigit():
                raise ValueError(
                    _t("regest.export.invalid_regest_id", regest_id=regest_id)
                )
            if regest_id in seen:
                continue
            seen.add(regest_id)
            normalized.append(regest_id)

        if not normalized:
            raise ValueError(_t("regest.export.at_least_one_id_required"))

        if len(normalized) > MAX_EXPORT_REGEST_IDS:
            raise ValueError(
                _t(
                    "regest.export.too_many_regest_ids",
                    max_count=MAX_EXPORT_REGEST_IDS,
                )
            )

        return normalized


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


async def _get_typed_regests_by_fulltext(
    *,
    db_name: str,
    raw_collection_name: str,
    branch_context: branch_storage.BranchContext,
    query: dict[str, Any],
    page: int,
    page_size: int,
    scoring_option: str,
    regest_type: str,
) -> tuple[list[dict[str, Any]], int]:
    raw_collection = await get_collection(db_name, raw_collection_name)
    if raw_collection is None:
        raise RuntimeError(
            f"Raw regest collection '{raw_collection_name}' is unavailable."
        )

    pipeline: list[dict[str, Any]] = [
        {
            "$search": {
                "index": "regest_raw_search",
                **rg_raw.query_to_mongodb(query, scoring_option=scoring_option),
            }
        },
        {
            "$project": {
                "_id": 0,
                "id": 1,
                "score": {"$meta": "searchScore"},
            }
        },
    ]

    if regest_type in ("annotated", "raw"):
        pipeline.append(
            {
                "$lookup": {
                    "from": branch_context.annotation_collection,
                    "let": {"regest_id": "$id"},
                    "pipeline": [
                        {
                            "$match": {
                                "$expr": {"$eq": ["$regest_id", "$$regest_id"]}
                            }
                        },
                        {"$limit": 1},
                    ],
                    "as": "_annotation_matches",
                }
            }
        )
    if regest_type in ("ontology", "raw"):
        pipeline.append(
            {
                "$lookup": {
                    "from": branch_context.ontology_collection,
                    "let": {"regest_id": "$id"},
                    "pipeline": [
                        {
                            "$match": {
                                "$expr": {"$eq": ["$regest_id", "$$regest_id"]}
                            }
                        },
                        {"$limit": 1},
                    ],
                    "as": "_ontology_matches",
                }
            }
        )

    if regest_type == "raw":
        pipeline.append(
            {
                "$match": {
                    "_annotation_matches.0": {"$exists": False},
                    "_ontology_matches.0": {"$exists": False},
                }
            }
        )
    else:
        match_field = (
            "_annotation_matches.0"
            if regest_type == "annotated"
            else "_ontology_matches.0"
        )
        pipeline.append({"$match": {match_field: {"$exists": True}}})

    offset = (page - 1) * page_size
    pipeline.append(
        {
            "$facet": {
                "results": [{"$skip": offset}, {"$limit": page_size}],
                "total": [{"$count": "total"}],
            }
        }
    )

    cursor = await raw_collection.aggregate(pipeline)
    facet_results = await cursor.to_list(length=1)
    if not facet_results:
        return [], 0

    facet = facet_results[0]
    total_results = facet["total"]
    total = total_results[0]["total"] if total_results else 0
    return facet["results"], total


def create_regests_router(
    *,
    db_name: str,
    raw_collection_name: str,
    annotated_collection_name: str,
    ontology_collection_name: str,
) -> APIRouter:
    router = APIRouter()

    @router.get("/api/regests/annotation-types")
    async def get_annotation_types(
        http_request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
    ):
        """Return annotation entity types available in the selected branch."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            annotation_collection = await get_collection(
                db_name, branch_context.annotation_collection
            )
            header_types, subentry_types = await asyncio.gather(
                annotation_collection.distinct("header_entities.type"),
                annotation_collection.distinct("subentry_entities.type"),
            )

            def normalize_types(values: list[Any]) -> list[str]:
                return sorted(
                    {
                        value.strip()
                        for value in values
                        if isinstance(value, str) and value.strip()
                    },
                    key=str.casefold,
                )

            return {
                "success": True,
                "header_entities": normalize_types(header_types),
                "subentry_entities": normalize_types(subentry_types),
            }
        except HTTPException:
            raise
        except Exception as exc:
            logger.error(
                "Error fetching annotation types for branch %s: %s", branch, exc
            )
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/regests/fulltext/{query}")
    @router.get("/api/regests/fulltext-with-annotation")
    @router.get("/api/regests/fulltext-with-annotation/{query}")
    async def get_fulltext_regests(
        http_request: Request,
        query: str = "",
        page: int = 1,
        page_size: int = 50,
        known_total: Optional[int] = None,
        regest_type: Optional[str] = None,
        header_annotation_labels: list[str] = Query(default=[]),
        subentry_annotation_labels: list[str] = Query(default=[]),
        specific_header_labels: list[str] = Query(default=[]),
        specific_header_values: list[str] = Query(default=[]),
        specific_subentry_labels: list[str] = Query(default=[]),
        specific_subentry_values: list[str] = Query(default=[]),
        scoring_option: Literal["constant", "Bm_25"] = "constant",
        branch: str = branch_storage.MAIN_BRANCH,
    ):
        """Search regests by full-text query, optionally filtering annotation labels."""
        try:
            if len(specific_header_labels) != len(specific_header_values) or len(
                specific_subentry_labels
            ) != len(specific_subentry_values):
                raise HTTPException(
                    status_code=400,
                    detail="Specific annotation labels and values must have matching lengths.",
                )
            if (
                not query.strip()
                and not header_annotation_labels
                and not subentry_annotation_labels
                and not specific_header_labels
                and not specific_subentry_labels
            ):
                raise HTTPException(
                    status_code=400,
                    detail="An empty query requires at least one annotation label.",
                )

            normalized_regest_type = (
                regest_type.lower() if regest_type and regest_type != "all" else None
            )
            logger.info(
                "Fetching fulltext regests for query=%s page=%s page_size=%s known_total=%s regest_type=%s scoring_option=%s branch=%s",
                query,
                page,
                page_size,
                known_total,
                normalized_regest_type,
                scoring_option,
                branch,
            )


            branch_context = await branch_storage.resolve_branch_context(branch)

            parsed_query = regest_search_parser.parse_regest_search_query(query)

            total = 0

            has_specific_annotation_filters = bool(
                specific_header_labels or specific_subentry_labels
            )
            if has_specific_annotation_filters:
                data, total = await branch_storage.get_regests_with_specific_annotations(
                    branch_context,
                    parsed_query,
                    header_annotation_labels + specific_header_labels,
                    [""] * len(header_annotation_labels) + specific_header_values,
                    subentry_annotation_labels + specific_subentry_labels,
                    [""] * len(subentry_annotation_labels) + specific_subentry_values,
                    page,
                    page_size,
                    scoring_option,
                )
            elif not header_annotation_labels and not subentry_annotation_labels:
                if normalized_regest_type is not None and normalized_regest_type in (
                    "annotated",
                    "raw",
                    "ontology",
                ):
                    data, total = await _get_typed_regests_by_fulltext(
                        db_name=db_name,
                        raw_collection_name=raw_collection_name,
                        branch_context=branch_context,
                        query=parsed_query,
                        page=page,
                        page_size=page_size,
                        scoring_option=scoring_option,
                        regest_type=normalized_regest_type,
                    )
                elif (
                    normalized_regest_type is None
                    and page > 1
                    and known_total is not None
                    and known_total >= 0
                ):
                    total = known_total
                    data = await rg_raw.get_regests_by_fulltext(
                        parsed_query,
                        page,
                        page_size,
                        scoring_option,
                    )
                else:
                    total = await rg_raw.count_regests_by_fulltext(
                        branch_context,
                        parsed_query,
                        normalized_regest_type,
                    )
                    data = await rg_raw.get_regests_by_fulltext(
                        parsed_query,
                        page,
                        page_size,
                        scoring_option,
                    )
            else:
                data, total = await branch_storage.get_regests_with_annotations(
                    branch_context,
                    parsed_query,
                    header_annotation_labels,
                    subentry_annotation_labels,
                    page,
                    page_size,
                    scoring_option,
                )

            if not data:
                return {
                    "success": True,
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "has_next": page * page_size < total,
                    "results": [],
                }

            annotation_collection = await get_collection(
                db_name, branch_context.annotation_collection
            )
            ontology_collection = await get_collection(
                db_name, branch_context.ontology_collection
            )

            regest_ids = [str(item["id"]) for item in data]
            annotation_ids = set(
                str(doc["regest_id"])
                for doc in await annotation_collection.find(
                    {"regest_id": {"$in": regest_ids}},
                    {"regest_id": 1, "_id": 0},
                ).to_list(length=None)
            )
            ontology_ids = set(
                str(doc["regest_id"])
                for doc in await ontology_collection.find(
                    {"regest_id": {"$in": regest_ids}},
                    {"regest_id": 1, "_id": 0},
                ).to_list(length=None)
            )

            results = []
            for item in data:
                regest_id = str(item["id"])
                has_annotation = regest_id in annotation_ids
                has_ontology = regest_id in ontology_ids

                available_types = {
                    "ontology": has_ontology,
                    "annotated": has_annotation,
                    "raw": not has_ontology and not has_annotation,
                }
                result_type = next(
                    (
                        candidate
                        for candidate in (
                            normalized_regest_type,
                            "ontology",
                            "annotated",
                            "raw",
                        )
                        if available_types.get(candidate)
                    ),
                    "raw",
                )

                if normalized_regest_type is not None and result_type != normalized_regest_type:
                    continue

                results.append(
                    {
                        "id": regest_id,
                        "type": result_type,
                        "score": item.get("score"),
                    }
                )

            return {
                "success": True,
                "page": page,
                "page_size": page_size,
                "total": total,
                "has_next": page * page_size < total,
                "results": results,
            }

        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Error fetching fulltext regests for query %s: %s", query, exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/get/fulltextontology/{query}")
    async def get_fulltext_ontology(
        query: str,
        http_request: Request,
        page: int = 1,
        page_size: int = 50,
        known_total: Optional[int] = None,
        header_annotation_labels: list[str] = Query(default=[]),
        subentry_annotation_labels: list[str] = Query(default=[]),
        specific_header_labels: list[str] = Query(default=[]),
        specific_header_values: list[str] = Query(default=[]),
        specific_subentry_labels: list[str] = Query(default=[]),
        specific_subentry_values: list[str] = Query(default=[]),
        scoring_option: Literal["constant", "Bm_25"] = "constant",
        branch: str = branch_storage.MAIN_BRANCH,
    ):
        """Search T-box and A-box ontology content by full-text query."""
        try:
            logger.info(
                "Fetching fulltext ontology for query=%s page=%s page_size=%s scoring_option=%s branch=%s",
                query,
                page,
                page_size,
                known_total,
                scoring_option,
                branch,
            )

            parsed_query = regest_search_parser.parse_regest_search_query(query)
            branch_context = await branch_storage.resolve_branch_context(branch)
            if len(specific_header_labels) != len(specific_header_values) or len(
                specific_subentry_labels
            ) != len(specific_subentry_values):
                raise HTTPException(
                    status_code=400,
                    detail="Specific annotation labels and values must have matching lengths.",
                )
            has_specific_annotation_filters = bool(
                specific_header_labels or specific_subentry_labels
            )
            if has_specific_annotation_filters:
                data, total = await branch_storage.get_regests_with_specific_annotations(
                    branch_context,
                    parsed_query,
                    header_annotation_labels + specific_header_labels,
                    [""] * len(header_annotation_labels) + specific_header_values,
                    subentry_annotation_labels + specific_subentry_labels,
                    [""] * len(subentry_annotation_labels) + specific_subentry_values,
                    page,
                    page_size,
                    scoring_option,
                )
            elif header_annotation_labels or subentry_annotation_labels:
                data, total = await branch_storage.get_ontologies_with_annotations(
                    branch_context,
                    parsed_query,
                    header_annotation_labels,
                    subentry_annotation_labels,
                    page,
                    page_size,
                    scoring_option,
                )
            else:
                if page > 1 and known_total is not None and known_total >= 0:
                    total = known_total
                else:
                    total = await branch_storage.count_ontology_by_fulltext(
                        branch_context, parsed_query,
                    )
                if total is None:
                    raise RuntimeError(
                        "Ontology fulltext count could not be retrieved."
                    )

                data = await branch_storage.get_ontology_by_fulltext(
                    branch_context,
                    parsed_query,
                    page,
                    page_size,
                    scoring_option,
                )
                if data is None:
                    if (page - 1) * page_size < total:
                        raise RuntimeError(
                            "Ontology fulltext results could not be retrieved."
                        )
                    data = []

            results = [
                {
                    "id": str(item["regest_id"]),
                    "type": "ontology",
                    "score": item.get("score"),
                }
                for item in data
            ]

            return {
                "success": True,
                "page": page,
                "page_size": page_size,
                "total": total,
                "has_next": page * page_size < total,
                "results": results,
            }

        except HTTPException:
            raise
        except Exception as exc:
            logger.error(
                "Error fetching fulltext ontology for query %s: %s", query, exc
            )
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/regest/{regest_id}")
    @router.get("/api/regest/{regest_id}/{version}")
    @router.get("/api/regest/{regest_id}/{ontology_version}/{annotation_version}")
    async def get_single_regest(
        regest_id: str,
        http_request: Request,
        version: Optional[str] = None,
        ontology_version: Optional[str] = None,
        annotation_version: Optional[str] = None,
        regest_type: Optional[str] = None,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """
        Get a single regest with optional version specification.
        If no version is provided, returns the latest version.
        """
        try:
            logger.info(
                "Fetching regest %s with version %s / ontology %s / annotation %s",
                regest_id,
                version,
                ontology_version,
                annotation_version,
            )
            raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
            if not raw_regest:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(http_request, "regest.not_found", regest_id=regest_id),
                )

            branch_context = await branch_storage.resolve_branch_context(branch)
            annotations = await branch_storage.get_annotated_regests_by_regest_id(
                branch_context, regest_id
            )

            full_text_parts = [raw_regest.header]
            if raw_regest.subentries:
                for subentry_text in raw_regest.subentries:
                    full_text_parts.append(subentry_text)
            full_text = "\n".join(full_text_parts)

            wants_ontology_version = bool(
                (version and regest_type == "ontology") or ontology_version
            )

            if not annotations and not wants_ontology_version:  # return raw
                regesta_data = {
                    "full_text": full_text,
                    "header": {"text": raw_regest.header, "entities": []},
                    "subentries": {},
                }

                for i, subentry_text in enumerate(raw_regest.subentries):
                    regesta_data["subentries"][i + 1] = {
                        "text": subentry_text,
                        "entities": [],
                    }

                return {"success": True, "type": "raw", "data": regesta_data}

            if ontology_version and annotation_version:
                selected_annotation = next(
                    (ann for ann in annotations if ann.version == annotation_version),
                    None,
                )
                if not selected_annotation:
                    logger.info("Annotation version %s not found", annotation_version)
                    raise HTTPException(
                        status_code=404,
                        detail=_tr(
                            http_request,
                            "regest.annotation_version_not_found",
                            version=annotation_version,
                            regest_id=regest_id,
                        ),
                    )

                ont_list = await branch_storage.get_ontology_by_regest_id(
                    branch_context, regest_id
                )
                selected_ontology = next(
                    (ont for ont in ont_list if ont.version == ontology_version), None
                )
                if not selected_ontology:
                    logger.info("Ontology version %s not found", ontology_version)
                    raise HTTPException(
                        status_code=404,
                        detail=_tr(
                            http_request,
                            "regest.ontology_version_not_found",
                            version=ontology_version,
                            regest_id=regest_id,
                        ),
                    )

            elif version and regest_type == "annotated":
                selected_annotation = next(
                    (ann for ann in annotations if ann.version == version), None
                )
                if not selected_annotation:
                    raise HTTPException(
                        status_code=404,
                        detail=_tr(
                            http_request,
                            "regest.version_not_found",
                            version=version,
                            regest_id=regest_id,
                        ),
                    )
                selected_ontology = None

            elif version and regest_type == "ontology":
                ont_list = await branch_storage.get_ontology_by_regest_id(
                    branch_context, regest_id
                )
                selected_ontology = next(
                    (ont for ont in ont_list if ont.version == version), None
                )
                if not selected_ontology:
                    raise HTTPException(
                        status_code=404,
                        detail=_tr(
                            http_request,
                            "regest.ontology_version_not_found",
                            version=version,
                            regest_id=regest_id,
                        ),
                    )

                selected_annotation = None
                for ann in annotations:
                    if ann.ontology and ann.ontology.ontology_collection_id == str(
                        selected_ontology.mongo_id
                    ):
                        selected_annotation = ann
                        break

                if not selected_annotation:
                    selected_annotation = next(
                        (ann for ann in annotations if ann.version == version),
                        annotations[-1] if annotations else None,
                    )
                    if selected_annotation:
                        logger.warning(
                            "No annotation linked to ontology %s for regest %s; "
                            "falling back to annotation version %s.",
                            version,
                            regest_id,
                            selected_annotation.version,
                        )
                    else:
                        logger.info(
                            "No annotation linked to ontology %s for regest %s; "
                            "returning ontology with empty annotation entities.",
                            version,
                            regest_id,
                        )

            else:
                # Get latest version by default
                selected_annotation = annotations[-1]
                selected_ontology = None

            regesta_data = {
                "full_text": full_text,
                "header": {
                    "text": raw_regest.header,
                    "entities": selected_annotation.header_entities
                    if selected_annotation
                    else [],
                },
                "subentries": {},
                "generation_placeholder": is_generation_placeholder_entry(
                    selected_annotation
                ),
            }

            if selected_annotation:
                regesta_data["annotation_guideline_delta"] = {
                    "version": selected_annotation.version,
                    "changes_summary": _tr(
                        http_request,
                        "regest.annotation_version_label",
                        version=selected_annotation.version,
                    ),
                }

            # Normalize to 1-based indices for API payload keyed as "1..n"
            normalized_subentry_entities = _normalize_subentry_entities(
                selected_annotation.subentry_entities if selected_annotation else [],
                target_base=1,
                total_subentries=len(raw_regest.subentries),
            )

            # Group subentry entities by index
            entities_by_subentry = {}
            for entity in normalized_subentry_entities:
                idx = entity.get("subentry_index", 0)
                if idx not in entities_by_subentry:
                    entities_by_subentry[idx] = []
                entity_payload = dict(entity)
                entity_payload.pop("subentry_index", None)
                entities_by_subentry[idx].append(entity_payload)

            for i, subentry_text in enumerate(raw_regest.subentries):
                regesta_data["subentries"][i + 1] = {
                    "text": subentry_text,
                    "entities": entities_by_subentry.get(i + 1, []),
                }

            entry_type = "annotated"

            # Check for linked ontology
            if (
                not selected_ontology
                and selected_annotation
                and selected_annotation.ontology
                and selected_annotation.ontology.ontology_collection_id
            ):
                logger.info("Ontology found for regest: %s", regest_id)
                selected_ontology = await branch_storage.get_ontology_by_mongo_id(
                    branch_context, selected_annotation.ontology.ontology_collection_id
                )

            if selected_ontology:
                regesta_data["ontology"] = {
                    "explanation": selected_ontology.explanation,
                    "tbox": str(selected_ontology.tbox),
                    "abox": str(selected_ontology.abox),
                    "version": selected_ontology.version,
                    "generation_placeholder": is_generation_placeholder_entry(
                        selected_ontology
                    ),
                }
                entry_type = "ontology"

            return {"success": True, "type": entry_type, "data": regesta_data}

        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Error fetching regest %s: %s", regest_id, exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/regests/random")
    @router.get("/api/regest/random")
    async def get_random_regest(
        http_request: Request,
        seed: Optional[int] = None,
        current_user=Depends(get_current_user),
    ):
        """Pick a random regest id from the full RG_raw collection and return raw payload."""
        try:
            raw_collection = await get_collection(db_name, raw_collection_name)
            if raw_collection is None:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "regest.raw_collection_unavailable"),
                )

            total_regests = await raw_collection.count_documents({})
            if total_regests <= 0:
                raise HTTPException(
                    status_code=404, detail=_tr(http_request, "regest.none_available")
                )

            if seed is None:
                seed = random.SystemRandom().randrange(0, 2**31 - 1)

            random_index = seed % total_regests
            cursor = (
                raw_collection.find({}, {"id": 1, "_id": 0})
                .sort("id", 1)
                .skip(random_index)
                .limit(1)
            )
            docs = await cursor.to_list(length=1)
            if not docs:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(http_request, "regest.could_not_select_random"),
                )

            regest_id = docs[0]["id"]
            raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
            if not raw_regest:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(http_request, "regest.not_found", regest_id=regest_id),
                )

            full_text_parts = [raw_regest.header]
            if raw_regest.subentries:
                for subentry_text in raw_regest.subentries:
                    full_text_parts.append(subentry_text)
            full_text = "\n".join(full_text_parts)

            regesta_data = {
                "full_text": full_text,
                "header": {"text": raw_regest.header, "entities": []},
                "subentries": {},
            }

            for i, subentry_text in enumerate(raw_regest.subentries):
                regesta_data["subentries"][i + 1] = {
                    "text": subentry_text,
                    "entities": [],
                }

            return {
                "success": True,
                "id": regest_id,
                "ordinal_index": random_index + 1,
                "total_regests": total_regests,
                "seed": seed,
                "type": "raw",
                "data": regesta_data,
            }

        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Error selecting random regest: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/regests/metadata")
    async def get_regests_metadata(
        http_request: Request,
        page: int = 1,
        page_size: int = 50,
        regest_type: Optional[str] = None,  # 'raw', 'annotated', 'ontology'
        regest_id: Optional[str] = None,
        sort_by: Optional[str] = None,  # 'created_at'
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """Get paginated metadata for regests."""
        try:
            result = {
                "items": [],
                "total": 0,
                "page": page,
                "page_size": page_size,
                "has_next": False,
            }

            offset = (page - 1) * page_size
            branch_context = await branch_storage.resolve_branch_context(branch)
            branch_annotation_collection_name = branch_context.annotation_collection
            branch_ontology_collection_name = branch_context.ontology_collection

            raw_collection = await get_collection(db_name, raw_collection_name)
            ann_collection = await get_collection(
                db_name, branch_annotation_collection_name
            )
            ont_collection = await get_collection(
                db_name, branch_ontology_collection_name
            )

            if regest_type in (None, "all"):
                raw_match = {"id": regest_id} if regest_id else None
                raw_pipeline = [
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
                    {"$project": {"_id": 0, "id": 1}},
                ]

                raw_cursor = await raw_collection.aggregate(raw_pipeline)
                raw_items = [
                    {"id": doc["id"], "type": "raw", "version": None}
                    for doc in await raw_cursor.to_list(length=None)
                ]

                annotated_match: dict[str, Any] = {
                    "ontology.ontology_collection_id": {"$exists": False}
                }
                if regest_id:
                    annotated_match["regest_id"] = regest_id

                annotation_pipeline = [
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
                if sort_by == "created_at":
                    annotation_pipeline.append({"$sort": {"created_at": -1}})
                elif sort_by == "version":
                    annotation_pipeline.append({"$sort": {"regest_id": 1, "version": -1}})
                else:
                    annotation_pipeline.append({"$sort": {"regest_id": 1, "version": -1}})
                annotation_docs = await ann_collection.aggregate(annotation_pipeline)
                annotated_items = [
                    {
                        "id": doc["regest_id"],
                        "type": "annotated",
                        "version": doc["version"],
                        "generation_placeholder": bool(doc.get("generation_placeholder")),
                    }
                    for doc in await annotation_docs.to_list(length=None)
                ]

                ontology_match = {"regest_id": regest_id} if regest_id else None
                ontology_pipeline = [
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

                if sort_by == "created_at":
                    ontology_pipeline.append({"$sort": {"created_at": -1}})
                elif sort_by == "version":
                    ontology_pipeline.append({"$sort": {"regest_id": 1, "version": -1}})
                else:
                    ontology_pipeline.append({"$sort": {"regest_id": 1, "version": -1}})
                ontology_docs = await ont_collection.aggregate(ontology_pipeline)
                ontology_items = [
                    {
                        "id": doc["regest_id"],
                        "type": "ontology",
                        "version": doc["version"],
                        "linked_annotations": doc.get("linked_annotations", []),
                        "generation_placeholder": bool(doc.get("generation_placeholder")),
                    }
                    for doc in await ontology_docs.to_list(length=None)
                ]

                combined_items = [*raw_items, *annotated_items, *ontology_items]
                combined_items.sort(
                    key=lambda item: (
                        item["id"],
                        item.get("version") or "",
                    ),
                    reverse=sort_by == "version",
                )
                result["total"] = len(combined_items)
                result["has_next"] = offset + len(combined_items[offset: offset + page_size]) < result["total"]
                page_items = combined_items[offset: offset + page_size]
                result["items"] = page_items

            elif regest_type == "raw":
                raw_match = {"id": regest_id} if regest_id else None
                pipeline = [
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
                    {"$project": {"_id": 0, "id": 1}},
                    {"$skip": offset},
                    {"$limit": page_size},
                ]

                cursor = await raw_collection.aggregate(pipeline)
                page_raw = await cursor.to_list(length=page_size)
                page_ids = [doc["id"] for doc in page_raw]

                count_cursor = await raw_collection.aggregate(
                    [
                        *([{"$match": raw_match}] if raw_match else []),
                        {
                            "$lookup": {
                                "from": branch_annotation_collection_name,
                                "let": {"rid": "$id"},
                                "pipeline": [
                                    {
                                        "$match": {
                                            "$expr": {"$eq": ["$regest_id", "$$rid"]}
                                        }
                                    },
                                    {"$limit": 1},
                                ],
                                "as": "anns",
                            }
                        },
                        {"$match": {"anns": {"$size": 0}}},
                        {"$count": "cnt"},
                    ]
                )
                total_raw = await count_cursor.to_list(length=None)
                result["total"] = total_raw[0]["cnt"] if total_raw else 0
                result["has_next"] = offset + len(page_ids) < result["total"]

                for rid in page_ids:
                    result["items"].append({"id": rid, "type": "raw", "version": None})

            elif regest_type == "annotated":
                annotated_match: dict[str, Any] = {
                    "ontology.ontology_collection_id": {"$exists": False}
                }
                if regest_id:
                    annotated_match["regest_id"] = regest_id

                pipeline = [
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

                if sort_by == "created_at":
                    pipeline.append({"$sort": {"created_at": -1}})
                elif sort_by == "version":
                    pipeline.append({"$sort": {"regest_id": 1, "version": -1}})
                else:
                    pipeline.append({"$sort": {"regest_id": 1, "version": -1}})

                pipeline.extend([{"$skip": offset}, {"$limit": page_size}])

                cursor = await ann_collection.aggregate(pipeline)
                page_docs = await cursor.to_list(length=page_size)

                if regest_id:
                    result["total"] = await ann_collection.count_documents(
                        annotated_match
                    )
                else:
                    count_pipeline = [
                        {"$match": annotated_match},
                        {"$group": {"_id": "$regest_id"}},
                    ]

                    count_cursor = await ann_collection.aggregate(count_pipeline)
                    total_docs = await count_cursor.to_list(length=None)
                    result["total"] = len(total_docs)
                result["has_next"] = offset + len(page_docs) < result["total"]

                for doc in page_docs:
                    result["items"].append(
                        {
                            "id": doc["regest_id"],
                            "type": "annotated",
                            "version": doc["version"],
                            "generation_placeholder": bool(
                                doc.get("generation_placeholder")
                            ),
                        }
                    )

            else:
                ontology_match = {"regest_id": regest_id} if regest_id else None
                pipeline = [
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

                if sort_by == "created_at":
                    pipeline.append({"$sort": {"created_at": -1}})
                elif sort_by == "version":
                    pipeline.append({"$sort": {"regest_id": 1, "version": -1}})
                else:
                    pipeline.append({"$sort": {"regest_id": 1, "version": -1}})

                pipeline.extend([{"$skip": offset}, {"$limit": page_size}])

                cursor = await ont_collection.aggregate(pipeline)
                page_docs = await cursor.to_list(length=page_size)

                total_count = await ont_collection.count_documents(ontology_match or {})
                result["total"] = total_count
                result["has_next"] = offset + len(page_docs) < result["total"]

                for doc in page_docs:
                    result["items"].append(
                        {
                            "id": doc["regest_id"],
                            "type": "ontology",
                            "version": doc["version"],
                            "linked_annotations": doc.get("linked_annotations", []),
                            "generation_placeholder": bool(
                                doc.get("generation_placeholder")
                            ),
                        }
                    )

            return result

        except Exception as exc:
            logger.error("Error fetching regests metadata: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/regests/neighbors/{regest_id}")
    async def get_regest_neighbors(
        regest_id: str,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Return previous/next regest ids based on the global RG_raw id ordering."""
        try:
            raw_collection = await get_collection(db_name, raw_collection_name)
            if raw_collection is None:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "regest.raw_collection_unavailable"),
                )

            exists = await raw_collection.find_one({"id": regest_id}, {"_id": 1})
            if not exists:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(http_request, "regest.not_found", regest_id=regest_id),
                )

            previous_docs = (
                await raw_collection.find(
                    {"id": {"$lt": regest_id}}, {"id": 1, "_id": 0}
                )
                .sort("id", -1)
                .limit(1)
                .to_list(length=1)
            )
            next_docs = (
                await raw_collection.find(
                    {"id": {"$gt": regest_id}}, {"id": 1, "_id": 0}
                )
                .sort("id", 1)
                .limit(1)
                .to_list(length=1)
            )

            return {
                "success": True,
                "id": regest_id,
                "previous_id": previous_docs[0]["id"] if previous_docs else None,
                "next_id": next_docs[0]["id"] if next_docs else None,
            }

        except HTTPException:
            raise
        except Exception as exc:
            logger.error(
                "Error fetching global neighbors for regest %s: %s", regest_id, exc
            )
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/regests/export")
    async def export_regests_json(
        request: RegestsExportRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        try:
            regest_ids = request.regest_ids
            branch_context = await branch_storage.resolve_branch_context(request.branch)

            raw_collection = await get_collection(db_name, raw_collection_name)
            ann_collection = await get_collection(
                db_name, branch_context.annotation_collection
            )
            ont_collection = await get_collection(
                db_name, branch_context.ontology_collection
            )
            if (
                raw_collection is None
                or ann_collection is None
                or ont_collection is None
            ):
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "regest.collections_unavailable"),
                )

            raw_docs = await raw_collection.find({"id": {"$in": regest_ids}}).to_list(
                length=None
            )
            annotation_docs = await ann_collection.find(
                {"regest_id": {"$in": regest_ids}}
            ).to_list(length=None)
            ontology_docs = await ont_collection.find(
                {"regest_id": {"$in": regest_ids}}
            ).to_list(length=None)

            raw_by_id: dict[str, dict[str, Any]] = {}
            for doc in _dedupe_docs_by_id(raw_docs):
                regest_id = str(doc.get("id", "")).strip()
                if not regest_id:
                    continue
                raw_by_id[regest_id] = _serialize_bson_value(doc)

            annotations_by_id: dict[str, list[dict[str, Any]]] = {}
            for doc in _dedupe_docs_by_id(annotation_docs):
                regest_id = str(doc.get("regest_id", "")).strip()
                if not regest_id:
                    continue
                annotations_by_id.setdefault(regest_id, []).append(
                    _serialize_bson_value(doc)
                )

            ontologies_by_id: dict[str, list[dict[str, Any]]] = {}
            for doc in _dedupe_docs_by_id(ontology_docs):
                regest_id = str(doc.get("regest_id", "")).strip()
                if not regest_id:
                    continue
                ontologies_by_id.setdefault(regest_id, []).append(
                    _serialize_bson_value(doc)
                )

            items: list[dict[str, Any]] = []
            missing_regest_ids: list[str] = []
            for regest_id in regest_ids:
                raw_doc = raw_by_id.get(regest_id)
                annotation_items = annotations_by_id.get(regest_id, [])
                ontology_items = ontologies_by_id.get(regest_id, [])
                if raw_doc is None and not annotation_items and not ontology_items:
                    missing_regest_ids.append(regest_id)

                items.append(
                    {
                        "regest_id": regest_id,
                        "raw": raw_doc,
                        "annotations": annotation_items,
                        "ontologies": ontology_items,
                    }
                )

            found_count = len(regest_ids) - len(missing_regest_ids)
            return {
                "success": True,
                "requested_count": len(regest_ids),
                "found_count": found_count,
                "missing_regest_ids": missing_regest_ids,
                "items": items,
            }
        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Error exporting regests JSON: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    return router
