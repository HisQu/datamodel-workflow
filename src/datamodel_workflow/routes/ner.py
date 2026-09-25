import asyncio
import logging
import os
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from gta.model_definitions import get_kisski_timeout_seconds

from MongoDBAPI.ontologies import get_collection
from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI.annotated import AnnotatedRegestCreate

from .. import branch_storage
from ..annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
    transform_pipeline_result_to_entities as _transform_pipeline_result_to_entities,
)
from ..annotation_spans import infer_regest_annotation_spans
from ..api_models import (
    AnnotationAcceptRequest,
    AnnotationCopyDraftRequest,
    AnnotationRejectRequest,
    AnnotationReviewRequest,
    NERRequest,
)
from ..application_settings import ApplicationSettings
from ..auth import get_authorized_user, get_authorized_root_user
from ..background_workers import submit_ner_generation
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    ONTOLOGY_REPO_NAME,
    _get_file_from_tag,
    build_scoped_tag_name,
)
from ..model_catalog import ANNOTATION_TEST_MODEL_NAME
from ..generation_placeholders import (
    clear_generation_placeholder_fields,
    generation_placeholder_fields,
    is_generation_placeholder_entry,
)
from ..generation_dependencies import build_annotation_dependency
from ..i18n import request_locale as _request_locale
from ..i18n import tr as _tr
from ..progress_sessions import get_progress
from ._shared import (
    create_progress_session_with_start_event,
    finalize_progress_and_emit_event,
    warn_if_terminal_event_missing_for_completed_progress,
)
from .legacy_generation import require_legacy_generation

DB_NAME = branch_storage.DB_NAME
DEFAULT_NER_WORKER_TIMEOUT_MARGIN_SECONDS = 30
DEFAULT_NER_LLM_ATTEMPTS = 2

logger = logging.getLogger(__name__)


def _annotation_entity_to_dict(entity: Any) -> dict[str, Any]:
    if hasattr(entity, "model_dump"):
        return entity.model_dump(exclude_none=True)
    if hasattr(entity, "dict"):
        return entity.dict(exclude_none=True)
    if isinstance(entity, dict):
        return {key: value for key, value in entity.items() if value is not None}
    return {
        key: value
        for key, value in dict(getattr(entity, "__dict__", {})).items()
        if value is not None
    }


def _annotation_entities_to_dicts(entities: Any) -> list[dict[str, Any]]:
    if not isinstance(entities, list):
        return []
    return [_annotation_entity_to_dict(entity) for entity in entities]


def _annotation_version_sort_key(version: str) -> tuple[int, ...]:
    normalized = str(version or "").strip().removeprefix("v")
    try:
        return tuple(int(part) for part in normalized.split(".") if part != "")
    except ValueError:
        return tuple()


def _normalize_annotation_version_for_lookup(version: str | None) -> str:
    return str(version or "").strip().removeprefix("v")


def _build_copied_annotation_review_data(
    *,
    source_annotation: Any,
    target_version: str,
) -> dict[str, Any]:
    header_entities = _annotation_entities_to_dicts(
        getattr(source_annotation, "header_entities", [])
    )
    subentry_entities = _annotation_entities_to_dicts(
        getattr(source_annotation, "subentry_entities", [])
    )
    return {
        "regest_id": source_annotation.regest_id,
        "version": target_version,
        "source_version": source_annotation.version,
        "header_entities": header_entities,
        "subentry_entities": subentry_entities,
        "omitted_entity_count": 0,
        "generation_placeholder": True,
        "has_entities": bool(header_entities or subentry_entities),
        "created_at": (
            source_annotation.created_at.isoformat()
            if hasattr(source_annotation, "created_at")
            else None
        ),
    }


def _get_ner_worker_timeout_seconds() -> int:
    raw_value = os.getenv("NER_WORKER_TIMEOUT_SECONDS", "").strip()
    try:
        gta_timeout = int(float(get_kisski_timeout_seconds()))
    except Exception:
        logger.exception("Failed to resolve GTA KISSKI timeout; falling back to 360s.")
        gta_timeout = 360

    default_timeout = (
        gta_timeout * DEFAULT_NER_LLM_ATTEMPTS
        + DEFAULT_NER_WORKER_TIMEOUT_MARGIN_SECONDS
    )

    if not raw_value:
        return default_timeout

    try:
        timeout = int(raw_value)
    except ValueError:
        logger.warning(
            "Ignoring invalid NER_WORKER_TIMEOUT_SECONDS='%s'; using %ss.",
            raw_value,
            default_timeout,
        )
        return default_timeout
    if timeout <= 0:
        logger.warning(
            "Ignoring non-positive NER_WORKER_TIMEOUT_SECONDS='%s'; using %ss.",
            raw_value,
            default_timeout,
        )
        return default_timeout
    return timeout


