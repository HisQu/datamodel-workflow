from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any, NotRequired, TypedDict

from fastapi import APIRouter, Depends, HTTPException, Request
from ..http_transport.project_access import (
    ProjectAuthorizer,
    project_permission_dependency,
)
from ..projects.permissions import Permission
from .regest_responses import (
    RegestResponse,
    RandomRegestResponse,
    RegestsMetadataResponse,
    RegestNeighborsResponse,
    RegestsExportResponse,
)
from pydantic import BaseModel, field_validator

from ..runtime import records
from ..record_views import AnnotationRecord, OntologyRecord, RawRecord
from datamodel_workflow.http_transport.errors import domain_errors, map_record_error

from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..annotation.entity_normalization import (
    normalize_subentry_entities as _normalize_subentry_entities,
)
from ..http_transport.auth_dependencies import get_authorized_user, get_current_user
from ..generation_placeholders import (
    is_generation_placeholder_entry,
)
from ..i18n import t as _t
from ..i18n import tr as _tr

logger = logging.getLogger(__name__)

MAX_EXPORT_REGEST_IDS = 2000


class RegestTextSegment(TypedDict):
    text: str
    entities: list[dict[str, object]]


class RegestData(TypedDict):
    full_text: str
    header: RegestTextSegment
    subentries: dict[int, RegestTextSegment]
    generation_placeholder: NotRequired[bool]
    annotation_guideline_delta: NotRequired[dict[str, str]]
    ontology: NotRequired[dict[str, object]]


class RegestsMetadata(TypedDict):
    items: list[dict[str, object]]
    total: int
    page: int
    page_size: int
    has_next: bool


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


def _raw_regest_data(raw_regest: RawRecord) -> RegestData:
    return {
        "full_text": "\n".join([raw_regest.header, *raw_regest.subentries]),
        "header": {"text": raw_regest.header, "entities": []},
        "subentries": {
            index: {"text": text, "entities": []}
            for index, text in enumerate(raw_regest.subentries, start=1)
        },
    }


def _annotated_regest_data(
    raw_regest: RawRecord,
    selected_annotation: AnnotationRecord | None,
    http_request: Request,
) -> RegestData:
    regesta_data = _raw_regest_data(raw_regest)
    regesta_data["header"]["entities"] = (
        list(selected_annotation.header_entities) if selected_annotation else []
    )
    regesta_data["generation_placeholder"] = is_generation_placeholder_entry(
        selected_annotation
    )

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
    )

    # Group subentry entities by index
    entities_by_subentry: dict[object, list[dict[str, object]]] = {}
    for entity in normalized_subentry_entities:
        idx = entity.get("subentry_index", 0)
        if idx not in entities_by_subentry:
            entities_by_subentry[idx] = []
        entity_payload = dict(entity)
        entity_payload.pop("subentry_index", None)
        entities_by_subentry[idx].append(entity_payload)

    for index, segment in regesta_data["subentries"].items():
        segment["entities"] = entities_by_subentry.get(index, [])

    return regesta_data


def _annotation_for_ontology(
    annotations: Sequence[AnnotationRecord],
    ontology: OntologyRecord,
    regest_id: str,
) -> AnnotationRecord | None:
    annotation: AnnotationRecord | None = None
    for ann in annotations:
        if ann.ontology and ann.ontology.ontology_collection_id == str(
            ontology.mongo_id
        ):
            annotation = ann
            break

    if not annotation:
        annotation = next(
            (ann for ann in annotations if ann.version == ontology.version),
            annotations[-1] if annotations else None,
        )
        if annotation:
            logger.warning(
                "No annotation linked to ontology %s for regest %s; "
                "falling back to annotation version %s.",
                ontology.version,
                regest_id,
                annotation.version,
            )
        else:
            logger.info(
                "No annotation linked to ontology %s for regest %s; "
                "returning ontology with empty annotation entities.",
                ontology.version,
                regest_id,
            )
    return annotation


async def _select_regest_versions(
    annotations: Sequence[AnnotationRecord],
    branch_context: branch_storage.BranchContext,
    regest_id: str,
    http_request: Request,
    *,
    version: str | None,
    ontology_version: str | None,
    annotation_version: str | None,
    regest_type: str | None,
) -> tuple[AnnotationRecord | None, OntologyRecord | None]:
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

        selected_annotation = _annotation_for_ontology(
            annotations, selected_ontology, regest_id
        )

    else:
        # Get latest version by default
        selected_annotation = annotations[-1]
        selected_ontology = None

    return selected_annotation, selected_ontology


