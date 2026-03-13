from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI import annotated, ontologies
from MongoDBAPI.annotated import AnnotatedRegestCreate
from ner.scripts.ner_pipeline import PipelineResult

from ..annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
    transform_pipeline_result_to_entities as _transform_pipeline_result_to_entities,
)
from ..api_models import E2ERunRequest
from ..auth import get_current_user
from ..background_workers import submit_ner_generation, submit_ontology_generation
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    ONTOLOGY_REPO_NAME,
    _get_file_from_tag,
    _get_processed_ontology_content,
)
from ..ontology_contracts import (
    OntologyGeneratedData,
    build_ontology_generation_request_data,
)
from ..ontology_helpers import (
    _ensure_opa_full_ontology_char_limit,
    _resolve_context_mode_policy,
)
from ..model_catalog import get_model_context_window
from ..progress_sessions import create_progress_session
from ..settings import (
    BATCH_ESTIMATED_MINUTES_PER_REGEST,
    BATCH_WARNING_REGEST_THRESHOLD,
)

logger = logging.getLogger(__name__)


def _build_annotation_review_payload(annotation_entry: Any) -> dict[str, object]:
    return {
        "success": True,
        "skipped": False,
        "data": {
            "regest_id": annotation_entry.regest_id,
            "version": annotation_entry.version,
            "header_entities": annotation_entry.header_entities,
            "subentry_entities": annotation_entry.subentry_entities,
            "created_at": annotation_entry.created_at.isoformat(),
        },
    }


def _build_existing_ontology_review_payload(existing_ontology: Any) -> dict[str, object]:
    raw_prompts = getattr(existing_ontology, "prompts", {}) or {}
    if isinstance(raw_prompts, str):
        try:
            raw_prompts = json.loads(raw_prompts)
        except json.JSONDecodeError:
            raw_prompts = {}

    generated_payload = OntologyGeneratedData.model_validate(
        {
            "explanation": getattr(existing_ontology, "explanation", ""),
            "tbox": getattr(existing_ontology, "tbox", ""),
            "abox": getattr(existing_ontology, "abox", ""),
            "prompts": raw_prompts if isinstance(raw_prompts, dict) else {},
        }
    )
    return {
        "success": True,
        "data": generated_payload.model_dump(),
    }