# Deletion Helper
async def _reject_annotation_impl(
    request: AnnotationRejectRequest,
    http_request: Request,
):
    branch_context = await branch_storage.resolve_branch_context(request.branch)
    annotation_entry = await branch_storage.get_annotated_regest_by_id_and_version(
        branch_context, request.regest_id, request.version
    )
    if not annotation_entry:
        raise HTTPException(
            status_code=404,
            detail=_tr(
                http_request,
                "ner.annotation_not_found_for_review",
                regest_id=request.regest_id,
                version=request.version,
            ),
        )

    # Find and delete linked ontologies
    ont_collection = await get_collection(DB_NAME, branch_context.ontology_collection)
    linked_ontologies = await ont_collection.find(
        {
            "annotations": {
                "$elemMatch": {
                    "annotations_collection_id": str(annotation_entry.mongo_id)
                }
            }
        }
    ).to_list(length=None)

    for ont in linked_ontologies:
        success = await branch_storage.delete_ontology(branch_context, str(ont["_id"]))
        if not success:
            raise HTTPException(
                status_code=400,
                detail=_tr(
                    http_request,
                    "ner.failed_delete_linked_ontology",
                    ontology_id=str(ont["_id"]),
                ),
            )

    success = await branch_storage.delete_annotated_regest(
        branch_context, request.regest_id, request.version
    )

    if not success:
        raise HTTPException(
            status_code=400,
            detail=_tr(
                http_request,
                "ner.failed_delete_annotation",
                regest_id=request.regest_id,
                version=request.version,
            ),
        )

    return {
        "success": True,
        "message": _tr(
            http_request,
            "ner.annotations_rejected_deleted",
            regest_id=request.regest_id,
            version=request.version,
        ),
    }


