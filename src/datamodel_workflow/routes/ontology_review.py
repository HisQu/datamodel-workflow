"""Retained historical ontology review routes."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from MongoDBAPI.annotated import get_collection

from .. import branch_storage
from datamodel_workflow.core.errors import InvalidRequest
from MongoDBAPI.ontologies import OntologyCreate
from ..api_models import (
    OntologyAcceptRequest,
    OntologyRejectRequest,
    OntologyReviewRequest,
    OntologyReviewResponse,
)
from ..auth import get_authorized_user, get_authorized_root_user
from ..generation_placeholders import clear_generation_placeholder_fields
from ..ontology_contracts import (
    OntologyGeneratedData,
)
from ..ontology_payloads import build_generated_data_from_entry
from ..i18n import tr as _tr
from .annotation_responses import SuccessMessageResponse
from datamodel_workflow.http_errors import domain_errors


DB_NAME = branch_storage.DB_NAME

logger = logging.getLogger(__name__)


def _load_prompts_from_debug_output(regest_id: str, version: str) -> dict[str, str]:
    debug_path = os.path.join(
        "debug_output",
        f"debug_ontology_{regest_id}_v{version}.json",
    )
    if not os.path.exists(debug_path):
        return {}
    try:
        with open(debug_path, encoding="utf-8") as debug_file:
            payload = json.load(debug_file)
        if not isinstance(payload, dict):
            return {}
        prompts = payload.get("prompts")
        if isinstance(prompts, dict):
            return {
                "system": str(prompts.get("system") or ""),
                "user": str(prompts.get("user") or ""),
            }
    except (OSError, UnicodeError, json.JSONDecodeError):
        logger.warning("Could not read prompts from debug output '%s'.", debug_path)
    return {}


def build_generated_data_from_ontology_entry(
    ontology_entry: Any,
) -> OntologyGeneratedData:
    generated_payload = build_generated_data_from_entry(ontology_entry)
    if generated_payload.prompts.system or generated_payload.prompts.user:
        return generated_payload

    regest_id = getattr(ontology_entry, "regest_id", "")
    version = getattr(ontology_entry, "version", "")
    if regest_id and version:
        return build_generated_data_from_entry(
            ontology_entry,
            fallback_prompts=_load_prompts_from_debug_output(regest_id, version),
        )
    return generated_payload


async def _reject_ontology_impl(
    request: OntologyRejectRequest,
    http_request: Request,
) -> SuccessMessageResponse:
    branch_context = await branch_storage.resolve_branch_context(request.branch)
    # Get ontology to find its mongo_id
    ontology = await branch_storage.get_ontology_by_id_and_version(
        branch_context, request.regest_id, request.version
    )

    if not ontology:
        raise HTTPException(
            status_code=404,
            detail=_tr(
                http_request,
                "ontology.not_found_for_version",
                regest_id=request.regest_id,
                version=request.version,
            ),
        )

    # find and sever links to annotations
    ann_collection = await get_collection(DB_NAME, branch_context.annotation_collection)
    linked_annotations = await ann_collection.find(
        {"ontology.ontology_collection_id": str(ontology.mongo_id)}
    ).to_list(length=None)

    # Remove annoation entries aswell
    if request.delete_linked_annotations:
        for ann in linked_annotations:
            await branch_storage.delete_annotated_regest_by_mongo_id(
                branch_context, str(ann["_id"])
            )
    # Just sever the link but keep annotations
    else:
        for ann in linked_annotations:
            await ann_collection.update_one(
                {"_id": ann["_id"]}, {"$unset": {"ontology": ""}}
            )

    # Delete the ontology from database
    success = await branch_storage.delete_ontology(branch_context, ontology.mongo_id)

    if not success:
        raise HTTPException(
            status_code=400,
            detail=_tr(
                http_request,
                "ontology.failed_delete_for_version",
                regest_id=request.regest_id,
                version=request.version,
            ),
        )

    return SuccessMessageResponse.model_validate(
        {
            "success": True,
            "message": _tr(
                http_request,
                "ontology.rejected_deleted",
                regest_id=request.regest_id,
                version=request.version,
            ),
        }
    )


async def persist_ontology_updates(
    *,
    branch_context: branch_storage.BranchContext,
    regest_id: str,
    lookup_version: str,
    updates: dict[str, Any],
) -> Any | None:
    """Persist ontology updates and verify the expected field values."""
    if "version" in updates:
        raise InvalidRequest(
            "Ontology versions are immutable; insert a new ontology document instead.",
            code="ontology.version.immutable",
        )
    persisted_updates = dict(updates)
    updated = await branch_storage.update_ontology(
        branch_context,
        regest_id,
        lookup_version,
        persisted_updates,
    )
    if not updated:
        return None

    verification_version = lookup_version
    persisted = await branch_storage.get_ontology_by_id_and_version(
        branch_context, regest_id, verification_version
    )
    if not persisted:
        logger.error(
            "Ontology persistence verification failed for %s v%s.",
            regest_id,
            verification_version,
        )
        return None

    return persisted


async def review_ontology(
    request: OntologyReviewRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_user),
) -> OntologyReviewResponse:
    """Fetch generated ontology for review before accepting/rejecting."""
    try:
        branch_context = await branch_storage.resolve_branch_context(request.branch)
        # Fetch the ontology from database
        ontology_entry = await branch_storage.get_ontology_by_id_and_version(
            branch_context, request.regest_id, request.version
        )

        if not ontology_entry:
            raise HTTPException(
                status_code=404,
                detail=_tr(
                    http_request,
                    "ontology.not_found_for_version",
                    regest_id=request.regest_id,
                    version=request.version,
                ),
            )

        generated_payload = build_generated_data_from_ontology_entry(ontology_entry)

        # Return shared contract shape used by progress terminal payload.
        return OntologyReviewResponse(success=True, data=generated_payload)

    except HTTPException:
        raise
    except Exception:
        with domain_errors():
            raise


async def reject_ontology(
    request: OntologyRejectRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_user),
) -> SuccessMessageResponse:
    """Reject generated ontology (allowed for permission_level >= 1)."""
    try:
        return SuccessMessageResponse.model_validate(
            await _reject_ontology_impl(request, http_request)
        )
    except HTTPException:
        raise
    except Exception:
        with domain_errors():
            raise


async def delete_ontology(
    request: OntologyRejectRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_root_user),
) -> SuccessMessageResponse:
    """Delete ontology entry (allowed for root users only)."""
    try:
        return SuccessMessageResponse.model_validate(
            await _reject_ontology_impl(request, http_request)
        )
    except HTTPException:
        raise
    except Exception:
        with domain_errors():
            raise


async def accept_ontology(
    request: OntologyAcceptRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_user),
) -> SuccessMessageResponse:
    """Accept and finalize the generated ontology by updating it with edited content."""
    try:
        branch_context = await branch_storage.resolve_branch_context(request.branch)
        annotation_version = (request.annotation_version or "").strip()
        annotation = None
        if annotation_version:
            annotation = await branch_storage.get_annotated_regest_by_id_and_version(
                branch_context,
                request.regest_id,
                annotation_version,
            )
            if not annotation:
                logger.warning(
                    "Annotation not found for linking: %s v%s",
                    request.regest_id,
                    annotation_version,
                )

        # Update ontology with final edited content
        ontology_updates: dict[str, Any] = {
            "explanation": request.explanation,
            "tbox": request.tbox,
            "abox": request.abox,
            **clear_generation_placeholder_fields(),
        }

        if annotation:
            ontology_updates["annotations"] = [
                {"annotations_collection_id": annotation.mongo_id}
            ]

        success = await branch_storage.update_ontology(
            branch_context, request.regest_id, request.version, ontology_updates
        )

        if not success:
            raise HTTPException(
                status_code=400,
                detail=_tr(
                    http_request,
                    "ontology.failed_update_for_version",
                    regest_id=request.regest_id,
                    version=request.version,
                ),
            )

        # Create bidirectional link in annotation entry
        if annotation:
            ontology_entry = await branch_storage.get_ontology_by_id_and_version(
                branch_context, request.regest_id, request.version
            )
            if ontology_entry:
                annotation_updates = {
                    "ontology": {"ontology_collection_id": ontology_entry.mongo_id}
                }
                await branch_storage.update_annotated_regest(
                    branch_context,
                    request.regest_id,
                    annotation_version,
                    annotation_updates,
                )

        return SuccessMessageResponse.model_validate(
            {
                "success": True,
                "message": _tr(
                    http_request,
                    "ontology.accepted_saved",
                    regest_id=request.regest_id,
                    version=request.version,
                ),
            }
        )

    except HTTPException:
        raise
    except Exception:
        with domain_errors():
            raise


def create_ontology_review_router() -> APIRouter:
    router = APIRouter()
    router.post("/api/ontology/review", response_model=OntologyReviewResponse)(
        review_ontology
    )
    router.post("/api/ontology/reject", response_model=SuccessMessageResponse)(
        reject_ontology
    )
    router.post("/api/ontology/delete", response_model=SuccessMessageResponse)(
        delete_ontology
    )
    router.post("/api/ontology/accept", response_model=SuccessMessageResponse)(
        accept_ontology
    )
    return router


def _build_published_ontology_create(
    *,
    source_ontology: Any,
    published_version: str,
    tbox: str,
    abox: str,
    annotations: list[dict[str, Any]] | None = None,
) -> OntologyCreate:
    """Copy a generated snippet into an immutable, newly published version."""
    payload = source_ontology.model_dump(
        exclude={"mongo_id", "created_at"},
        by_alias=False,
    )
    payload.update(
        {
            "version": published_version,
            "ontology_name": (
                f"Ontology for Regest {source_ontology.regest_id} v{published_version}"
            ),
            "tbox": tbox,
            "abox": abox,
            **clear_generation_placeholder_fields(),
        }
    )
    if annotations is not None:
        payload["annotations"] = annotations
    return OntologyCreate.model_validate(payload)


async def create_published_ontology_version(
    *,
    branch_context: branch_storage.BranchContext,
    source_ontology: Any,
    published_version: str,
    tbox: str,
    abox: str,
    annotations: list[dict[str, Any]] | None = None,
) -> Any | None:
    """Insert and verify a new ontology version without altering its source."""
    ontology_data = _build_published_ontology_create(
        source_ontology=source_ontology,
        published_version=published_version,
        tbox=tbox,
        abox=abox,
        annotations=annotations,
    )
    created_id = await branch_storage.add_ontology(branch_context, ontology_data)
    if not created_id:
        return None
    return await branch_storage.get_ontology_by_id_and_version(
        branch_context,
        ontology_data.regest_id,
        published_version,
    )