def create_e2e_router() -> APIRouter:
    router = APIRouter()

    @router.get("/api/workflow/e2e/config")
    async def get_e2e_workflow_config(
        current_user=Depends(get_current_user),
    ):
        return {
            "success": True,
            "batch_warning_regest_threshold": BATCH_WARNING_REGEST_THRESHOLD,
            "batch_estimated_minutes_per_regest": BATCH_ESTIMATED_MINUTES_PER_REGEST,
        }

    @router.post("/api/workflow/e2e/run")
    async def run_e2e_workflow(
        request: E2ERunRequest,
        current_user=Depends(get_current_user),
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
        ontology_context_version = request.ontology.ontology_version.strip().lstrip("v")
        include_annotations = bool(request.ontology.include_annotations)
        existing_data_policy = request.existing_data_policy

        if not regest_id:
            raise HTTPException(status_code=400, detail="regest_id is required")

        raw_regest = await rg_raw.get_regest_raw_by_regest_id(regest_id)
        if not raw_regest:
            raise HTTPException(
                status_code=404,
                detail=f"Regest with id {regest_id} not found",
            )

        annotation_session_id: str | None = None
        annotation_entry = None
        existing_annotation = None
        annotation_review_payload: dict[str, object] = {
            "success": True,
            "skipped": not include_annotations,
            "message": "Annotation stage skipped (include_annotations=false).",
            "data": None,
        }

        if include_annotations:
            existing_annotation = await annotated.get_annotated_regest_by_id_and_version(
                regest_id,
                annotation_version,
            )

        existing_ontology = await ontologies.get_ontology_by_id_and_version(
            regest_id,
            ontology_record_version,
        )

        if existing_data_policy == "reuse" and existing_ontology:
            if include_annotations and existing_annotation:
                annotation_review_payload = _build_annotation_review_payload(existing_annotation)
            elif include_annotations:
                annotation_review_payload = {
                    "success": True,
                    "skipped": True,
                    "message": "No existing annotation found for reuse.",
                    "data": None,
                }

            return {
                "success": True,
                "message": (
                    "E2E workflow skipped: existing ontology for this version "
                    "was reused."
                ),
                "regest_id": regest_id,
                "annotation_version": annotation_version if include_annotations else None,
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
                "ontology_review": _build_existing_ontology_review_payload(existing_ontology),
                "debug_output_path": None,
                "debug_output": None,
            }

        if existing_data_policy == "recreate":
            if include_annotations and existing_annotation:
                deleted_annotation = await annotated.delete_annotated_regest(
                    regest_id,
                    annotation_version,
                )
                if not deleted_annotation:
                    raise HTTPException(
                        status_code=500,
                        detail=(
                            f"Failed to delete existing annotation for regest {regest_id} "
                            f"v{annotation_version} before recreation"
                        ),
                    )
                existing_annotation = None

            if existing_ontology:
                deleted_ontology = await ontologies.delete_ontology(existing_ontology.mongo_id)
                if not deleted_ontology:
                    raise HTTPException(
                        status_code=500,
                        detail=(
                            f"Failed to delete existing ontology for regest {regest_id} "
                            f"v{ontology_record_version} before recreation"
                        ),
                    )
                existing_ontology = None

        # Annotation stage (optional)
        if include_annotations and existing_data_policy == "reuse" and existing_annotation:
            annotation_entry = existing_annotation
            normalized_subentry_entities = _normalize_subentry_entities(
                annotation_entry.subentry_entities,
                target_base=0,
                total_subentries=len(raw_regest.subentries),
            )
            annotation_review_payload = {
                "success": True,
                "skipped": True,
                "message": "Existing annotation reused.",
                "data": {
                    "regest_id": annotation_entry.regest_id,
                    "version": annotation_entry.version,
                    "header_entities": annotation_entry.header_entities,
                    "subentry_entities": normalized_subentry_entities,
                    "created_at": annotation_entry.created_at.isoformat(),
                },
            }
        elif include_annotations:
            annotation_placeholder_created = False
            try:
                annotation_placeholder_data = AnnotatedRegestCreate(
                    regest_id=regest_id,
                    version=annotation_version,
                    header_entities=[],
                    subentry_entities=[],
                )
                created_annotation_id = await annotated.add_annotated_regest(
                    annotation_placeholder_data
                )
                if not created_annotation_id:
                    raise HTTPException(
                        status_code=500,
                        detail="Failed to create placeholder annotation entry",
                    )
                annotation_placeholder_created = True

                guideline_content, _ = _get_file_from_tag(
                    ONTOLOGY_REPO_NAME,
                    ANNOTATION_GUIDELINES_PATH,
                    f"v{annotation_version}",
                )
                if not guideline_content.strip():
                    raise HTTPException(status_code=400, detail="Guidelines content is empty")

                annotation_session_id = str(uuid.uuid4())
                try:
                    await create_progress_session(
                        session_id=annotation_session_id,
                        kind="e2e-annotation",
                        owner_user_id=user_id,
                        step="Initializing...",
                        percent=0.0,
                    )
                except Exception:
                    logger.warning(
                        "Could not initialize e2e annotation progress session '%s'.",
                        annotation_session_id,
                    )
                ner_worker_payload = await submit_ner_generation(
                    {
                        "session_id": annotation_session_id,
                        "owner_user_id": user_id,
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
                        detail=pipeline_result.message or "NER generation failed",
                    )

                generated_annotation = pipeline_result.processed_data.get(regest_id)
                if not generated_annotation:
                    raise HTTPException(
                        status_code=502,
                        detail="NER generation completed without regest output",
                    )

                header_entities, subentry_entities = _transform_pipeline_result_to_entities(
                    generated_annotation
                )
                normalized_subentry_entities = _normalize_subentry_entities(
                    subentry_entities,
                    target_base=0,
                    total_subentries=len(raw_regest.subentries),
                )

                annotation_saved = await annotated.update_annotated_regest(
                    regest_id,
                    annotation_version,
                    {
                        "header_entities": header_entities,
                        "subentry_entities": normalized_subentry_entities,
                    },
                )
                if not annotation_saved:
                    raise HTTPException(
                        status_code=500,
                        detail="Failed to save generated annotation",
                    )
            except HTTPException:
                if annotation_placeholder_created:
                    try:
                        await annotated.delete_annotated_regest(regest_id, annotation_version)
                    except Exception:
                        logger.exception(
                            "Failed to rollback annotation placeholder for regest '%s' v%s",
                            regest_id,
                            annotation_version,
                        )
                raise
            except Exception as exc:
                if annotation_placeholder_created:
                    try:
                        await annotated.delete_annotated_regest(regest_id, annotation_version)
                    except Exception:
                        logger.exception(
                            "Failed to rollback annotation placeholder for regest '%s' v%s",
                            regest_id,
                            annotation_version,
                        )
                raise HTTPException(status_code=500, detail=str(exc))

            annotation_entry = await annotated.get_annotated_regest_by_id_and_version(
                regest_id,
                annotation_version,
            )
            if not annotation_entry:
                raise HTTPException(
                    status_code=500,
                    detail="Annotation disappeared after successful generation",
                )

            accepted_annotation_entities = _normalize_subentry_entities(
                annotation_entry.subentry_entities,
                target_base=0,
                total_subentries=len(raw_regest.subentries),
            )
            annotation_accepted = await annotated.update_annotated_regest(
                regest_id,
                annotation_version,
                {
                    "header_entities": annotation_entry.header_entities,
                    "subentry_entities": accepted_annotation_entities,
                },
            )
            if not annotation_accepted:
                raise HTTPException(
                    status_code=500,
                    detail="Failed to accept generated annotation",
                )

            annotation_review_payload = {
                "success": True,
                "skipped": False,
                "data": {
                    "regest_id": annotation_entry.regest_id,
                    "version": annotation_entry.version,
                    "header_entities": annotation_entry.header_entities,
                    "subentry_entities": accepted_annotation_entities,
                    "created_at": annotation_entry.created_at.isoformat(),
                },
            }

        # Ontology stage
        ontology_placeholder_id = None
        try:
            ttl_content = _get_processed_ontology_content(ontology_context_version)
            context_window_tokens, context_window_source = await get_model_context_window(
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
            )
            ontology_placeholder_id = await ontologies.add_ontology(placeholder_data)
            if not ontology_placeholder_id:
                raise HTTPException(
                    status_code=500,
                    detail="Failed to create placeholder ontology entry",
                )

            generation_request_data = build_ontology_generation_request_data(
                user_id=user_id,
                regest_id=regest_id,
                user_input=request.ontology.user_input,
                min_example_version=request.ontology.min_example_version,
                ttl_content=ttl_content,
                context_mode=context_mode_policy["effective_context_mode"],
                use_only_existing_ontology_terms=request.ontology.use_only_existing_ontology_terms,
                include_annotations=request.ontology.include_annotations,
            )

            ontology_session_id = str(uuid.uuid4())
            try:
                await create_progress_session(
                    session_id=ontology_session_id,
                    kind="e2e-ontology",
                    owner_user_id=user_id,
                    step="Initializing...",
                    percent=0.0,
                )
            except Exception:
                logger.warning(
                    "Could not initialize e2e ontology progress session '%s'.",
                    ontology_session_id,
                )
            ontology_worker_payload = await submit_ontology_generation(
                {
                    "session_id": ontology_session_id,
                    "owner_user_id": user_id,
                    "request_data": generation_request_data,
                    "model_name": request.ontology.model_name,
                }
            )

            pipeline_error = ontology_worker_payload.get("pipeline_error")
            if pipeline_error:
                raise HTTPException(status_code=502, detail=str(pipeline_error))

            generated_data = ontology_worker_payload.get("generated_data")
            if generated_data is None:
                raise HTTPException(
                    status_code=502,
                    detail="Ontology generation finished without payload",
                )

            generated_payload = OntologyGeneratedData.model_validate(generated_data)
            ontology_updates = {
                "explanation": generated_payload.explanation,
                "tbox": generated_payload.tbox,
                "abox": generated_payload.abox,
            }
            if include_annotations and annotation_entry:
                ontology_updates["annotations"] = [
                    {"annotations_collection_id": annotation_entry.mongo_id}
                ]
            ontology_saved = await ontologies.update_ontology(
                regest_id,
                ontology_record_version,
                ontology_updates,
            )
            if not ontology_saved:
                raise HTTPException(
                    status_code=500,
                    detail="Failed to save generated ontology",
                )

            ontology_entry = await ontologies.get_ontology_by_id_and_version(
                regest_id,
                ontology_record_version,
            )
            if not ontology_entry:
                raise HTTPException(
                    status_code=500,
                    detail="Ontology disappeared after successful generation",
                )

            if include_annotations and annotation_entry:
                annotation_linked = await annotated.update_annotated_regest(
                    regest_id,
                    annotation_version,
                    {"ontology": {"ontology_collection_id": ontology_entry.mongo_id}},
                )
                if not annotation_linked:
                    raise HTTPException(
                        status_code=500,
                        detail="Failed to link ontology in annotation entry",
                    )

            debug_data = {
                "timestamp": datetime.now().isoformat(),
                "annotation_version": annotation_version,
                "ontology_version": ontology_context_version,
                "user_input": request.ontology.user_input,
                "context_mode_requested": context_mode_policy["requested_context_mode"],
                "context_mode_effective": context_mode_policy["effective_context_mode"],
                "context_mode_threshold_tokens": context_mode_policy["threshold_tokens"],
                "context_mode_estimated_ontology_tokens": context_mode_policy[
                    "estimated_ontology_tokens"
                ],
                "context_mode_context_window_tokens": context_mode_policy["context_window_tokens"],
                "context_mode_context_window_source": context_mode_policy["context_window_source"],
                "context_mode_ontology_chars": ontology_chars,
                "context_mode_opa_limit_before_chars": opa_limit_adjustment["limit_before"],
                "context_mode_opa_limit_after_chars": opa_limit_adjustment["limit_after"],
                "context_mode_opa_limit_auto_raised": opa_limit_adjustment["auto_raised"],
                "include_annotations": include_annotations,
                "use_only_existing_ontology_terms": bool(
                    request.ontology.use_only_existing_ontology_terms
                ),
                "explanation": generated_payload.explanation,
                "tbox": generated_payload.tbox,
                "abox": generated_payload.abox,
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
                "message": "E2E workflow completed successfully.",
                "regest_id": regest_id,
                "annotation_version": annotation_version if include_annotations else None,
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
                "debug_output_path": debug_output_path,
                "debug_output": debug_data,
            }
        except HTTPException:
            if ontology_placeholder_id:
                try:
                    await ontologies.delete_ontology(ontology_placeholder_id)
                except Exception:
                    logger.exception(
                        "Failed to rollback ontology placeholder for regest '%s' v%s",
                        regest_id,
                        ontology_record_version,
                    )
            raise
        except Exception as exc:
            if ontology_placeholder_id:
                try:
                    await ontologies.delete_ontology(ontology_placeholder_id)
                except Exception:
                    logger.exception(
                        "Failed to rollback ontology placeholder for regest '%s' v%s",
                        regest_id,
                        ontology_record_version,
                    )
            raise HTTPException(status_code=500, detail=str(exc))

    return router
