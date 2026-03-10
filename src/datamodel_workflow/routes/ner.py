import asyncio
import logging
import uuid
from typing import Callable

import requests
from fastapi import APIRouter, Depends, HTTPException

from MongoDBAPI import annotated
from MongoDBAPI.annotated import AnnotatedRegestCreate
import ner.scripts.ner_pipeline as ner_pipeline_module
from ner.scripts.ner_pipeline import PipelineResult, run_ner_pipeline

from ..annotation_entities import (
    normalize_subentry_entities as _normalize_subentry_entities,
    transform_pipeline_result_to_entities as _transform_pipeline_result_to_entities,
)
from ..api_models import (
    AnnotationAcceptRequest,
    AnnotationRejectRequest,
    AnnotationReviewRequest,
    NERRequest,
)
from ..auth import get_current_user
from ..github_io import ANNOTATION_GUIDELINES_PATH, ONTOLOGY_REPO_NAME, _get_file_from_tag
from ..progress_sessions import create_progress_session, finalize_progress, get_progress
from ..workflow_events import append_workflow_event

logger = logging.getLogger(__name__)


async def _noop_mongo_close_for_ner_pipeline():
    # NER pipeline runs in a worker thread but shares process-wide Mongo state.
    # Closing the global client here can break concurrent auth/progress requests.
    logger.warning(
        "Suppressed close_mongo_client call from NER pipeline to keep shared Mongo client alive."
    )


_NER_MONGO_CLOSE_GUARD_INSTALLED = False


def _install_ner_pipeline_mongo_close_guard():
    global _NER_MONGO_CLOSE_GUARD_INSTALLED
    if _NER_MONGO_CLOSE_GUARD_INSTALLED:
        return

    patched_count = 0
    for module_ref in (
        getattr(ner_pipeline_module, "RG_raw", None),
        getattr(ner_pipeline_module, "annotated", None),
    ):
        if module_ref is None:
            continue

        close_fn = getattr(module_ref, "close_mongo_client", None)
        if callable(close_fn) and close_fn is not _noop_mongo_close_for_ner_pipeline:
            setattr(module_ref, "close_mongo_client", _noop_mongo_close_for_ner_pipeline)
            patched_count += 1

    if patched_count:
        logger.info(
            "Installed NER pipeline Mongo close guard (patched %s close hooks).",
            patched_count,
        )
    _NER_MONGO_CLOSE_GUARD_INSTALLED = True


_install_ner_pipeline_mongo_close_guard()


async def _run_ner_pipeline_isolated(**kwargs) -> PipelineResult:
    """
    Run NER pipeline in the current event loop.
    Using a separate loop/thread breaks MongoDBAPI's global client lifecycle
    (loop-bound), which can close the shared client for concurrent requests.
    """
    return await run_ner_pipeline(**kwargs)


