from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, Request

from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI import ontologies

from ..annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
)
from .. import branch_storage
from ..branch_storage import BranchContext
from ..generation_placeholders import generation_placeholder_fields
from ..i18n import tr as _tr

logger = logging.getLogger(__name__)


async def safe_delete_ontology_entry(
    ontology_id: Any, branch_context: BranchContext | None = None
) -> None:
    if not ontology_id:
        return
    if branch_context is None:
        branch_context = await branch_storage.resolve_branch_context("main")
    try:
        await branch_storage.delete_ontology(branch_context, ontology_id)
    except Exception:
        logger.debug(
            "Could not delete ontology entry '%s' during cleanup.", ontology_id
        )


async def validate_regest_and_optional_annotation(
    *,
    branch_context: BranchContext,
    regest_id: str,
    annotation_version: str,
    include_annotations: bool,
    http_request: Request,
    normalize_annotation_indices: bool = False,
) -> Any | None:
    raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
    if not raw_regest:
        raise HTTPException(
            status_code=404,
            detail=_tr(http_request, "ontology.regest_not_found", regest_id=regest_id),
        )

    annotation = None
    if include_annotations:
        if not annotation_version:
            raise HTTPException(
                status_code=400,
                detail=_tr(http_request, "ontology.annotation_version_required"),
            )

        annotation = await branch_storage.get_annotated_regest_by_id_and_version(
            branch_context,
            regest_id,
            annotation_version,
        )
        if not annotation:
            raise HTTPException(
                status_code=404,
                detail=_tr(
                    http_request,
                    "ontology.annotation_not_found",
                    regest_id=regest_id,
                    version=annotation_version,
                ),
            )

        if normalize_annotation_indices:
            normalized_subentry_entities = _normalize_subentry_entities(
                annotation.subentry_entities,
                target_base=0,
                total_subentries=len(raw_regest.subentries),
            )
            normalize_success = await branch_storage.update_annotated_regest(
                branch_context,
                regest_id,
                annotation_version,
                {"subentry_entities": normalized_subentry_entities},
            )
            if not normalize_success:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(
                        http_request,
                        "ontology.failed_normalize_annotation_indices",
                        regest_id=regest_id,
                        version=annotation_version,
                    ),
                )

    return annotation


async def ensure_ontology_absent(
    *,
    branch_context: BranchContext,
    regest_id: str,
    version: str,
    http_request: Request,
    conflict_message_key: str,
) -> None:
    existing = await branch_storage.get_ontology_by_id_and_version(
        branch_context, regest_id, version
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=_tr(
                http_request,
                conflict_message_key,
                regest_id=regest_id,
                version=version,
            ),
        )


async def create_placeholder_ontology(
    *,
    branch_context: BranchContext,
    regest_id: str,
    version: str,
    user_id: str,
    ontology_name: str,
    dependency: dict[str, str] | None = None,
    http_request: Request,
) -> Any:
    placeholder_data = ontologies.OntologyCreate(
        regest_id=regest_id,
        ontology_name=ontology_name,
        explanation="",
        tbox="",
        abox="",
        creator_id=user_id,
        version=version,
        annotations=[],
        dependency=dependency,
        **generation_placeholder_fields(),
    )
    placeholder_id = await branch_storage.add_ontology(branch_context, placeholder_data)
    if not placeholder_id:
        raise RuntimeError(
            _tr(http_request, "ontology.failed_create_placeholder_entry")
        )
    return placeholder_id