def create_ner_router(*, settings: ApplicationSettings | None = None) -> APIRouter:

    router = APIRouter()
    source_settings = settings if settings is not None else ApplicationSettings()

    # NER
    # ---------------------------------------------------------------
    @router.post("/api/ner/generate")
    async def run_ner_annotation(
        request: NERRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Run NER pipeline to generate annotations for specified regests."""
        require_legacy_generation(source_settings, request.provider)
        regest_id = request.regest_ids[0] if request.regest_ids else None
        owner_user_id = str(current_user["_id"])
        branch_context = await branch_storage.resolve_branch_context(request.branch)

        try:
            if not regest_id:
                raise HTTPException(
                    status_code=400,
                    detail=_tr(http_request, "ner.no_regest_ids_provided"),
                )

            synthetic_raw_texts = None
            if request.provider == "test":
                raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
                if not raw_regest:
                    raise HTTPException(
                        status_code=404,
                        detail=_tr(http_request, "regest.not_found", regest_id=regest_id),
                    )
                synthetic_raw_texts = {regest_id: {
                    "header": raw_regest.header,
                    "subentries": list(raw_regest.subentries),
                }}

            existing = await branch_storage.get_annotated_regest_by_id_and_version(
                branch_context, regest_id, request.guideline_version
            )
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail=_tr(
                        http_request,
                        "ner.annotation_already_exists",
                        regest_id=regest_id,
                        version=request.guideline_version,
                    ),
                )

            placeholder_id = None
            dependency = build_annotation_dependency()
            try:
                placeholder_data = AnnotatedRegestCreate(
                    regest_id=regest_id,
                    version=request.guideline_version,
                    header_entities=[],
                    subentry_entities=[],
                    dependency=dependency or None,
                    **generation_placeholder_fields(),
                )
                placeholder_id = await branch_storage.add_annotated_regest(
                    branch_context, placeholder_data
                )
                if not placeholder_id:
                    raise Exception("Failed to create placeholder annotation entry")
            except Exception:
                if placeholder_id:
                    try:
                        await branch_storage.delete_annotated_regest(
                            branch_context, regest_id, request.guideline_version
                        )
                    except Exception:
                        logger.warning(
                            "Failed to rollback annotation placeholder for regest '%s' v%s after placeholder creation error.",
                            regest_id,
                            request.guideline_version,
                        )
                raise HTTPException(
                    status_code=500,
                    detail=_tr(
                        http_request, "ner.failed_create_placeholder_annotations"
                    ),
                )

            # Fetch guideline content unless the synthetic model is selected.
            guideline_content = ""
            if request.model == ANNOTATION_TEST_MODEL_NAME:
                guideline_content = "Synthetic annotation test model selected."
            else:
                try:
                    guideline_content, _ = _get_file_from_tag(
                        ONTOLOGY_REPO_NAME,
                        ANNOTATION_GUIDELINES_PATH,
                        build_scoped_tag_name(
                            branch_context.branch_slug, request.guideline_version
                        ),
                    )
                except Exception:
                    try:
                        await branch_storage.delete_annotated_regest(
                            branch_context, regest_id, request.guideline_version
                        )
                    except Exception:
                        logger.warning(
                            "Failed to rollback annotation placeholder for regest '%s' v%s after guideline fetch error.",
                            regest_id,
                            request.guideline_version,
                        )
                    raise HTTPException(
                        status_code=400,
                        detail=_tr(http_request, "ner.failed_fetch_guidelines"),
                    )

                if not guideline_content.strip():
                    try:
                        await branch_storage.delete_annotated_regest(
                            branch_context, regest_id, request.guideline_version
                        )
                    except Exception:
                        logger.warning(
                            "Failed to rollback annotation placeholder for regest '%s' v%s after empty guideline content.",
                            regest_id,
                            request.guideline_version,
                        )
                    raise HTTPException(
                        status_code=400,
                        detail=_tr(http_request, "common.guidelines_content_empty"),
                    )

            session_id = str(uuid.uuid4())
            await create_progress_session_with_start_event(
                session_id=session_id,
                kind="ner",
                owner_user_id=owner_user_id,
                step=_tr(http_request, "ner.progress.starting"),
                message=_tr(http_request, "ner.generation_started"),
                logger=logger,
            )

            # actual pipeline run in background
            async def run_pipeline_background():
                try:
                    worker_timeout_seconds = _get_ner_worker_timeout_seconds()
                    result_payload = await asyncio.wait_for(
                        submit_ner_generation(
                            {
                                "session_id": session_id,
                                "owner_user_id": owner_user_id,
                                "locale": _request_locale(http_request),
                                "model": request.model,
                                "provider": request.provider,
                                "guideline_version": request.guideline_version,
                                "guideline_content": guideline_content,
                                "regest_ids": request.regest_ids,
                                "synthetic_raw_texts": synthetic_raw_texts,
                                "min_version": request.min_version,
                                "top_n": request.top_n,
                                "example_limit": request.example_limit,
                            }
                        ),
                        timeout=worker_timeout_seconds,
                    )
                    succeeded = bool(result_payload.get("success"))
                    processed_data = result_payload.get("processed_data") or {}

                    if succeeded and processed_data:
                        try:
                            generated_entry = processed_data.get(regest_id)
                            if not generated_entry:
                                raise Exception(
                                    _tr(
                                        http_request, "ner.no_generated_data_for_regest"
                                    )
                                )
                            logger.info(
                                f"Generated entry for {regest_id}: {generated_entry}"
                            )

                            header_entities, subentry_entities = (
                                _transform_pipeline_result_to_entities(generated_entry)
                            )
                            logger.info(
                                f"Transformed header_entities: {header_entities}"
                            )
                            logger.info(
                                f"Transformed subentry_entities: {subentry_entities}"
                            )

                            updates = {
                                "header_entities": header_entities,
                                "subentry_entities": subentry_entities,
                                "dependency": dependency,
                            }

                            success = await branch_storage.update_annotated_regest(
                                branch_context,
                                regest_id,
                                request.guideline_version,
                                updates,
                            )

                            if not success:
                                raise Exception(
                                    _tr(
                                        http_request,
                                        "ner.failed_update_annotation_entry",
                                    )
                                )

                            # Store final result in progress
                            await finalize_progress_and_emit_event(
                                session_id=session_id,
                                owner_user_id=owner_user_id,
                                kind="ner",
                                step=_tr(http_request, "common.progress_complete"),
                                result_payload={
                                    "success": True,
                                    "message": _tr(
                                        http_request, "ner.generation_completed"
                                    ),
                                    "processed_count": len(processed_data),
                                    "errors": [],
                                },
                                logger=logger,
                            )

                        # Handle errors during saving generated data
                        except Exception as save_error:
                            error_message = str(save_error) or _tr(
                                http_request, "common.internal_server_error"
                            )
                            logger.exception(
                                "Failed to persist generated annotation for regest '%s' v%s: %s",
                                regest_id,
                                request.guideline_version,
                                error_message,
                            )
                            try:
                                await branch_storage.delete_annotated_regest(
                                    branch_context, regest_id, request.guideline_version
                                )
                            except Exception:
                                logger.warning(
                                    "Failed to rollback annotation placeholder for regest '%s' v%s after save error.",
                                    regest_id,
                                    request.guideline_version,
                                )
                            await finalize_progress_and_emit_event(
                                session_id=session_id,
                                owner_user_id=owner_user_id,
                                kind="ner",
                                step=_tr(http_request, "common.progress_error"),
                                result_payload={
                                    "success": False,
                                    "message": error_message,
                                    "processed_count": 0,
                                    "errors": [error_message],
                                },
                                logger=logger,
                            )

                    # Handle pipeline failure
                    else:
                        error_message = str(result_payload.get("message", "")) or _tr(
                            http_request, "ner.generation_failed"
                        )
                        if succeeded and not processed_data:
                            error_message = _tr(
                                http_request, "ner.generation_completed_without_output"
                            )
                        errors = result_payload.get("errors") or [error_message]
                        logger.error(
                            "NER pipeline failed for regest '%s' v%s: %s",
                            regest_id,
                            request.guideline_version,
                            "; ".join(str(error) for error in errors),
                        )
                        await finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=owner_user_id,
                            kind="ner",
                            step=_tr(http_request, "common.progress_error"),
                            result_payload={
                                "success": False,
                                "message": error_message,
                                "processed_count": 0,
                                "errors": errors,
                                "review_available": True,
                                "review_version": request.guideline_version,
                            },
                            logger=logger,
                        )

                except asyncio.TimeoutError:
                    timeout_seconds = _get_ner_worker_timeout_seconds()
                    error_message = (
                        "NER generation timed out after "
                        f"{timeout_seconds}s while waiting for model "
                        f"'{request.model}'."
                    )
                    logger.error(
                        "NER generation timed out for regest '%s' v%s with model '%s' after %ss.",
                        regest_id,
                        request.guideline_version,
                        request.model,
                        timeout_seconds,
                    )
                    await finalize_progress_and_emit_event(
                        session_id=session_id,
                        owner_user_id=owner_user_id,
                        kind="ner",
                        step=_tr(http_request, "common.progress_error"),
                        result_payload={
                            "success": False,
                            "message": error_message,
                            "processed_count": 0,
                            "errors": [error_message],
                            "error_code": "workflow_timeout",
                            "model": request.model,
                            "timeout_seconds": timeout_seconds,
                            "review_available": True,
                            "review_version": request.guideline_version,
                        },
                        logger=logger,
                    )

                # Handle unexpected exceptions
                except Exception as e:
                    logger.exception("Background NER pipeline error: %s", e)
                    await finalize_progress_and_emit_event(
                        session_id=session_id,
                        owner_user_id=owner_user_id,
                        kind="ner",
                        step=_tr(http_request, "common.progress_error"),
                        result_payload={
                            "success": False,
                            "message": str(e)
                            or _tr(http_request, "common.internal_server_error"),
                            "processed_count": 0,
                            "errors": [
                                str(e)
                                or _tr(http_request, "common.internal_server_error")
                            ],
                            "review_available": True,
                            "review_version": request.guideline_version,
                        },
                        logger=logger,
                    )

            # Schedule background task
            asyncio.create_task(run_pipeline_background())

            # Return immediately with session ID
            return {
                "success": True,
                "message": _tr(http_request, "ner.pipeline_started"),
                "session_id": session_id,
                "processed_count": 0,
                "errors": [],
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error starting NER pipeline: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/ner/copy-sources/{regest_id}")
    async def list_ner_copy_sources(
        regest_id: str,
        http_request: Request,
        branch: str = "main",
        target_version: str | None = None,
        current_user=Depends(get_authorized_user),
    ):
        """List accepted annotation versions that can seed a new review draft."""
        try:
            normalized_target_version = _normalize_annotation_version_for_lookup(
                target_version
            )
            branch_context = await branch_storage.resolve_branch_context(branch)
            annotations = await branch_storage.get_annotated_regests_by_regest_id(
                branch_context, regest_id
            )
            versions = []
            for annotation in annotations:
                if is_generation_placeholder_entry(annotation):
                    continue
                if (
                    normalized_target_version
                    and annotation.version == normalized_target_version
                ):
                    continue
                versions.append(
                    {
                        "version": annotation.version,
                        "created_at": (
                            annotation.created_at.isoformat()
                            if hasattr(annotation, "created_at")
                            else None
                        ),
                        "header_entity_count": len(
                            getattr(annotation, "header_entities", []) or []
                        ),
                        "subentry_entity_count": len(
                            getattr(annotation, "subentry_entities", []) or []
                        ),
                    }
                )

            versions.sort(
                key=lambda item: _annotation_version_sort_key(item["version"]),
                reverse=True,
            )
            return {
                "success": True,
                "data": {
                    "regest_id": regest_id,
                    "versions": versions,
                },
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error listing NER copy sources: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/ner/versions/{regest_id}")
    async def list_ner_versions(
        regest_id: str,
        http_request: Request,
        branch: str = "main",
        current_user=Depends(get_authorized_user),
    ):
        """List annotation versions that already exist for a regest. Placeholder
        entries are also included since .../generate excludes them as well and will
        throw an error if a generation with a placeholder is attempted."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            annotations = await branch_storage.get_annotated_regests_by_regest_id(
                branch_context, regest_id
            )
            versions = [
                {
                    "version": annotation.version,
                    "generation_placeholder": is_generation_placeholder_entry(
                        annotation
                    ),
                }
                for annotation in annotations
            ]
            versions.sort(
                key=lambda item: _annotation_version_sort_key(item["version"]),
                reverse=True,
            )
            return {
                "success": True,
                "data": {
                    "regest_id": regest_id,
                    "versions": versions,
                },
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error listing NER versions: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/ner/copy-draft")
    async def create_ner_copy_draft(
        request: AnnotationCopyDraftRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Create a target annotation draft seeded from an existing annotation version."""
        try:
            if request.source_version == request.target_version:
                raise HTTPException(
                    status_code=400,
                    detail=_tr(http_request, "ner.copy_source_target_same"),
                )

            branch_context = await branch_storage.resolve_branch_context(request.branch)
            source_annotation = (
                await branch_storage.get_annotated_regest_by_id_and_version(
                    branch_context, request.regest_id, request.source_version
                )
            )
            if not source_annotation:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(
                        http_request,
                        "ner.copy_source_not_found",
                        regest_id=request.regest_id,
                        version=request.source_version,
                    ),
                )
            if is_generation_placeholder_entry(source_annotation):
                raise HTTPException(
                    status_code=400,
                    detail=_tr(
                        http_request,
                        "ner.copy_source_is_placeholder",
                        regest_id=request.regest_id,
                        version=request.source_version,
                    ),
                )

            existing = await branch_storage.get_annotated_regest_by_id_and_version(
                branch_context, request.regest_id, request.target_version
            )
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail=_tr(
                        http_request,
                        "ner.annotation_already_exists",
                        regest_id=request.regest_id,
                        version=request.target_version,
                    ),
                )

            header_entities = _annotation_entities_to_dicts(
                getattr(source_annotation, "header_entities", [])
            )
            subentry_entities = _annotation_entities_to_dicts(
                getattr(source_annotation, "subentry_entities", [])
            )
            copy_data = AnnotatedRegestCreate(
                regest_id=request.regest_id,
                version=request.target_version,
                header_entities=header_entities,
                subentry_entities=subentry_entities,
                dependency=getattr(source_annotation, "dependency", None),
                **generation_placeholder_fields(),
            )
            try:
                copied_annotation_id = await branch_storage.add_annotated_regest(
                    branch_context, copy_data
                )
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc

            if not copied_annotation_id:
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "ner.failed_create_annotation_copy"),
                )

            return {
                "success": True,
                "message": _tr(
                    http_request,
                    "ner.copy_draft_created",
                    regest_id=request.regest_id,
                    source_version=request.source_version,
                    target_version=request.target_version,
                ),
                "data": _build_copied_annotation_review_data(
                    source_annotation=source_annotation,
                    target_version=request.target_version,
                ),
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error creating NER copy draft: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get("/api/ner/progress/{session_id}")
    async def get_ner_progress(
        session_id: str,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Get current progress for a NER generation session."""
        owner_user_id = str(current_user["_id"])
        progress = await get_progress(
            session_id=session_id, owner_user_id=owner_user_id
        )
        if not progress:
            return {
                "success": False,
                "message": _tr(http_request, "ner.session_not_found_or_completed"),
            }

        response = {
            "success": True,
            "step": progress["step"],
            "percent": progress["percent"],
        }

        # Include result if pipeline completed
        if progress.get("result") is not None:
            await warn_if_terminal_event_missing_for_completed_progress(
                session_id=session_id,
                owner_user_id=owner_user_id,
                kind=str(progress.get("kind") or "ner"),
                logger=logger,
            )
            response["result"] = progress["result"]

        return response

    @router.post("/api/ner/review")
    async def review_ner_annotation(
        request: AnnotationReviewRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Fetch generated annotations for review before accepting/rejecting."""
        try:
            # Fetch the annotation from database
            branch_context = await branch_storage.resolve_branch_context(request.branch)
            annotation_entry = (
                await branch_storage.get_annotated_regest_by_id_and_version(
                    branch_context, request.regest_id, request.version
                )
            )

            if not annotation_entry:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(
                        http_request,
                        "ner.annotation_not_found_for_review",
                        regest_id=request.regest_id,
                        version=request.version,
                    ),
                )

            raw_regest = await rg_raw.get_regest_raw_by_regest_id(request.regest_id)
            if not raw_regest:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(
                        http_request,
                        "regest.not_found",
                        regest_id=request.regest_id,
                    ),
                )

            # Normalize to 0-based indices for editor logic.
            normalized_subentry_entities = _normalize_subentry_entities(
                annotation_entry.subentry_entities,
                target_base=0,
                total_subentries=len(raw_regest.subentries),
            )
            header_entities, subentry_entities, omitted_entities = (
                infer_regest_annotation_spans(
                    header_text=raw_regest.header,
                    subentry_texts=raw_regest.subentries,
                    header_entities=annotation_entry.header_entities,
                    subentry_entities=normalized_subentry_entities,
                )
            )

            # Format the response for the review dialog
            return {
                "success": True,
                "data": {
                    "regest_id": annotation_entry.regest_id,
                    "version": annotation_entry.version,
                    "header_entities": header_entities,
                    "subentry_entities": subentry_entities,
                    "omitted_entity_count": len(omitted_entities),
                    "generation_placeholder": is_generation_placeholder_entry(
                        annotation_entry
                    ),
                    "has_entities": bool(
                        header_entities or subentry_entities
                    ),
                    "created_at": annotation_entry.created_at.isoformat(),
                },
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error reviewing NER annotation: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/ner/accept")
    async def accept_ner_annotation(
        request: AnnotationAcceptRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Accept and save modified annotations to the database."""
        try:
            # Persist normalized 0-based indices to keep pipeline/indexing consistent.
            normalized_subentry_entities = _normalize_subentry_entities(
                request.subentry_entities,
                target_base=0,
            )

            # Prepare updates
            updates = {
                "header_entities": request.header_entities,
                "subentry_entities": normalized_subentry_entities,
                **clear_generation_placeholder_fields(),
            }

            # Update the annotation in database
            branch_context = await branch_storage.resolve_branch_context(request.branch)
            success = await branch_storage.update_annotated_regest(
                branch_context, request.regest_id, request.version, updates
            )

            if not success:
                raise HTTPException(
                    status_code=400,
                    detail=_tr(
                        http_request,
                        "ner.failed_update_annotation",
                        regest_id=request.regest_id,
                        version=request.version,
                    ),
                )

            return {"success": True}

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error accepting NER annotation: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/ner/reject")
    async def reject_ner_annotation(
        request: AnnotationRejectRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Reject generated annotations (allowed for permission_level >= 1)."""
        try:
            return await _reject_annotation_impl(request, http_request)
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error rejecting NER annotation: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/ner/delete")
    async def delete_ner_annotation(
        request: AnnotationRejectRequest,
        http_request: Request,
        current_user=Depends(get_authorized_root_user),
    ):
        """Delete generated annotations (requires permission_level >= 2)."""
        try:
            return await _reject_annotation_impl(request, http_request)
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error deleting NER annotation: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    return router
