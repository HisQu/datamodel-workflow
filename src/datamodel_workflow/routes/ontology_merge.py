"""Retained historical ontology merge routes."""

from __future__ import annotations

from .error_contracts import domain_errors, server_failure

import asyncio
import logging
from typing import Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Request

from .. import branch_storage
from ..api_models import (
    OntologyMergeAboxUpdateRequest,
    OntologyMergeDecisionDebugRequest,
    OntologyMergePrepareRequest,
    OntologyMergeReviewRequest,
    OntologyMergeTboxUpdateRequest,
)
from ..auth import get_authorized_user
from ..github_io import (
    _get_processed_ontology_content,
)
from ..ontology_merge_review import (
    MergeReviewError,
    build_merge_review,
    evaluate_and_apply_merge,
    get_target_ontology_context,
    validate_generated_abox,
    validate_generated_tbox,
    validate_and_write_debug_decisions,
)
from ..i18n import tr as _tr


from .ontology_review import _build_generated_data_from_ontology_entry, _persist_ontology_updates

logger = logging.getLogger(__name__)


def create_ontology_merge_router() -> APIRouter:
    router = APIRouter()

    @router.post("/api/ontology/merge-review")
    async def review_ontology_merge(
        request: OntologyMergeReviewRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, object]:
        """Match a generated TBox against a selected target ontology version."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(request.branch)
                ontology_entry = await branch_storage.get_ontology_by_id_and_version(
                    branch_context,
                    request.regest_id,
                    request.version,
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

                # Get TargetOntologyContext (contains version, entities and the graph)
                generated_payload = _build_generated_data_from_ontology_entry(
                    ontology_entry
                )
                target_context = await asyncio.to_thread(
                    get_target_ontology_context,
                    request.target_ontology_version,
                    content_loader=lambda version: _get_processed_ontology_content(
                        version, branch_slug=branch_context.branch_slug
                    ),
                )
                data = await asyncio.to_thread(
                    build_merge_review,
                    regest_id=request.regest_id,
                    version=request.version,
                    target_ontology_version=request.target_ontology_version,
                    generated_data=generated_payload.model_dump(),
                    target_context=target_context,
                    branch=branch_context.branch_slug,
                )
                return {"success": True, "data": data}
            except HTTPException:
                raise
            except requests.RequestException as exc:
                raise server_failure(exc) from None
            except MergeReviewError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/api/ontology/merge-review/tbox")
    async def update_ontology_merge_review_tbox(
        request: OntologyMergeTboxUpdateRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, bool]:
        """Validate and persist only the generated TBox used by merge review."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(request.branch)
                ontology_entry = await branch_storage.get_ontology_by_id_and_version(
                    branch_context,
                    request.regest_id,
                    request.version,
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

                await asyncio.to_thread(validate_generated_tbox, request.tbox)
                persisted = await _persist_ontology_updates(
                    branch_context=branch_context,
                    regest_id=request.regest_id,
                    lookup_version=request.version,
                    updates={"tbox": request.tbox},
                )
                if not persisted:
                    raise HTTPException(
                        status_code=400,
                        detail=_tr(
                            http_request,
                            "ontology.failed_update_for_version",
                            regest_id=request.regest_id,
                            version=request.version,
                        ),
                    )

                return {"success": True}
            except HTTPException:
                raise
            except MergeReviewError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/api/ontology/merge-review/abox")
    async def update_ontology_merge_review_abox(
        request: OntologyMergeAboxUpdateRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, bool]:
        """Validate and persist only the generated ABox used by merge review."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(request.branch)
                ontology_entry = await branch_storage.get_ontology_by_id_and_version(
                    branch_context,
                    request.regest_id,
                    request.version,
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

                await asyncio.to_thread(validate_generated_abox, request.abox)
                persisted = await _persist_ontology_updates(
                    branch_context=branch_context,
                    regest_id=request.regest_id,
                    lookup_version=request.version,
                    updates={"abox": request.abox},
                )
                if not persisted:
                    raise HTTPException(
                        status_code=400,
                        detail=_tr(
                            http_request,
                            "ontology.failed_update_for_version",
                            regest_id=request.regest_id,
                            version=request.version,
                        ),
                    )

                return {"success": True}
            except HTTPException:
                raise
            except MergeReviewError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/ontology/merge-decisions/debug")
    async def write_ontology_merge_decisions_debug(
        request: OntologyMergeDecisionDebugRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, object]:
        """Validate current primary decisions and write package-compatible debug JSON."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(request.branch)
                ontology_entry = await branch_storage.get_ontology_by_id_and_version(
                    branch_context,
                    request.regest_id,
                    request.version,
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
                target_context = await asyncio.to_thread(
                    get_target_ontology_context,
                    request.target_ontology_version,
                    content_loader=lambda version: _get_processed_ontology_content(
                        version, branch_slug=branch_context.branch_slug
                    ),
                )
                debug_path, normalized_decisions = await asyncio.to_thread(
                    validate_and_write_debug_decisions,
                    regest_id=request.regest_id,
                    version=request.version,
                    decisions=[
                        decision.model_dump(exclude_none=True)
                        for decision in request.decisions
                    ],
                    generated_tbox=str(ontology_entry.tbox or ""),
                    target_context=target_context,
                )
                return {
                    "success": True,
                    "debug_path": debug_path,
                    "decisions": normalized_decisions,
                }
            except HTTPException:
                raise
            except requests.RequestException as exc:
                raise HTTPException(
                    status_code=502,
                    detail=_tr(
                        http_request,
                        "ontology.could_not_load_base_version",
                        version=request.target_ontology_version,
                    ),
                ) from exc
            except MergeReviewError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/api/ontology/merge-prepare")
    async def prepare_ontology_merge(
        request: OntologyMergePrepareRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, object]:
        """Evaluate decisions and prepare a merged ontology when conflict-free."""
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(request.branch)
                ontology_entry = await branch_storage.get_ontology_by_id_and_version(
                    branch_context,
                    request.regest_id,
                    request.version,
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

                target_context = await asyncio.to_thread(
                    get_target_ontology_context,
                    request.target_ontology_version,
                    content_loader=lambda version: _get_processed_ontology_content(
                        version, branch_slug=branch_context.branch_slug
                    ),
                )

                # The merge result also contains the updated full ontology
                merge_result = await asyncio.to_thread(
                    evaluate_and_apply_merge,
                    regest_id=request.regest_id,
                    version=request.version,
                    decisions=[
                        decision.model_dump(exclude_none=True)
                        for decision in request.decisions
                    ],
                    generated_tbox=str(ontology_entry.tbox or ""),
                    generated_abox=str(ontology_entry.abox or ""),
                    target_context=target_context,
                )
                if merge_result.response["status"] == "conflicts":
                    return merge_result.response

                edited_snippet_turtle = merge_result.edited_snippet_turtle
                if edited_snippet_turtle is None:
                    raise MergeReviewError(
                        "The merge package did not return the edited snippet graph."
                    )
                edited_abox_turtle = merge_result.edited_abox_turtle
                if edited_abox_turtle is None:
                    raise MergeReviewError(
                        "The merge package did not return the edited ABox graph."
                    )

                return {
                    **merge_result.response,
                    "edited_snippet_tbox": edited_snippet_turtle,
                    "edited_snippet_abox": edited_abox_turtle,
                }
            except HTTPException:
                raise
            except requests.RequestException as exc:
                raise HTTPException(
                    status_code=502,
                    detail=_tr(
                        http_request,
                        "ontology.could_not_load_base_version",
                        version=request.target_ontology_version,
                    ),
                ) from exc
            except MergeReviewError as exc:
                logger.warning(
                    "Ontology merge prepare rejected for %s v%s: %s",
                    request.regest_id,
                    request.version,
                    exc,
                )
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router