def create_ner_router(*, schedule_progress_update: Callable[..., None]) -> APIRouter:
    _install_ner_pipeline_mongo_close_guard()
    router = APIRouter()

    async def _finalize_progress_and_emit_event(
        *,
        session_id: str,
        owner_user_id: str,
        step: str,
        result_payload: dict,
    ) -> None:
        await finalize_progress(
            session_id=session_id,
            owner_user_id=owner_user_id,
            step=step,
            percent=1.0,
            result=result_payload,
        )
        try:
            await append_workflow_event(
                session_id=session_id,
                owner_user_id=owner_user_id,
                kind="ner",
                status="complete" if result_payload.get("success") else "error",
                payload=result_payload,
            )
        except Exception:
            logger.exception(
                "Failed to append NER workflow event for session '%s'.",
                session_id,
            )

    # NER
    # ---------------------------------------------------------------
    @router.post("/api/ner/generate")
    async def run_ner_annotation(
        request: NERRequest,
        current_user=Depends(get_current_user),
    ):
        """Run NER pipeline to generate annotations for specified regests."""
        regest_id = request.regest_ids[0] if request.regest_ids else None
        owner_user_id = str(current_user["_id"])
    
        try:
            if not regest_id:
                raise HTTPException(status_code=400, detail="No regest IDs provided for NER annotation")
            
            existing = await annotated.get_annotated_regest_by_id_and_version(regest_id, request.guideline_version)
            if existing:
                raise HTTPException(status_code=409, detail=f"Annotation for regest {regest_id} v{request.guideline_version} already exists")
              
            placeholder_id = None
            try:
                placeholder_data = AnnotatedRegestCreate(
                    regest_id=regest_id,
                    version=request.guideline_version,
                    header_entities=[],
                    subentry_entities=[],
                )
                placeholder_id = await annotated.add_annotated_regest(placeholder_data)
                if not placeholder_id:
                    raise Exception("Failed to create placeholder annotation entry")
            except Exception as e:
                if placeholder_id:
                    try:
                        await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                    except Exception: 
                        pass
                raise HTTPException(status_code=500, detail=f"Failed to create placeholder annotations: {str(e)}")
    
            # Fetch guideline content
            guideline_content = ""
            try:
                guideline_content, _ = _get_file_from_tag(
                    ONTOLOGY_REPO_NAME,
                    ANNOTATION_GUIDELINES_PATH,
                    f"v{request.guideline_version}"
                )
            except Exception as e:
                try:
                    await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                except Exception: 
                    pass
                raise HTTPException(status_code=400, detail=f"Failed to fetch guidelines: {str(e)}")
    
            if not guideline_content.strip():
                try:
                    await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                except Exception: 
                    pass
                raise HTTPException(status_code=400, detail="Guidelines content is empty")
            
            session_id = str(uuid.uuid4())
            await create_progress_session(
                session_id=session_id,
                kind="ner",
                owner_user_id=owner_user_id,
                step="initializing",
                percent=0.0,
            )
            try:
                await append_workflow_event(
                    session_id=session_id,
                    owner_user_id=owner_user_id,
                    kind="ner",
                    status="started",
                    payload={
                        "success": True,
                        "message": "NER generation started.",
                    },
                )
            except Exception:
                logger.exception(
                    "Failed to append NER start event for session '%s'.",
                    session_id,
                )
    
            progress_loop = asyncio.get_running_loop()
    
            def update_progress_callback(step: str, percent: float):
                """Callback function to update progress asynchronously."""
                schedule_progress_update(
                    session_id=session_id,
                    owner_user_id=owner_user_id,
                    step=step,
                    percent=percent,
                    target_loop=progress_loop,
                )
    
            # actual pipeline run in background
            async def run_pipeline_background():
                try:
                    result: PipelineResult = await _run_ner_pipeline_isolated(
                        model=request.model,
                        guideline_version=request.guideline_version,
                        guideline_content=guideline_content,
                        regest_ids=request.regest_ids,
                        min_version=request.min_version,
                        top_n=request.top_n,
                        example_limit=request.example_limit,
                        save_to_mongodb=False,
                        progress_callback=update_progress_callback,
                    )
    
                    if result.success and result.processed_data:
                        try:
                            generated_entry = result.processed_data.get(regest_id)
                            if not generated_entry:
                                raise Exception("No generated data for regest")
                            logger.info(f"Generated entry for {regest_id}: {generated_entry}")
                            
                            header_entities, subentry_entities = _transform_pipeline_result_to_entities(generated_entry)
                            logger.info(f"Transformed header_entities: {header_entities}")
                            logger.info(f"Transformed subentry_entities: {subentry_entities}")
    
                            updates = {
                                "header_entities": header_entities,
                                "subentry_entities": subentry_entities,
                            }
    
                            success = await annotated.update_annotated_regest(
                                regest_id,
                                request.guideline_version,
                                updates
                            )
    
                            if not success:
                                raise Exception("Failed to update annotation entry with generated data")
                            
                            # Store final result in progress
                            await _finalize_progress_and_emit_event(
                                session_id=session_id,
                                owner_user_id=owner_user_id,
                                step="Complete",
                                result_payload={
                                    "success": True,
                                    "message": result.message,
                                    "processed_count": len(result.processed_data),
                                    "errors": result.errors,
                                },
                            )
                            
                        # Handle errors during saving generated data
                        except Exception as e:
                            try:
                                await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                            except Exception: 
                                pass
                            await _finalize_progress_and_emit_event(
                                session_id=session_id,
                                owner_user_id=owner_user_id,
                                step="Error",
                                result_payload={
                                    "success": False,
                                    "message": str(e),
                                    "processed_count": 0,
                                    "errors": [str(e)],
                                },
                            )
                    
                    # Handle pipeline failure
                    elif not result.success:
                        try:
                            await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                        except Exception: 
                            pass
                        await _finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=owner_user_id,
                            step="Error",
                            result_payload={
                                "success": False,
                                "message": result.message,
                                "processed_count": 0,
                                "errors": result.errors,
                            },
                        )
                    
                # Handle unexpected exceptions
                except Exception as e:
                    logger.error(f"Background pipeline error: {e}")
                    try:
                        await annotated.delete_annotated_regest(regest_id, request.guideline_version)
                    except Exception: 
                        pass
                    await _finalize_progress_and_emit_event(
                        session_id=session_id,
                        owner_user_id=owner_user_id,
                        step="Error",
                        result_payload={
                            "success": False,
                            "message": str(e),
                            "processed_count": 0,
                            "errors": [str(e)],
                        },
                    )
    
            # Schedule background task
            asyncio.create_task(run_pipeline_background())
    
            # Return immediately with session ID
            return {
                "success": True,
                "message": "Pipeline started",
                "session_id": session_id,
                "processed_count": 0,
                "errors": [],
            }
    
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error starting NER pipeline: {e}")
            raise HTTPException(status_code=500, detail=str(e)) 
    
    @router.get("/api/ner/progress/{session_id}")
    async def get_ner_progress(
        session_id: str,
        current_user=Depends(get_current_user),
    ):
        """Get current progress for a NER generation session."""
        owner_user_id = str(current_user["_id"])
        progress = await get_progress(session_id=session_id, owner_user_id=owner_user_id)
        if not progress:
            return {
                "success": False,
                "message": "Session not found or completed"
            }
        
        response = {
            "success": True,
            "step": progress["step"],
            "percent": progress["percent"]
        }
        
        # Include result if pipeline completed
        if progress.get("result") is not None:
            response["result"] = progress["result"]
        
        return response
    
    @router.post("/api/ner/review")
    async def review_ner_annotation(
        request: AnnotationReviewRequest,
        current_user=Depends(get_current_user),
    ):
        """Fetch generated annotations for review before accepting/rejecting."""
        try:
            # Fetch the annotation from database
            annotation_entry = await annotated.get_annotated_regest_by_id_and_version(
                request.regest_id, 
                request.version
            )
            
            if not annotation_entry:
                raise HTTPException(
                    status_code=404,
                    detail=f"Annotation not found for regest_id='{request.regest_id}', version='{request.version}'"
                )
            
            # Normalize to 0-based indices for editor logic.
            normalized_subentry_entities = _normalize_subentry_entities(
                annotation_entry.subentry_entities,
                target_base=0,
            )
    
            # Format the response for the review dialog
            return {
                "success": True,
                "data": {
                    "regest_id": annotation_entry.regest_id,
                    "version": annotation_entry.version,
                    "header_entities": annotation_entry.header_entities,
                    "subentry_entities": normalized_subentry_entities,
                    "created_at": annotation_entry.created_at.isoformat(),
                }
            }
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error reviewing NER annotation: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @router.post("/api/ner/accept")
    async def accept_ner_annotation(
        request: AnnotationAcceptRequest,
        current_user=Depends(get_current_user),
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
            }
            
            # Update the annotation in database
            success = await annotated.update_annotated_regest(
                request.regest_id,
                request.version,
                updates
            )
            
            if not success:
                raise HTTPException(
                    status_code=400,
                    detail=f"Failed to update annotation for regest_id='{request.regest_id}', version='{request.version}'"
                )
            
            return {
                "success": True,
                "message": f"Annotations accepted and saved for regest {request.regest_id} v{request.version}"
            }
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error accepting NER annotation: {e}")
            raise HTTPException(status_code=500, detail=str(e))
        
    @router.post("/api/ner/reject")
    async def reject_ner_annotation(
        request: AnnotationRejectRequest,
        current_user=Depends(get_current_user),
    ):
        """Reject and delete generated annotations."""
        try:
            # Delete the annotation from database
            success = await annotated.delete_annotated_regest(
                request.regest_id,
                request.version
            )
            
            if not success:
                raise HTTPException(
                    status_code=400,
                    detail=f"Failed to delete annotation for regest_id='{request.regest_id}', version='{request.version}'"
                )
            
            return {
                "success": True,
                "message": f"Annotations rejected and deleted for regest {request.regest_id} v{request.version}"
            }
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error rejecting NER annotation: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    
    
    return router

