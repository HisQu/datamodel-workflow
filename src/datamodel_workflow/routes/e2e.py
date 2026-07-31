from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request

from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI.annotated import AnnotatedRegestCreate
from MongoDBAPI import ontologies
from ner.scripts.ner_pipeline import PipelineResult

from ..annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
    transform_pipeline_result_to_entities as _transform_pipeline_result_to_entities,
)
from ..api_models import E2ERunRequest
from ..auth import get_authorized_user
from .. import branch_storage
from ..background_workers import submit_ner_generation, submit_ontology_generation
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    ONTOLOGY_REPO_NAME,
    _get_file_from_tag,
    build_scoped_tag_name,
)
from ..generation_placeholders import (
    clear_generation_placeholder_fields,
    generation_placeholder_fields,
    is_generation_placeholder_entry,
)
from ..generation_dependencies import (
    build_annotation_dependency,
    build_ontology_dependency,
    serialize_generation_dependency,
)
from ..ontology_contracts import (
    OntologyGenerationOutcome,
    build_ontology_generation_request_data,
)
from ..ontology_helpers import (
    _ensure_opa_full_ontology_char_limit,
    _resolve_context_mode_policy,
)
from ..ontology_payloads import build_generated_data_from_entry
from ..model_catalog import get_model_context_window
from ..progress_sessions import create_progress_session, get_progress, update_progress
from ..settings import (
    BATCH_ESTIMATED_MINUTES_PER_REGEST,
    BATCH_WARNING_REGEST_THRESHOLD,
)
from ..services.ontology_identity import resolve_tag_ontology_identity
from ..ontology_refs import OntologyVersionIdentity
from ..i18n import request_locale as _request_locale
from ..i18n import tr as _tr
from ._shared import (
    create_progress_session_with_start_event,
    finalize_progress_and_emit_event,
    warn_if_terminal_event_missing_for_completed_progress,
)

logger = logging.getLogger(__name__)