def create_regests_router(
    *,
    authorize: ProjectAuthorizer | None = None,
    db_name: str,
    raw_collection_name: str,
    annotated_collection_name: str,
    ontology_collection_name: str,
) -> APIRouter:
    router = APIRouter(
        dependencies=[
            Depends(project_permission_dependency(Permission.CORPUS_READ, authorize))
        ]
    )

    @router.get(
        "/api/regest/{regest_id}",
        response_model=RegestResponse,
        response_model_exclude_unset=True,
    )
    @router.get(
        "/api/regest/{regest_id}/{version}",
        response_model=RegestResponse,
        response_model_exclude_unset=True,
    )
    @router.get(
        "/api/regest/{regest_id}/{ontology_version}/{annotation_version}",
        response_model=RegestResponse,
        response_model_exclude_unset=True,
    )
    async def get_single_regest(
        regest_id: str,
        http_request: Request,
        version: str | None = None,
        ontology_version: str | None = None,
        annotation_version: str | None = None,
        regest_type: str | None = None,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> RegestResponse:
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
            raw_regest = await records.read_raw(regest_id)
            if not raw_regest:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(http_request, "regest.not_found", regest_id=regest_id),
                )

            branch_context = await branch_storage.resolve_branch_context(branch)
            annotations = await branch_storage.get_annotated_regests_by_regest_id(
                branch_context, regest_id
            )

            wants_ontology_version = bool(
                (version and regest_type == "ontology") or ontology_version
            )

            if not annotations and not wants_ontology_version:  # return raw
                return RegestResponse.model_validate(
                    {
                        "success": True,
                        "type": "raw",
                        "data": _raw_regest_data(raw_regest),
                    }
                )

            selected_annotation, selected_ontology = await _select_regest_versions(
                annotations,
                branch_context,
                regest_id,
                http_request,
                version=version,
                ontology_version=ontology_version,
                annotation_version=annotation_version,
                regest_type=regest_type,
            )

            regesta_data = _annotated_regest_data(
                raw_regest, selected_annotation, http_request
            )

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

            return RegestResponse.model_validate(
                {"success": True, "type": entry_type, "data": regesta_data}
            )

        except HTTPException:
            raise
        except Exception:
            with domain_errors(map_record_error):
                raise

    @router.get(
        "/api/regests/random",
        response_model=RandomRegestResponse,
        response_model_exclude_unset=True,
    )
    async def get_random_regest(
        http_request: Request,
        seed: int | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> RandomRegestResponse:
        """Pick a random regest id from the full RG_raw collection and return raw payload."""
        try:
            (
                regest_id,
                raw_regest,
                ordinal_index,
                total_regests,
                seed,
            ) = await records.random_record(db_name, raw_collection_name, seed)

            return RandomRegestResponse.model_validate(
                {
                    "success": True,
                    "id": regest_id,
                    "ordinal_index": ordinal_index,
                    "total_regests": total_regests,
                    "seed": seed,
                    "type": "raw",
                    "data": _raw_regest_data(raw_regest),
                }
            )

        except HTTPException:
            raise
        except Exception:
            with domain_errors(map_record_error):
                raise

    @router.get(
        "/api/regests/metadata",
        response_model=RegestsMetadataResponse,
        response_model_exclude_unset=True,
    )
    async def get_regests_metadata(
        http_request: Request,
        page: int = 1,
        page_size: int = 50,
        regest_type: str | None = None,  # 'raw', 'annotated', 'ontology'
        regest_id: str | None = None,
        sort_by: str | None = None,  # 'created_at'
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> RegestsMetadataResponse:
        """Get paginated metadata for regests."""
        try:
            result: RegestsMetadata = {
                "items": [],
                "total": 0,
                "page": page,
                "page_size": page_size,
                "has_next": False,
            }

            offset = (page - 1) * page_size
            branch_context = await branch_storage.resolve_branch_context(branch)
            result["items"], result["total"] = await records.metadata_page(
                db_name,
                raw_collection_name,
                branch_context,
                regest_type=regest_type,
                regest_id=regest_id,
                sort_by=sort_by,
                offset=offset,
                page_size=page_size,
            )
            result["has_next"] = offset + len(result["items"]) < result["total"]

            return RegestsMetadataResponse.model_validate(result)

        except Exception:
            with domain_errors(map_record_error):
                raise

    @router.get(
        "/api/regests/neighbors/{regest_id}",
        response_model=RegestNeighborsResponse,
        response_model_exclude_unset=True,
    )
    async def get_regest_neighbors(
        regest_id: str,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> RegestNeighborsResponse:
        """Return previous/next regest ids based on the global RG_raw id ordering."""
        try:
            previous_id, next_id = await records.neighbors(
                db_name, raw_collection_name, regest_id
            )

            return RegestNeighborsResponse.model_validate(
                {
                    "success": True,
                    "id": regest_id,
                    "previous_id": previous_id,
                    "next_id": next_id,
                }
            )

        except HTTPException:
            raise
        except Exception:
            with domain_errors(map_record_error):
                raise

    @router.post(
        "/api/regests/export",
        response_model=RegestsExportResponse,
        response_model_exclude_unset=True,
    )
    async def export_regests_json(
        request: RegestsExportRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> RegestsExportResponse:
        try:
            regest_ids = request.regest_ids
            branch_context = await branch_storage.resolve_branch_context(request.branch)

            items, missing_regest_ids = await records.export_documents(
                db_name, raw_collection_name, branch_context, regest_ids
            )

            found_count = len(regest_ids) - len(missing_regest_ids)
            return RegestsExportResponse.model_validate(
                {
                    "success": True,
                    "requested_count": len(regest_ids),
                    "found_count": found_count,
                    "missing_regest_ids": missing_regest_ids,
                    "items": items,
                }
            )
        except HTTPException:
            raise
        except Exception:
            with domain_errors(map_record_error):
                raise

    return router