def _ontology_pipeline_failure_detail(
    *,
    http_request: Request | None,
    pipeline_error: object,
    ontology_stage_timing: dict[str, object],
    generation_diagnostics: dict[str, object] | None = None,
    generation_attempts: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    """Preserve a worker failure and classify deterministic context overflow.

    The experiment runner can retry transient provider failures, but a prompt
    that exceeds a model's context window cannot succeed unchanged. The E2E
    boundary therefore exposes that distinction instead of reducing every
    worker failure to the same generic 502 response.

    :param http_request: Request used to localize the public error summary.
    :param pipeline_error: Failure returned by the ontology worker.
    :param ontology_stage_timing: Completed ontology-only timing record.
    :param generation_diagnostics: Raw OPA diagnostics retained on failure.
    :param generation_attempts: Ordered OPA attempts retained by DMW retry logic.
    :return: JSON-safe failure detail for the E2E response.
    """
    pipeline_error_text = str(pipeline_error).strip()
    normalized_error = pipeline_error_text.casefold()
    context_error_markers = (
        "number of tokens to keep",
        "maximum context length",
        "context length exceeded",
        "exceeds the context window",
        "input is too long for requested model",
        "prompt and safety margin exhaust the model context window",
        "too many tokens for the model",
    )
    context_window_exceeded = any(
        marker in normalized_error for marker in context_error_markers
    )
    return {
        "message": _tr(
            http_request,
            "e2e.ontology_generation_failed",
        ),
        "pipeline_error": pipeline_error_text,
        "failure_code": (
            "model_context_window_exceeded"
            if context_window_exceeded
            else "ontology_generation_failed"
        ),
        "non_retryable": context_window_exceeded,
        "ontology_stage_timing": ontology_stage_timing,
        "generation_diagnostics": generation_diagnostics or {},
        "generation_attempts": generation_attempts or [],
    }


def _finish_ontology_stage_timing(
    *,
    started_at: datetime,
    started_perf: float,
) -> dict[str, object]:
    """Describe the ontology-only interval after annotation preparation.

    The interval begins at the ontology-stage boundary, before context
    resolution, and ends when the ontology worker returns. It includes Haiu
    retrieval and both provider calls, but excludes annotation generation,
    review, acceptance, and ontology persistence.

    :param started_at: Aware UTC timestamp captured at the stage boundary.
    :param started_perf: Monotonic clock value captured at the same boundary.
    :return: JSON-safe timing record with explicit measurement scope.
    """
    finished_at = datetime.now(timezone.utc)
    return {
        "schema_version": 1,
        "scope": "ontology_context_resolution_through_worker",
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "duration_seconds": round(time.perf_counter() - started_perf, 3),
        "includes": [
            "ontology_context_resolution",
            "haiu_retrieval_when_requested",
            "prompt_construction",
            "ontology_provider_calls",
        ],
        "excludes": [
            "annotation_generation",
            "annotation_review",
            "annotation_acceptance",
            "ontology_persistence",
            "runner_retry_delay",
        ],
    }


def _build_annotation_review_payload(annotation_entry: Any) -> dict[str, object]:
    return {
        "success": True,
        "skipped": False,
        "data": {
            "regest_id": annotation_entry.regest_id,
            "version": annotation_entry.version,
            "header_entities": annotation_entry.header_entities,
            "subentry_entities": annotation_entry.subentry_entities,
            "generation_dependency": serialize_generation_dependency(
                annotation_entry.dependency
            ),
            "generation_placeholder": is_generation_placeholder_entry(annotation_entry),
            "created_at": annotation_entry.created_at.isoformat(),
        },
    }


def _build_existing_ontology_review_payload(
    existing_ontology: Any,
) -> dict[str, object]:
    generated_payload = build_generated_data_from_entry(existing_ontology)
    return {
        "success": True,
        "data": generated_payload.model_dump(),
    }


def _coerce_http_error_detail(detail: Any) -> str:
    if isinstance(detail, str) and detail.strip():
        return detail
    if isinstance(detail, dict):
        message = detail.get("message")
        if isinstance(message, str) and message.strip():
            return message
    return "Internal server error."


def create_e2e_router() -> APIRouter:
    router = APIRouter()

    @router.get("/api/workflow/e2e/config")
    async def get_e2e_workflow_config(
        current_user=Depends(get_authorized_user),
    ):
        return {
            "success": True,
            "batch_warning_regest_threshold": BATCH_WARNING_REGEST_THRESHOLD,
            "batch_estimated_minutes_per_regest": BATCH_ESTIMATED_MINUTES_PER_REGEST,
        }

    @router.post("/api/workflow/e2e/run/start")
    async def start_e2e_workflow(
        request: E2ERunRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        user_id = str(current_user["_id"])
        regest_id = request.regest_id.strip()
        if not regest_id:
            raise HTTPException(
                status_code=400,
                detail=_tr(http_request, "e2e.regest_id_required"),
            )

        session_id = str(uuid.uuid4())
        await create_progress_session_with_start_event(
            session_id=session_id,
            kind="e2e",
            owner_user_id=user_id,
            step=_tr(http_request, "common.processing"),
            message=_tr(http_request, "ner.pipeline_started"),
            logger=logger,
        )

        async def _run_background() -> None:
            try:
                payload = await run_e2e_workflow(
                    request,
                    http_request,
                    current_user,
                    parent_session_id=session_id,
                )
                await finalize_progress_and_emit_event(
                    session_id=session_id,
                    owner_user_id=user_id,
                    kind="e2e",
                    step=_tr(http_request, "common.progress_complete"),
                    result_payload=payload,
                    logger=logger,
                )
            except HTTPException as exc:
                message = _coerce_http_error_detail(exc.detail)
                await finalize_progress_and_emit_event(
                    session_id=session_id,
                    owner_user_id=user_id,
                    kind="e2e",
                    step=_tr(http_request, "common.progress_error"),
                    result_payload={
                        "success": False,
                        "message": message,
                    },
                    logger=logger,
                )
            except Exception:
                logger.exception(
                    "Unexpected error during async e2e workflow run for session '%s'.",
                    session_id,
                )
                await finalize_progress_and_emit_event(
                    session_id=session_id,
                    owner_user_id=user_id,
                    kind="e2e",
                    step=_tr(http_request, "common.progress_error"),
                    result_payload={
                        "success": False,
                        "message": _tr(http_request, "common.internal_server_error"),
                    },
                    logger=logger,
                )

        asyncio.create_task(_run_background())
        return {
            "success": True,
            "message": _tr(http_request, "ner.pipeline_started"),
            "session_id": session_id,
        }

    @router.get("/api/workflow/e2e/progress/{session_id}")
    async def get_e2e_progress(
        session_id: str,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        owner_user_id = str(current_user["_id"])
        progress = await get_progress(
            session_id=session_id, owner_user_id=owner_user_id
        )
        if not progress:
            return {
                "success": False,
                "message": _tr(http_request, "ner.session_not_found_or_completed"),
            }

        response: dict[str, Any] = {
            "success": True,
            "step": progress.get("step"),
            "percent": progress.get("percent"),
        }
        if progress.get("metadata") is not None:
            response["metadata"] = progress.get("metadata")
        if progress.get("result") is not None:
            await warn_if_terminal_event_missing_for_completed_progress(
                session_id=session_id,
                owner_user_id=owner_user_id,
                kind=str(progress.get("kind") or "e2e"),
                logger=logger,
            )
            response["result"] = progress["result"]

        return response

    @router.post("/api/workflow/e2e/run")
    async def run_e2e_workflow(
        request: E2ERunRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
        parent_session_id: str | None = None,
    ):
        """
        Backend-only orchestration endpoint:
        1) Generate annotation
        2) Accept annotation
        3) Generate ontology
        4) Accept ontology
        """
        user_id = str(current_user["_id"])
        regest_id = request.regest_id.strip()
        annotation_version = request.annotation.guideline_version.strip().lstrip("v")
        ontology_record_version = request.ontology.version.strip().lstrip("v")
        ontology_version_identity = OntologyVersionIdentity(
            branch=request.branch,
            version=request.ontology.ontology_version,
        )
        ontology_context_version = ontology_version_identity.version
        include_annotations = bool(request.ontology.include_annotations)
        existing_data_policy = request.existing_data_policy
        branch_context = await branch_storage.resolve_branch_context(
            ontology_version_identity.branch
        )
        annotation_dependency = build_annotation_dependency()
        ontology_dependency = build_ontology_dependency()

        if not regest_id:
            raise HTTPException(
                status_code=400,
                detail=_tr(http_request, "e2e.regest_id_required"),
            )

        async def _update_parent_progress(
            *,
            step: str,
            percent: float,
            phase: str,
            annotation_session_id: str | None = None,
            ontology_session_id: str | None = None,
        ) -> None:
            if not parent_session_id:
                return
            try:
                await update_progress(
                    session_id=parent_session_id,
                    owner_user_id=user_id,
                    step=step,
                    percent=percent,
                    metadata={
                        "phase": phase,
                        "worker_sessions": {
                            "annotation_session_id": annotation_session_id,
                            "ontology_session_id": ontology_session_id,
                        },
                    },
                )
            except Exception:
                logger.exception(
                    "Could not update parent e2e progress session '%s'.",
                    parent_session_id,
                )

        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(
                status_code=404,
                detail=_tr(http_request, "e2e.regest_not_found", regest_id=regest_id),
            )

        annotation_session_id: str | None = None
        annotation_entry = None
        existing_annotation = None
        annotation_review_payload: dict[str, object] = {
            "success": True,
            "skipped": not include_annotations,
            "message": _tr(http_request, "e2e.annotation_stage_skipped"),
            "data": None,
        }

        if include_annotations:
            existing_annotation = (
                await branch_storage.get_annotated_regest_by_id_and_version(
                    branch_context,
                    regest_id,
                    annotation_version,
                )
            )
            if request.require_existing_annotation and (
                not existing_annotation
                or is_generation_placeholder_entry(existing_annotation)
            ):
                raise HTTPException(
                    status_code=409,
                    detail=_tr(
                        http_request,
                        "e2e.required_annotation_missing",
                        regest_id=regest_id,
                        version=annotation_version,
                    ),
                )
        else:
            annotation_entry = (
                await branch_storage.get_annotated_regest_by_id_and_version(
                    branch_context, regest_id, annotation_version
                )
            )
            # Create an empty Entry so that the frontend still shows the full regest
            if not annotation_entry:
                placeholder = AnnotatedRegestCreate(
                    regest_id=regest_id,
                    version=annotation_version,
                    header_entities=[],
                    subentry_entities=[],
                )
                placeholder_id = await branch_storage.add_annotated_regest(
                    branch_context, placeholder
                )
                if not placeholder_id:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request,
                            "e2e.failed_create_placeholder_annotation_entry",
                        ),
                    )
                annotation_entry = (
                    await branch_storage.get_annotated_regest_by_id_and_version(
                        branch_context,
                        regest_id,
                        annotation_version,
                    )
                )
                if not annotation_entry:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(http_request, "e2e.annotation_disappeared"),
                    )

            annotation_review_payload = _build_annotation_review_payload(
                annotation_entry
            )
            annotation_review_payload["skipped"] = True

        await _update_parent_progress(
            step=_tr(http_request, "common.processing"),
            percent=0.02,
            phase="annotation" if include_annotations else "ontology",
        )

        existing_ontology = await branch_storage.get_ontology_by_id_and_version(
            branch_context, regest_id, ontology_record_version
        )

        # -- Remove incomplete records left by an interrupted worker
        if existing_data_policy == "reuse":
            if (
                include_annotations
                and existing_annotation
                and is_generation_placeholder_entry(existing_annotation)
            ):
                deleted_annotation = await branch_storage.delete_annotated_regest(
                    branch_context,
                    regest_id,
                    annotation_version,
                )
                if not deleted_annotation:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request,
                            "common.internal_server_error",
                        ),
                    )
                existing_annotation = None

            if existing_ontology and is_generation_placeholder_entry(existing_ontology):
                deleted_ontology = await branch_storage.delete_ontology(
                    branch_context,
                    existing_ontology.mongo_id,
                )
                if not deleted_ontology:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request,
                            "common.internal_server_error",
                        ),
                    )
                existing_ontology = None

        if existing_data_policy == "reuse" and existing_ontology:
            existing_generated_payload = build_generated_data_from_entry(
                existing_ontology
            )
            if include_annotations and existing_annotation:
                annotation_review_payload = _build_annotation_review_payload(
                    existing_annotation
                )
            elif include_annotations:
                annotation_review_payload = {
                    "success": True,
                    "skipped": True,
                    "message": _tr(
                        http_request, "e2e.no_existing_annotation_for_reuse"
                    ),
                    "data": None,
                }

            return {
                "success": True,
                "message": _tr(
                    http_request, "e2e.workflow_skipped_reused_existing_ontology"
                ),
                "regest_id": regest_id,
                "annotation_version": (
                    annotation_version if include_annotations else None
                ),
                "include_annotations": include_annotations,
                "ontology_record_version": ontology_record_version,
                "ontology_context_version": ontology_context_version,
                "existing_data_policy": existing_data_policy,
                "reused_existing_data": True,
                "worker_sessions": {
                    "annotation_session_id": None,
                    "ontology_session_id": None,
                },
                "annotation_review": annotation_review_payload,
                "ontology_review": _build_existing_ontology_review_payload(
                    existing_ontology
                ),
                "ontology_stage_timing": (
                    existing_generated_payload.ontology_context.get(
                        "dmw_ontology_stage_timing"
                    )
                ),
                "debug_output_path": None,
                "debug_output": None,
            }

        if existing_data_policy == "recreate":
            if include_annotations and existing_annotation:
                deleted_annotation = await branch_storage.delete_annotated_regest(
                    branch_context,
                    regest_id,
                    annotation_version,
                )
                if not deleted_annotation:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request,
                            "e2e.failed_delete_existing_annotation_before_recreation",
                            regest_id=regest_id,
                            version=annotation_version,
                        ),
                    )
                existing_annotation = None

            if existing_ontology:
                deleted_ontology = await branch_storage.delete_ontology(
                    branch_context, existing_ontology.mongo_id
                )
                if not deleted_ontology:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request,
                            "e2e.failed_delete_existing_ontology_before_recreation",
                            regest_id=regest_id,
                            version=ontology_record_version,
                        ),
                    )
                existing_ontology = None

        # Annotation stage (optional)
        if (
            include_annotations
            and existing_data_policy == "reuse"
            and existing_annotation
        ):
            annotation_entry = existing_annotation
            normalized_subentry_entities = _normalize_subentry_entities(
                annotation_entry.subentry_entities,
                target_base=0,
                total_subentries=len(raw_regest.subentries),
            )
            annotation_review_payload = {
                "success": True,
                "skipped": True,
                "message": _tr(http_request, "e2e.existing_annotation_reused"),
                "data": {
                    "regest_id": annotation_entry.regest_id,
                    "version": annotation_entry.version,
                    "header_entities": annotation_entry.header_entities,
                    "subentry_entities": normalized_subentry_entities,
                    "generation_placeholder": is_generation_placeholder_entry(
                        annotation_entry
                    ),
                    "created_at": annotation_entry.created_at.isoformat(),
                },
            }
            await _update_parent_progress(
                step=_tr(http_request, "e2e.existing_annotation_reused"),
                percent=0.5,
                phase="ontology",
                annotation_session_id=annotation_session_id,
                ontology_session_id=None,
            )
        elif include_annotations:
            annotation_placeholder_created = False
            try:
                annotation_placeholder_data = AnnotatedRegestCreate(
                    regest_id=regest_id,
                    version=annotation_version,
                    header_entities=[],
                    subentry_entities=[],
                    dependency=annotation_dependency or None,
                    **generation_placeholder_fields(),
                )
                created_annotation_id = await branch_storage.add_annotated_regest(
                    branch_context, annotation_placeholder_data
                )
                if not created_annotation_id:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request,
                            "e2e.failed_create_placeholder_annotation_entry",
                        ),
                    )
                annotation_placeholder_created = True

                guideline_content, _ = _get_file_from_tag(
                    ONTOLOGY_REPO_NAME,
                    ANNOTATION_GUIDELINES_PATH,
                    build_scoped_tag_name(
                        branch_context.branch_slug, annotation_version
                    ),
                )
                if not guideline_content.strip():
                    raise HTTPException(
                        status_code=400,
                        detail=_tr(http_request, "common.guidelines_content_empty"),
                    )

                annotation_session_id = str(uuid.uuid4())
                try:
                    await create_progress_session(
                        session_id=annotation_session_id,
                        kind="e2e-annotation",
                        owner_user_id=user_id,
                        step=_tr(http_request, "ner.progress.starting"),
                        percent=0.0,
                    )
                except Exception:
                    logger.warning(
                        "Could not initialize e2e annotation progress session '%s'.",
                        annotation_session_id,
                    )
                await _update_parent_progress(
                    step=_tr(http_request, "ner.pipeline_started"),
                    percent=0.05,
                    phase="annotation",
                    annotation_session_id=annotation_session_id,
                    ontology_session_id=None,
                )
                ner_worker_payload = await submit_ner_generation(
                    {
                        "session_id": annotation_session_id,
                        "owner_user_id": user_id,
                        "locale": _request_locale(http_request),
                        "model": request.annotation.model,
                        "guideline_version": annotation_version,
                        "guideline_content": guideline_content,
                        "regest_ids": [regest_id],
                        "min_version": request.annotation.min_version,
                        "top_n": request.annotation.top_n,
                        "example_limit": request.annotation.example_limit,
                    }
                )

                pipeline_result = PipelineResult(
                    success=bool(ner_worker_payload.get("success")),
                    message=str(ner_worker_payload.get("message", "")),
                    processed_data=ner_worker_payload.get("processed_data") or {},
                    errors=ner_worker_payload.get("errors") or [],
                )
                if not pipeline_result.success:
                    raise HTTPException(
                        status_code=502,
                        detail=_tr(http_request, "e2e.ner_generation_failed"),
                    )

                generated_annotation = pipeline_result.processed_data.get(regest_id)
                if not generated_annotation:
                    raise HTTPException(
                        status_code=502,
                        detail=_tr(http_request, "e2e.ner_generation_no_output"),
                    )

                header_entities, subentry_entities = (
                    _transform_pipeline_result_to_entities(generated_annotation)
                )
                normalized_subentry_entities = _normalize_subentry_entities(
                    subentry_entities,
                    target_base=0,
                    total_subentries=len(raw_regest.subentries),
                )

                annotation_saved = await branch_storage.update_annotated_regest(
                    branch_context,
                    regest_id,
                    annotation_version,
                    {
                        "header_entities": header_entities,
                        "subentry_entities": normalized_subentry_entities,
                        "dependency": annotation_dependency,
                        **clear_generation_placeholder_fields(),
                    },
                )
                if not annotation_saved:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request, "e2e.failed_save_generated_annotation"
                        ),
                    )
            except HTTPException:
                if annotation_placeholder_created:
                    try:
                        await branch_storage.delete_annotated_regest(
                            branch_context, regest_id, annotation_version
                        )
                    except Exception:
                        logger.exception(
                            "Failed to rollback annotation placeholder for regest '%s' v%s",
                            regest_id,
                            annotation_version,
                        )
                raise
            except Exception:
                if annotation_placeholder_created:
                    try:
                        await branch_storage.delete_annotated_regest(
                            branch_context, regest_id, annotation_version
                        )
                    except Exception:
                        logger.exception(
                            "Failed to rollback annotation placeholder for regest '%s' v%s",
                            regest_id,
                            annotation_version,
                        )
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "common.internal_server_error"),
                )

            annotation_entry = (
                await branch_storage.get_annotated_regest_by_id_and_version(
                    branch_context, regest_id, annotation_version
                )
            )
            if not annotation_entry:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "e2e.annotation_disappeared"),
                )

            accepted_annotation_entities = _normalize_subentry_entities(
                annotation_entry.subentry_entities,
                target_base=0,
                total_subentries=len(raw_regest.subentries),
            )
            annotation_accepted = await branch_storage.update_annotated_regest(
                branch_context,
                regest_id,
                annotation_version,
                {
                    "header_entities": annotation_entry.header_entities,
                    "subentry_entities": accepted_annotation_entities,
                    "dependency": annotation_dependency,
                    **clear_generation_placeholder_fields(),
                },
            )
            if not annotation_accepted:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "e2e.failed_accept_generated_annotation"),
                )

            annotation_review_payload = {
                "success": True,
                "skipped": False,
                "data": {
                    "regest_id": annotation_entry.regest_id,
                    "version": annotation_entry.version,
                    "header_entities": annotation_entry.header_entities,
                    "subentry_entities": accepted_annotation_entities,
                    "generation_placeholder": False,
                    "created_at": annotation_entry.created_at.isoformat(),
                },
            }
            await _update_parent_progress(
                step=_tr(http_request, "common.processing"),
                percent=0.5,
                phase="ontology",
                annotation_session_id=annotation_session_id,
                ontology_session_id=None,
            )

        # -- Ontology stage
        ontology_stage_started_at = datetime.now(timezone.utc)
        ontology_stage_started_perf = time.perf_counter()
        ontology_stage_timing: dict[str, object] | None = None
        ontology_placeholder_id = None
        try:
            ontology_identity = await resolve_tag_ontology_identity(
                ontology_identity=ontology_version_identity,
                branch_context=branch_context,
            )
            ttl_content = ontology_identity.ttl_content
            ontology_ref = ontology_identity.ref
            (
                context_window_tokens,
                context_window_source,
            ) = await get_model_context_window(
                request.ontology.model_name,
                prefer_live=True,
            )
            context_mode_policy = _resolve_context_mode_policy(
                requested_context_mode=request.ontology.context_mode,
                model_name=request.ontology.model_name,
                ttl_content=ttl_content,
                context_window_override=context_window_tokens,
                context_window_source_override=context_window_source,
            )
            ontology_chars = len(ttl_content or "")
            opa_limit_adjustment = _ensure_opa_full_ontology_char_limit(
                requested_context_mode=request.ontology.context_mode,
                ontology_chars=ontology_chars,
            )

            placeholder_data = ontologies.OntologyCreate(
                regest_id=regest_id,
                ontology_name=f"Ontology for Regest {regest_id} v{ontology_record_version}",
                explanation="",
                tbox="",
                abox="",
                creator_id=user_id,
                version=ontology_record_version,
                annotations=[],
                dependency=ontology_dependency or None,
                **generation_placeholder_fields(),
            )
            ontology_placeholder_id = await branch_storage.add_ontology(
                branch_context, placeholder_data
            )
            if not ontology_placeholder_id:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(
                        http_request, "e2e.failed_create_placeholder_ontology_entry"
                    ),
                )

            annotation_override = None
            if include_annotations and annotation_entry:
                annotation_payload = annotation_entry.model_dump()
                annotation_override = {
                    "header_entities": annotation_payload.get("header_entities") or [],
                    "subentry_entities": annotation_payload.get("subentry_entities")
                    or [],
                }

            generation_request_data = build_ontology_generation_request_data(
                user_id=user_id,
                regest_id=regest_id,
                user_input=request.ontology.user_input,
                min_example_version=request.ontology.min_example_version,
                ttl_content=ttl_content,
                context_mode=context_mode_policy["effective_context_mode"],
                use_only_existing_ontology_terms=request.ontology.use_only_existing_ontology_terms,
                allow_text_interpretation=request.ontology.allow_text_interpretation,
                include_annotations=request.ontology.include_annotations,
                ontology_example_limit=request.ontology.ontology_example_limit,
                max_output_tokens=request.ontology.max_output_tokens,
                output_safety_margin_tokens=(
                    request.ontology.output_safety_margin_tokens
                ),
                require_exact_prompt_tokens=(
                    request.ontology.require_exact_prompt_tokens
                ),
                ontology_ref=ontology_ref,
                annotation_override=annotation_override,
            )

            ontology_session_id = str(uuid.uuid4())
            try:
                await create_progress_session(
                    session_id=ontology_session_id,
                    kind="e2e-ontology",
                    owner_user_id=user_id,
                    step=_tr(http_request, "ontologyGen.progress.starting"),
                    percent=0.0,
                )
            except Exception:
                logger.warning(
                    "Could not initialize e2e ontology progress session '%s'.",
                    ontology_session_id,
                )
            await _update_parent_progress(
                step=_tr(http_request, "ontology.generation_started"),
                percent=0.55,
                phase="ontology",
                annotation_session_id=annotation_session_id,
                ontology_session_id=ontology_session_id,
            )
            ontology_worker_payload = await submit_ontology_generation(
                {
                    "session_id": ontology_session_id,
                    "owner_user_id": user_id,
                    "request_data": generation_request_data,
                    "model_name": request.ontology.model_name,
                    "locale": _request_locale(http_request),
                }
            )
            ontology_stage_timing = _finish_ontology_stage_timing(
                started_at=ontology_stage_started_at,
                started_perf=ontology_stage_started_perf,
            )

            generation_outcome = OntologyGenerationOutcome.model_validate(
                ontology_worker_payload.get("generation_outcome") or {}
            )
            pipeline_error = generation_outcome.error
            if pipeline_error:
                raise HTTPException(
                    status_code=502,
                    detail=_ontology_pipeline_failure_detail(
                        http_request=http_request,
                        pipeline_error=pipeline_error,
                        ontology_stage_timing=ontology_stage_timing,
                        generation_diagnostics=generation_outcome.diagnostics,
                        generation_attempts=[
                            attempt.model_dump()
                            for attempt in generation_outcome.attempts
                        ],
                    ),
                )

            generated_payload = generation_outcome.data
            if generated_payload is None:
                raise HTTPException(
                    status_code=502,
                    detail=_tr(
                        http_request, "e2e.ontology_generation_finished_without_payload"
                    ),
                )

            generated_payload = generated_payload.model_copy(
                update={"ontology_ref": ontology_ref}
            )
            ontology_context = dict(generated_payload.ontology_context)
            ontology_context["dmw_ontology_stage_timing"] = ontology_stage_timing
            generated_payload = generated_payload.model_copy(
                update={"ontology_context": ontology_context}
            )
            ontology_updates = {
                "explanation": generated_payload.explanation,
                "tbox": generated_payload.tbox,
                "abox": generated_payload.abox,
                "dependency": ontology_dependency,
                "ontology_ref": ontology_ref.model_dump(),
                "ontology_context": generated_payload.ontology_context,
                **clear_generation_placeholder_fields(),
            }
            if annotation_entry:
                ontology_updates["annotations"] = [
                    {"annotations_collection_id": annotation_entry.mongo_id}
                ]
            ontology_saved = await branch_storage.update_ontology(
                branch_context,
                regest_id,
                ontology_record_version,
                ontology_updates,
            )
            if not ontology_saved:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "e2e.failed_save_generated_ontology"),
                )

            ontology_entry = await branch_storage.get_ontology_by_id_and_version(
                branch_context,
                regest_id,
                ontology_record_version,
            )
            if not ontology_entry:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "e2e.ontology_disappeared"),
                )

            if annotation_entry:
                annotation_linked = await branch_storage.update_annotated_regest(
                    branch_context,
                    regest_id,
                    annotation_version,
                    {"ontology": {"ontology_collection_id": ontology_entry.mongo_id}},
                )
                if not annotation_linked:
                    raise HTTPException(
                        status_code=500,
                        detail=_tr(
                            http_request, "e2e.failed_link_ontology_in_annotation"
                        ),
                    )

            debug_data = {
                "timestamp": datetime.now().isoformat(),
                "annotation_version": annotation_version,
                "ontology_version": ontology_context_version,
                "ontology_ref": ontology_ref.model_dump(),
                "ontology_context": generated_payload.ontology_context,
                "user_input": request.ontology.user_input,
                "context_mode_requested": context_mode_policy["requested_context_mode"],
                "context_mode_effective": context_mode_policy["effective_context_mode"],
                "context_mode_threshold_tokens": context_mode_policy[
                    "threshold_tokens"
                ],
                "context_mode_estimated_ontology_tokens": context_mode_policy[
                    "estimated_ontology_tokens"
                ],
                "context_mode_context_window_tokens": context_mode_policy[
                    "context_window_tokens"
                ],
                "context_mode_context_window_source": context_mode_policy[
                    "context_window_source"
                ],
                "context_mode_ontology_chars": ontology_chars,
                "context_mode_opa_limit_before_chars": opa_limit_adjustment[
                    "limit_before"
                ],
                "context_mode_opa_limit_after_chars": opa_limit_adjustment[
                    "limit_after"
                ],
                "context_mode_opa_limit_auto_raised": opa_limit_adjustment[
                    "auto_raised"
                ],
                "include_annotations": include_annotations,
                "dependency": ontology_dependency,
                "provider_run_metadata": (generated_payload.provider_run_metadata),
                "annotation_override_used": (
                    generated_payload.annotation_override_used
                ),
                "examples_used": generated_payload.examples_used,
                "context_example_provenance": (
                    generated_payload.context_example_provenance
                ),
                "use_only_existing_ontology_terms": bool(
                    request.ontology.use_only_existing_ontology_terms
                ),
                "allow_text_interpretation": bool(
                    request.ontology.allow_text_interpretation
                ),
                "ontology_stage_timing": ontology_stage_timing,
                "explanation": generated_payload.explanation,
                "tbox": generated_payload.tbox,
                "abox": generated_payload.abox,
                "raw_ttl_output": generated_payload.raw_ttl_output,
                "timing_scopes": generated_payload.timing_scopes,
                "stage_prompts": {
                    stage: prompt.model_dump()
                    for stage, prompt in generated_payload.stage_prompts.items()
                },
                "generation_attempts": [
                    attempt.model_dump() for attempt in generation_outcome.attempts
                ],
                "prompts": generated_payload.prompts.model_dump(),
            }

            debug_output_path = None
            if request.persist_debug_output:
                debug_dir = "debug_output"
                os.makedirs(debug_dir, exist_ok=True)
                debug_output_path = os.path.join(
                    debug_dir,
                    f"debug_ontology_{regest_id}_v{ontology_record_version}.json",
                )
                try:
                    with open(debug_output_path, "w", encoding="utf-8") as debug_file:
                        json.dump(debug_data, debug_file, indent=2, ensure_ascii=False)
                except Exception:
                    logger.exception(
                        "Could not write debug output for regest '%s' v%s",
                        regest_id,
                        ontology_record_version,
                    )
                    debug_output_path = None

            return {
                "success": True,
                "message": _tr(http_request, "e2e.workflow_completed_successfully"),
                "regest_id": regest_id,
                "annotation_version": (
                    annotation_version if include_annotations else None
                ),
                "include_annotations": include_annotations,
                "ontology_record_version": ontology_record_version,
                "ontology_context_version": ontology_context_version,
                "existing_data_policy": existing_data_policy,
                "reused_existing_data": False,
                "worker_sessions": {
                    "annotation_session_id": annotation_session_id,
                    "ontology_session_id": ontology_session_id,
                },
                "annotation_review": annotation_review_payload,
                "ontology_review": {
                    "success": True,
                    "data": generated_payload.model_dump(),
                },
                "ontology_stage_timing": ontology_stage_timing,
                "debug_output_path": debug_output_path,
                "debug_output": debug_data,
            }
        except HTTPException as exc:
            if ontology_stage_timing is None:
                ontology_stage_timing = _finish_ontology_stage_timing(
                    started_at=ontology_stage_started_at,
                    started_perf=ontology_stage_started_perf,
                )
            if ontology_placeholder_id:
                try:
                    await branch_storage.delete_ontology(
                        branch_context, ontology_placeholder_id
                    )
                except Exception:
                    logger.exception(
                        "Failed to rollback ontology placeholder for regest '%s' v%s",
                        regest_id,
                        ontology_record_version,
                    )
            detail: dict[str, Any]
            if isinstance(exc.detail, dict):
                detail = dict(exc.detail)
            else:
                detail = {"message": str(exc.detail)}
            detail.setdefault("ontology_stage_timing", ontology_stage_timing)
            raise HTTPException(
                status_code=exc.status_code,
                detail=detail,
                headers=exc.headers,
            ) from exc
        except Exception:
            if ontology_stage_timing is None:
                ontology_stage_timing = _finish_ontology_stage_timing(
                    started_at=ontology_stage_started_at,
                    started_perf=ontology_stage_started_perf,
                )
            if ontology_placeholder_id:
                try:
                    await branch_storage.delete_ontology(
                        branch_context, ontology_placeholder_id
                    )
                except Exception:
                    logger.exception(
                        "Failed to rollback ontology placeholder for regest '%s' v%s",
                        regest_id,
                        ontology_record_version,
                    )
            raise HTTPException(
                status_code=500,
                detail={
                    "message": _tr(
                        http_request,
                        "common.internal_server_error",
                    ),
                    "ontology_stage_timing": ontology_stage_timing,
                },
            )

    return router
