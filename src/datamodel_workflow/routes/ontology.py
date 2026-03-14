import asyncio
import json
import logging
import os
import sys
import uuid
from datetime import date, datetime
from typing import Any, Callable, Dict, Optional

import requests
from fastapi import APIRouter, Depends, HTTPException, Request

from MongoDBAPI import RG_raw as rg_raw
from MongoDBAPI import annotated, ontologies

from ..annotation_entities import normalize_subentry_entities as _normalize_subentry_entities
from ..api_models import (
    OntologyAcceptRequest,
    OntologyGenerateRequest,
    OntologyRejectRequest,
    OntologyReviewRequest,
    OntologyReviewResponse,
    OntologyTboxDiffRequest,
    OntologyUploadRequest,
)
from ..auth import get_current_user
from ..background_workers import submit_ontology_generation
from ..env_utils import parse_positive_int
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    CHANGELOG_FILE,
    ONTOLOGY_REPO_NAME,
    ONTOLOGY_TTL_PROCESSED,
    ONTOLOGY_TTL_RAW,
    VERSION_FILE,
    _get_file_from_branch,
    _get_file_from_tag,
    _get_file_sha,
    _get_github_tags,
    _get_processed_ontology_content,
    _invalidate_cache_urls,
    _put_github_file,
    create_tag_ref,
    get_head_commit_sha,
)
from ..ontology_contracts import (
    OntologyGenerateStartResponse,
    OntologyGeneratedData,
    OntologyGenerationTerminalResult,
    OntologyProgressResponse,
    build_ontology_generation_request_data,
)
from ..ontology_helpers import (
    CONTEXT_MODE_FULL_ONTOLOGY,
    _build_tbox_diff,
    _ensure_opa_full_ontology_char_limit,
    _resolve_context_mode_policy,
)
from ..model_catalog import build_model_catalog, get_model_context_window
from ..progress_sessions import create_progress_session, finalize_progress, get_progress
from ..workflow_events import append_workflow_event
from ..i18n import request_locale as _request_locale
from ..i18n import tr as _tr

from rg_ontology_processor import process_ttl_content
from rg_ontology_processor.generate_annotation_guidelines import generate_guidelines_from_string

logger = logging.getLogger(__name__)

DEFAULT_ONTOLOGY_WORKER_TIMEOUT_SECONDS = 20 * 60


def _get_ontology_worker_timeout_seconds() -> int:
    return parse_positive_int(
        os.getenv("ONTOLOGY_WORKER_TIMEOUT_SECONDS"),
        DEFAULT_ONTOLOGY_WORKER_TIMEOUT_SECONDS,
    )


def _load_prompts_from_debug_output(regest_id: str, version: str) -> dict[str, str]:
    debug_path = os.path.join(
        "debug_output",
        f"debug_ontology_{regest_id}_v{version}.json",
    )
    if not os.path.exists(debug_path):
        return {}
    try:
        with open(debug_path, "r", encoding="utf-8") as debug_file:
            payload = json.load(debug_file)
        prompts = payload.get("prompts")
        if isinstance(prompts, dict):
            return {
                "system": str(prompts.get("system") or ""),
                "user": str(prompts.get("user") or ""),
            }
    except Exception:
        logger.warning("Could not read prompts from debug output '%s'.", debug_path)
    return {}


def _build_generated_data_from_ontology_entry(ontology_entry: Any) -> OntologyGeneratedData:
    """Normalize ontology DB entry into the shared generated-data contract."""
    raw_prompts = getattr(ontology_entry, "prompts", None)
    if raw_prompts is None and isinstance(ontology_entry, dict):
        raw_prompts = ontology_entry.get("prompts")

    # Backward-compatible guard: tolerate stringified prompt payloads.
    if isinstance(raw_prompts, str):
        try:
            raw_prompts = json.loads(raw_prompts)
        except json.JSONDecodeError:
            raw_prompts = {}

    if not raw_prompts:
        regest_id = getattr(ontology_entry, "regest_id", "")
        version = getattr(ontology_entry, "version", "")
        if regest_id and version:
            raw_prompts = _load_prompts_from_debug_output(regest_id, version)

    return OntologyGeneratedData.model_validate(
        {
            "explanation": getattr(ontology_entry, "explanation", "")
            if not isinstance(ontology_entry, dict)
            else ontology_entry.get("explanation", ""),
            "tbox": getattr(ontology_entry, "tbox", "")
            if not isinstance(ontology_entry, dict)
            else ontology_entry.get("tbox", ""),
            "abox": getattr(ontology_entry, "abox", "")
            if not isinstance(ontology_entry, dict)
            else ontology_entry.get("abox", ""),
            "prompts": raw_prompts or {},
        }
    )


def create_ontology_router(
    *,
    schedule_progress_update: Callable[..., None],
) -> APIRouter:
    router = APIRouter()

    async def _finalize_progress_and_emit_event(
        *,
        session_id: str,
        owner_user_id: str,
        kind: str,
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
                kind=kind,
                status="complete" if result_payload.get("success") else "error",
                payload=result_payload,
            )
        except Exception:
            logger.exception(
                "Failed to append ontology workflow event for session '%s' (kind=%s).",
                session_id,
                kind,
            )

    # Ontology versioning
    # ---------------------------------------------------------------
    @router.get("/api/github_ontology/tags")
    async def get_ontology_tags(
        http_request: Request,
        current_user=Depends(get_current_user)
    ):
        """Get all available tags from the Ontology-Development repository."""
        try:
            tag_list = _get_github_tags(ONTOLOGY_REPO_NAME)
            return {"success": True, "tags": tag_list}
        except requests.RequestException as e:
            logger.error(f"Error fetching ontology tags from GitHub: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_tags"),
            )
    
    @router.get("/api/github_ontology/files/{tag}")
    async def get_ontology_files(
        tag,
        http_request: Request,
        current_user=Depends(get_current_user)
    ):
        """Get ttl file (raw and processed) from a tag/version."""
        try:
            files = {}
            file_paths = [
                ("ttl_raw", ONTOLOGY_TTL_RAW),
                ("ttl_processed", ONTOLOGY_TTL_PROCESSED),
            ]
            
            for file_key, file_path in file_paths:
                try:
                    content, commit_sha = _get_file_from_tag(ONTOLOGY_REPO_NAME, file_path, tag)
                    files[file_key] = {
                        "content": content,
                        "path": file_path,
                        "commit_sha": commit_sha,
                    }
                except requests.RequestException as e:
                    logger.warning(f"Warning: Could not fetch {file_path}: {e}")
                    files[file_key] = None
            
            return {
                "success": True,
                "version": tag,
                "files": files,
            }
        
        except requests.RequestException as e:
            logger.error(f"Error fetching ontology files from GitHub: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            )
    
    # Ontology generation
    # ---------------------------------------------------------------
    @router.post("/api/github_ontology/upload")
    async def upload_ontology_files(
        payload: OntologyUploadRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """
        Upload and process ttl ontology file.
        Processes it using uuid_to_label and pushes to the Ontology-Development repository.
        Also auto-generates annotation guidelines from the processed ontology.
        
        Args:
            payload: Contains raw content, version, and changelog entry
            current_user: Authenticated user
        
        Returns:
            Success response with file paths and commit SHA
        """
        try:
            prefix = payload.commit_prefix or "[RELEASE]"
            ver = payload.version
    
            logger.info(f"Processing ontology file for version {ver}...")
            
            logger.info(f"  Processing TTL content...")
            processed_ttl_content = process_ttl_content(payload.ttl_content)
    
            logger.info("Generating annotation guidelines from ontology...")
            try:
                guidelines_content = generate_guidelines_from_string(processed_ttl_content, ver)
            except Exception as e:
                logger.error(f"Failed to generate guidelines: {e}")
                raise HTTPException(
                    status_code=500,
                    detail=_tr(
                        http_request,
                        "ontology.failed_generate_annotation_guidelines",
                    ),
                )
    
            logger.info(f"Uploading raw file...")
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                ONTOLOGY_TTL_RAW,
                payload.ttl_content,
                f"{prefix} add raw TTL {ver}",
                _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_RAW),
            )
    
            logger.info(f"Uploading processed file...")
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                ONTOLOGY_TTL_PROCESSED,
                processed_ttl_content,
                f"{prefix} update processed TTL to {ver}",
                _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED),
            )
    
            logger.info("Uploading annotation guidelines...")
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                ANNOTATION_GUIDELINES_PATH,
                guidelines_content,
                f"{prefix} auto-generate guidelines for {ver}",
                _get_file_sha(ONTOLOGY_REPO_NAME, ANNOTATION_GUIDELINES_PATH),
            )
    
            logger.info(f"Updating version file...")
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                VERSION_FILE,
                ver + "\n",
                f"{prefix} bump VERSION to {ver}",
                _get_file_sha(ONTOLOGY_REPO_NAME, VERSION_FILE),
            )
    
            logger.info(f"Updating changelog...")
            try:
                old_changelog_content, _ = _get_file_from_branch(ONTOLOGY_REPO_NAME, CHANGELOG_FILE, "main")
            except Exception as e:
                logger.warning(f"Warning: Could not fetch existing changelog: {e}")
                old_changelog_content = ""
    
            today = date.today().strftime("%Y-%m-%d")
            new_entry = f"## {ver} ({today})\n{payload.changelog_entry}\n\n"
            new_changelog_content = new_entry + old_changelog_content
    
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                CHANGELOG_FILE,
                new_changelog_content,
                f"{prefix} update changelog for {ver}",
                _get_file_sha(ONTOLOGY_REPO_NAME, CHANGELOG_FILE),
            )
    
            # Create tag
            logger.info(f"Creating tag v{ver}...")
            commit_sha = get_head_commit_sha(ONTOLOGY_REPO_NAME, "main")
    
            tag_name = f"v{ver}"
            create_tag_ref(ONTOLOGY_REPO_NAME, tag_name, commit_sha)
    
            # Invalidate cache
            _invalidate_cache_urls(
                ONTOLOGY_REPO_NAME,
                [
                    ONTOLOGY_TTL_RAW,
                    ONTOLOGY_TTL_PROCESSED,
                    ANNOTATION_GUIDELINES_PATH,
                    VERSION_FILE,
                    CHANGELOG_FILE,
                ],
                tag_name,
            )
    
            return {
                "success": True,
                "version": ver,
                "tag": tag_name,
                "commit": commit_sha,
                "files": {
                    "raw_ttl": ONTOLOGY_TTL_RAW,
                    "processed_ttl": ONTOLOGY_TTL_PROCESSED,
                    "guidelines": ANNOTATION_GUIDELINES_PATH,
                },
                "message": _tr(http_request, "ontology.upload_success", version=ver),
            }
    
        except requests.RequestException as e:
            logger.error(f"Error uploading ontology files: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
        except Exception as e:
            logger.error(f"Error processing ontology files: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
    
    @router.get("/api/ontology/context-mode-capabilities")
    async def get_ontology_context_mode_capabilities(
        model_name: str,
        ontology_version: str,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Return whether full ontology context is allowed for the selected model/version."""
        try:
            ttl_content = _get_processed_ontology_content(ontology_version)
        except Exception as e:
            logger.warning(
                "Could not fetch ontology content for context capability check (version=%s, model=%s): %s",
                ontology_version,
                model_name,
                e,
            )
            return {
                "success": False,
                "message": _tr(http_request, "ontology.failed_load_content"),
            }
    
        context_window_tokens, context_window_source = await get_model_context_window(
            model_name,
            prefer_live=True,
        )

        policy = _resolve_context_mode_policy(
            requested_context_mode=CONTEXT_MODE_FULL_ONTOLOGY,
            model_name=model_name,
            ttl_content=ttl_content,
            context_window_override=context_window_tokens,
            context_window_source_override=context_window_source,
        )
    
        return {
            "success": True,
            "model_name": model_name,
            "ontology_version": ontology_version,
            "can_use_full_ontology": policy["can_use_full_ontology"],
            "estimated_ontology_tokens": policy["estimated_ontology_tokens"],
            "threshold_tokens": policy["threshold_tokens"],
            "context_window_tokens": policy["context_window_tokens"],
            "context_window_source": policy["context_window_source"],
            "token_count_source": policy["token_count_source"],
            "context_exceeded": policy["context_exceeded"],
            "show_overflow_warning": policy["show_overflow_warning"],
            "overflow_warning_message": policy["overflow_warning_message"],
        }

    @router.get("/api/models/catalog")
    async def get_model_catalog(
        use_case: str = "general",
        http_request: Request | None = None,
        current_user=Depends(get_current_user),
    ):
        """Return GTA-backed model catalog + capabilities for frontend model selection."""
        try:
            payload = await build_model_catalog(
                use_case=use_case,
                prefer_live_capabilities=False,
            )
            return {"success": True, **payload}
        except Exception as e:
            logger.exception("Failed to build model catalog for use_case='%s'.", use_case)
            return {
                "success": False,
                "message": _tr(http_request, "ontology.failed_load_model_catalog"),
                "use_case": use_case,
                "default_model": None,
                "models": [],
            }
    
    
    @router.post("/api/ontology/generate", response_model=OntologyGenerateStartResponse)
    async def generate_ontology(
        request: OntologyGenerateRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Generate ontology snippet using AI pipeline."""
        regest_id = request.regest_id
        version = request.version
        annotation_version = (request.annotation_version or "").strip()
        ontology_version = request.ontology_version
        include_annotations = bool(request.include_annotations)
        user_id = str(current_user["_id"])
        placeholder_id = None
        worker_timeout_seconds = _get_ontology_worker_timeout_seconds()

        logger.info(
            "Starting ontology generation request regest_id=%s version=%s include_annotations=%s model=%s context_mode=%s timeout_s=%s",
            regest_id,
            version,
            include_annotations,
            request.model_name,
            request.context_mode,
            worker_timeout_seconds,
        )
        
        try:
            # Validate regest exists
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

                # Validate annotation exists
                annotation = await annotated.get_annotated_regest_by_id_and_version(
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

                # Ensure annotation subentry indices are 0-based before OPA prompt generation.
                normalized_subentry_entities = _normalize_subentry_entities(
                    annotation.subentry_entities,
                    target_base=0,
                    total_subentries=len(raw_regest.subentries),
                )
                normalize_success = await annotated.update_annotated_regest(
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
            
            # Check for existing ontology
            existing = await ontologies.get_ontology_by_id_and_version(regest_id, version)
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail=_tr(
                        http_request,
                        "ontology.already_exists_or_generating",
                        regest_id=regest_id,
                        version=version,
                    ),
                )
            
            # Fetch Context Ontology from Git for RAG
            ttl_content = ""
            try:
                logger.info(
                    "Fetching ontology context from %s/%s...",
                    ONTOLOGY_REPO_NAME,
                    ONTOLOGY_TTL_PROCESSED,
                )
                ttl_content = _get_processed_ontology_content(ontology_version)
                if ttl_content:
                    logger.debug(
                        "DEBUG: Successfully fetched ontology content. Length: %s chars",
                        len(ttl_content),
                    )
                else:
                    logger.debug("DEBUG: Fetched ontology content was empty")
            except Exception as e:
                logger.warning(f"Warning: Could not fetch ontology for RAG context: {e}")
    
            context_window_tokens, context_window_source = await get_model_context_window(
                request.model_name,
                prefer_live=True,
            )

            context_mode_policy = _resolve_context_mode_policy(
                requested_context_mode=request.context_mode,
                model_name=request.model_name,
                ttl_content=ttl_content,
                context_window_override=context_window_tokens,
                context_window_source_override=context_window_source,
            )
            ontology_chars = len(ttl_content or "")
            opa_limit_adjustment = _ensure_opa_full_ontology_char_limit(
                requested_context_mode=request.context_mode,
                ontology_chars=ontology_chars,
            )
            
            # Create placeholder entry to lock regest
            try:
                ontology_name = f"Ontology for Regest {regest_id} v{version}"
                placeholder_data = ontologies.OntologyCreate(
                    regest_id=regest_id,
                    ontology_name=ontology_name,
                    explanation="",
                    tbox="",
                    abox="",
                    creator_id=user_id,
                    version=version,
                    annotations=[]
                )
                placeholder_id = await ontologies.add_ontology(placeholder_data)
                if not placeholder_id:
                    raise Exception(_tr(http_request, "ontology.failed_create_placeholder_entry"))
            except Exception as e:
                if placeholder_id:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception: 
                        pass
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "ontology.failed_create_placeholder"),
                )
    
            session_id = str(uuid.uuid4())
            await create_progress_session(
                session_id=session_id,
                kind="ontology",
                owner_user_id=user_id,
                step=_tr(http_request, "ontologyGen.progress.starting"),
                percent=0.0,
            )
            try:
                await append_workflow_event(
                    session_id=session_id,
                    owner_user_id=user_id,
                    kind="ontology",
                    status="started",
                    payload={
                        "success": True,
                        "message": _tr(http_request, "ontology.generation_started"),
                    },
                )
            except Exception:
                logger.exception(
                    "Failed to append ontology start event for session '%s'.",
                    session_id,
                )
             
            # Run pipeline in background
            async def run_ontology_pipeline_background():
                try:
                    generation_request_data = build_ontology_generation_request_data(
                        user_id=user_id,
                        regest_id=regest_id,
                        user_input=request.user_input,
                        min_example_version=request.min_example_version,
                        ttl_content=ttl_content,
                        context_mode=context_mode_policy["effective_context_mode"],
                        use_only_existing_ontology_terms=request.use_only_existing_ontology_terms,
                        include_annotations=request.include_annotations,
                    )
                    try:
                        worker_result = await asyncio.wait_for(
                            submit_ontology_generation(
                                {
                                    "session_id": session_id,
                                    "owner_user_id": user_id,
                                    "request_data": generation_request_data,
                                    "model_name": request.model_name,
                                    "locale": _request_locale(http_request),
                                }
                            ),
                            timeout=worker_timeout_seconds,
                        )
                    except asyncio.TimeoutError as exc:
                        raise RuntimeError(
                            "Background ontology worker timed out after "
                            f"{worker_timeout_seconds}s."
                        ) from exc
                    generated_data = worker_result.get("generated_data")
                    pipeline_error = worker_result.get("pipeline_error")
                    if pipeline_error:
                        try:
                            await ontologies.delete_ontology(placeholder_id)
                        except Exception:
                            pass
                        await _finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            step=_tr(http_request, "common.progress_error"),
                            result_payload={
                                "success": False,
                                "message": pipeline_error,
                            },
                        )
                        return
                    if generated_data is None:
                        try:
                            await ontologies.delete_ontology(placeholder_id)
                        except Exception:
                            pass
                        await _finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            step=_tr(http_request, "common.progress_error"),
                            result_payload={
                                "success": False,
                                "message": _tr(
                                    http_request,
                                    "ontology.generation_finished_without_payload",
                                ),
                            },
                        )
                        return
                    generated_payload = OntologyGeneratedData.model_validate(generated_data)
                    
                    # Update ontology with generated data
                    try:
                        updates = {
                            "explanation": generated_payload.explanation,
                            "tbox": generated_payload.tbox,
                            "abox": generated_payload.abox,
                        }
                        
                        success = await ontologies.update_ontology(regest_id, version, updates)
                        if not success:
                            raise Exception("Failed to update ontology entry with generated data")
                        
                        await _finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            step=_tr(http_request, "common.progress_complete"),
                            result_payload={
                                "success": True,
                                "message": _tr(
                                    http_request,
                                    "ontology.generated_for_regest",
                                    regest_id=regest_id,
                                    version=version,
                                ),
                                "data": generated_payload.model_dump(),
                                "ontology_id": str(placeholder_id),
                            },
                        )
    
                        # DEBUG: store the data in a file for inspection
                        debug_output_path = f"debug_ontology_{regest_id}_v{version}.json"
                        debug_dir = "debug_output"
                        if not os.path.exists(debug_dir):
                            os.makedirs(debug_dir)
                        debug_output_path = os.path.join(debug_dir, f"debug_ontology_{regest_id}_v{version}.json")
                        
                        debug_data = {
                            "timestamp": datetime.now().isoformat(),
                            "annotation_version": annotation_version,
                            "ontology_version": ontology_version,
                            "user_input": request.user_input,
                            "context_mode_requested": context_mode_policy["requested_context_mode"],
                            "context_mode_effective": context_mode_policy["effective_context_mode"],
                            "context_mode_threshold_tokens": context_mode_policy["threshold_tokens"],
                            "context_mode_estimated_ontology_tokens": context_mode_policy["estimated_ontology_tokens"],
                            "context_mode_ontology_chars": ontology_chars,
                            "context_mode_opa_limit_before_chars": opa_limit_adjustment["limit_before"],
                            "context_mode_opa_limit_after_chars": opa_limit_adjustment["limit_after"],
                            "context_mode_opa_limit_auto_raised": opa_limit_adjustment["auto_raised"],
                            "include_annotations": include_annotations,
                            "use_only_existing_ontology_terms": bool(request.use_only_existing_ontology_terms),
                            "explanation": generated_payload.explanation,
                            "tbox": generated_payload.tbox,
                            "abox": generated_payload.abox,
                            "prompts": generated_payload.prompts.model_dump(),
                        }
                        with open(debug_output_path, "w", encoding='utf-8') as debug_file:
                            json.dump(debug_data, debug_file, indent=2, ensure_ascii=False)
                        logger.info(f"Debug data written to: {debug_output_path}")
    
                    # Handle save errors   
                    except Exception as e:
                        try:
                            await ontologies.delete_ontology(placeholder_id)
                        except Exception:
                            pass
                        await _finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            step=_tr(http_request, "common.progress_error"),
                            result_payload={
                                "success": False,
                                "message": _tr(
                                    http_request,
                                    "ontology.failed_save_generated",
                                ),
                            },
                        )
                        
                except Exception as e:
                    logger.error(f"Background ontology pipeline error: {e}")
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    await _finalize_progress_and_emit_event(
                        session_id=session_id,
                        owner_user_id=user_id,
                        kind="ontology",
                        step=_tr(http_request, "common.progress_error"),
                        result_payload={
                            "success": False,
                            "message": _tr(http_request, "common.internal_server_error"),
                        },
                    )
    
            asyncio.create_task(run_ontology_pipeline_background())
    
            # Return immediately with session ID
            return OntologyGenerateStartResponse(
                success=True,
                message=_tr(http_request, "ontology.generation_started"),
                session_id=session_id,
                ontology_id=str(placeholder_id),
                include_annotations=include_annotations,
                use_only_existing_ontology_terms=bool(request.use_only_existing_ontology_terms),
                context_mode_requested=context_mode_policy["requested_context_mode"],
                context_mode_effective=context_mode_policy["effective_context_mode"],
                context_mode_threshold_tokens=context_mode_policy["threshold_tokens"],
                context_mode_estimated_ontology_tokens=context_mode_policy["estimated_ontology_tokens"],
                context_mode_context_window_tokens=context_mode_policy["context_window_tokens"],
                context_mode_context_window_source=context_mode_policy["context_window_source"],
                context_mode_token_count_source=context_mode_policy["token_count_source"],
                context_mode_context_exceeded=context_mode_policy["context_exceeded"],
                context_mode_show_overflow_warning=context_mode_policy["show_overflow_warning"],
            )
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error starting ontology generation: {e}")
            if placeholder_id:
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception: 
                    pass
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
    
    @router.get("/api/ontology/progress/{session_id}", response_model=OntologyProgressResponse)
    async def get_ontology_progress(
        session_id: str,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Get current progress for an ontology generation session."""
        owner_user_id = str(current_user["_id"])
        progress = await get_progress(session_id=session_id, owner_user_id=owner_user_id)
        if not progress:
            return OntologyProgressResponse(
                success=False,
                message=_tr(http_request, "ontology.session_not_found_or_expired"),
            )
    
        terminal_result = None
        if progress.get("result") is not None:
            try:
                terminal_result = OntologyGenerationTerminalResult.model_validate(progress["result"])
            except Exception:
                logger.warning(
                    "Ontology progress session '%s' contains invalid terminal result payload.",
                    session_id,
                )
    
        return OntologyProgressResponse(
            success=True,
            step=progress["step"],
            percent=progress["percent"],
            result=terminal_result,
        )
    
    @router.post("/api/ontology/generate_test")
    async def generate_ontology_test(
        request: OntologyGenerateRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """
        Test endpoint that generates a dummy ontology without calling the AI pipeline.
        Useful for efficient testing of the frontend and database operations.
        Uses session tracking like the real /generate endpoint.
        """
        regest_id = request.regest_id
        version = request.version
        annotation_version = (request.annotation_version or "").strip()
        include_annotations = bool(request.include_annotations)
        user_id = str(current_user["_id"])

        placeholder_id = None
        
        try:
            # Validate regest exists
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
                annotation = await annotated.get_annotated_regest_by_id_and_version(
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
            
            # Check for existing ontology
            existing = await ontologies.get_ontology_by_id_and_version(regest_id, version)
            if existing:
                raise HTTPException(
                    status_code=409,
                    detail=_tr(
                        http_request,
                        "ontology.already_exists",
                        regest_id=regest_id,
                        version=version,
                    ),
                )
            
            # Create placeholder entry to lock regest
            try:
                ontology_name = f"Test Ontology for Regest {regest_id} v{version}"
                placeholder_data = ontologies.OntologyCreate(
                    regest_id=regest_id,
                    ontology_name=ontology_name,
                    explanation="",
                    tbox="",
                    abox="",
                    creator_id=user_id,
                    version=version,
                    annotations=[]
                )
                placeholder_id = await ontologies.add_ontology(placeholder_data)
                if not placeholder_id:
                    raise Exception(_tr(http_request, "ontology.failed_create_placeholder_entry"))
            except Exception as e:
                if placeholder_id:
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception: 
                        pass
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "ontology.failed_create_placeholder"),
                )
    
            session_id = str(uuid.uuid4())
            await create_progress_session(
                session_id=session_id,
                kind="ontology-test",
                owner_user_id=user_id,
                step=_tr(http_request, "ontologyGen.progress.starting"),
                percent=0.0,
            )
            try:
                await append_workflow_event(
                    session_id=session_id,
                    owner_user_id=user_id,
                    kind="ontology-test",
                    status="started",
                    payload={
                        "success": True,
                        "message": _tr(http_request, "ontology.test_generation_started"),
                    },
                )
            except Exception:
                logger.exception(
                    "Failed to append ontology-test start event for session '%s'.",
                    session_id,
                )
    
            progress_loop = asyncio.get_running_loop()
    
            def update_progress_callback(step: str, percent: float):
                """Callback function to update progress asynchronously."""
                schedule_progress_update(
                    session_id=session_id,
                    owner_user_id=user_id,
                    step=step,
                    percent=percent,
                    target_loop=progress_loop,
                )
            
            async def run_test_ontology_background():
                try:
                    update_progress_callback(_tr(http_request, "ontology.test_loading_data"), 0.2)
                    
                    # Simulate some work
                    await asyncio.sleep(0.5)
                    
                    update_progress_callback(_tr(http_request, "ontology.test_generating_dummy"), 0.5)
                    
                    dummy_explanation = f"Test ontology explanation for regest {regest_id}"
                    dummy_tbox = """
            @prefix : <http://example.org/test#> .
            @prefix owl: <http://www.w3.org/2002/07/owl#> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            
            :TestEntity a owl:Class ;
                rdfs:label "Test Entity" ;
                rdfs:comment "A test entity for ontology generation" .
                
            :hasProperty a owl:ObjectProperty ;
                rdfs:domain :TestEntity ;
                rdfs:range :TestValue .
            """
                    
                    dummy_abox = """
            @prefix : <http://example.org/test#> .
            
            :instance1 a :TestEntity ;
                :hasProperty :value1 .
            """
                    
                    update_progress_callback(_tr(http_request, "ontology.test_saving_database"), 0.75)
                    
                    # Update ontology with dummy data
                    try:
                        updates = {
                            "explanation": dummy_explanation,
                            "tbox": dummy_tbox,
                            "abox": dummy_abox,
                        }
                        if include_annotations and annotation:
                            updates["annotations"] = [
                                {"annotations_collection_id": annotation.mongo_id}
                            ]
                        
                        success = await ontologies.update_ontology(regest_id, version, updates)
                        if not success:
                            raise Exception(_tr(http_request, "ontology.failed_update_dummy_entry"))
                        
                        # Get updated ontology entry
                        ontology_entry = await ontologies.get_ontology_by_id_and_version(
                            regest_id,
                            version
                        )
    
                        if include_annotations and annotation and ontology_entry:
                            update_progress_callback(_tr(http_request, "ontology.test_linking_annotation"), 0.9)
                            annotation_updates = {
                                "ontology": {"ontology_collection_id": ontology_entry.mongo_id}
                            }
                            annotation_updated_success = await annotated.update_annotated_regest(
                                regest_id,
                                annotation_version,
                                annotation_updates
                            )

                            if not annotation_updated_success:
                                raise Exception(_tr(http_request, "ontology.failed_link_annotation_entry"))
                        
                        # Store final result in progress
                        await _finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology-test",
                            step=_tr(http_request, "common.progress_complete"),
                            result_payload={
                                "success": True,
                                "message": _tr(
                                    http_request,
                                    "ontology.test_generated_for_regest",
                                    regest_id=regest_id,
                                    version=version,
                                ),
                                "data": {
                                    "explanation": dummy_explanation,
                                    "tbox": dummy_tbox,
                                    "abox": dummy_abox,
                                },
                                "ontology_id": placeholder_id,
                            },
                        )
                    
                    # Handle save errors   
                    except Exception as e:
                        try:
                            await ontologies.delete_ontology(placeholder_id)
                        except Exception:
                            pass
                        await _finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology-test",
                            step=_tr(http_request, "common.progress_error"),
                            result_payload={
                                "success": False,
                                "message": _tr(http_request, "ontology.failed_save_test"),
                            },
                        )
                        
                except Exception as e:
                    print(f"Background test ontology error: {e}", file=sys.stderr)
                    try:
                        await ontologies.delete_ontology(placeholder_id)
                    except Exception:
                        pass
                    await _finalize_progress_and_emit_event(
                        session_id=session_id,
                        owner_user_id=user_id,
                        kind="ontology-test",
                        step=_tr(http_request, "common.progress_error"),
                        result_payload={
                            "success": False,
                            "message": _tr(http_request, "common.internal_server_error"),
                        },
                    )
    
            asyncio.create_task(run_test_ontology_background())
    
            # Return immediately with session ID
            return {
                "success": True,
                "message": _tr(http_request, "ontology.test_generation_started"),
                "session_id": session_id,
                "ontology_id": placeholder_id,
                "include_annotations": include_annotations,
            }
        
        except HTTPException:
            raise
        except Exception as e:
            print(f"Error starting test ontology generation: {e}", file=sys.stderr)
            if placeholder_id:
                try:
                    await ontologies.delete_ontology(placeholder_id)
                except Exception: 
                    pass
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
        
    @router.post("/api/ontology/review", response_model=OntologyReviewResponse)
    async def review_ontology(
        request: OntologyReviewRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Fetch generated ontology for review before accepting/rejecting."""
        try:
            # Fetch the ontology from database
            ontology_entry = await ontologies.get_ontology_by_id_and_version(
                request.regest_id,
                request.version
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
            
            generated_payload = _build_generated_data_from_ontology_entry(ontology_entry)

            # Return shared contract shape used by progress terminal payload.
            return OntologyReviewResponse(success=True, data=generated_payload)
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error reviewing ontology: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
    
    
    @router.post("/api/ontology/tbox-diff")
    async def ontology_tbox_diff(
        request: OntologyTboxDiffRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Compare review TBox against base ontology TBox from processed ontology file."""
        try:
            ontology_entry = await ontologies.get_ontology_by_id_and_version(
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
    
            candidate_tbox = (request.tbox or "").strip() or str(ontology_entry.tbox or "").strip()
            if not candidate_tbox:
                raise HTTPException(
                    status_code=400,
                    detail=_tr(http_request, "ontology.no_candidate_tbox_content"),
                )
    
            selected_ontology_version = (request.ontology_version or request.version or "").strip()
            if not selected_ontology_version:
                raise HTTPException(status_code=400, detail=_tr(http_request, "ontology.version_missing"))
    
            tag = selected_ontology_version if selected_ontology_version.startswith("v") else f"v{selected_ontology_version}"
            base_ttl, _ = _get_file_from_tag(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED, tag)
            diff_payload = _build_tbox_diff(base_ttl=base_ttl, candidate_ttl=candidate_tbox)
    
            return {
                "success": True,
                "data": {
                    "regest_id": request.regest_id,
                    "version": request.version,
                    "ontology_version": selected_ontology_version.lstrip("v"),
                    **diff_payload,
                },
            }
    
        except HTTPException:
            raise
        except ValueError as e:
            return {
                "success": False,
                "message": _tr(http_request, "ontology.tbox_diff_failed"),
                "data": None,
            }
        except requests.RequestException as e:
            logger.error(f"Error loading base ontology for TBox diff: {e}")
            raise HTTPException(
                status_code=502,
                detail=_tr(
                    http_request,
                    "ontology.could_not_load_base_version",
                    version=request.ontology_version or request.version,
                ),
            )
        except Exception as e:
            logger.error(f"Error computing ontology TBox diff: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
    
    @router.post("/api/ontology/reject")
    async def reject_ontology(
        request: OntologyRejectRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Reject and delete generated ontology."""
        try:
            # Get ontology to find its mongo_id
            ontology = await ontologies.get_ontology_by_id_and_version(
                request.regest_id,
                request.version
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
            
            # Delete the ontology from database
            success = await ontologies.delete_ontology(ontology.mongo_id)
            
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
            
            return {
                "success": True,
                "message": _tr(
                    http_request,
                    "ontology.rejected_deleted",
                    regest_id=request.regest_id,
                    version=request.version,
                ),
            }
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error rejecting ontology: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
        
    @router.post("/api/ontology/accept")
    async def accept_ontology(
        request: OntologyAcceptRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Accept and finalize the generated ontology by updating it with edited content."""
        try:
            annotation_version = (request.annotation_version or "").strip()
            annotation = None
            if annotation_version:
                annotation = await annotated.get_annotated_regest_by_id_and_version(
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
            ontology_updates = {
                "explanation": request.explanation,
                "tbox": request.tbox,
                "abox": request.abox,
            }
            
            if annotation:
                ontology_updates["annotations"] = [{"annotations_collection_id": annotation.mongo_id}]
            
            success = await ontologies.update_ontology(
                request.regest_id,
                request.version,
                ontology_updates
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
                ontology_entry = await ontologies.get_ontology_by_id_and_version(
                    request.regest_id,
                    request.version
                )
                if ontology_entry:
                    annotation_updates = {
                        "ontology": {"ontology_collection_id": ontology_entry.mongo_id}
                    }
                    await annotated.update_annotated_regest(
                        request.regest_id,
                        annotation_version,
                        annotation_updates
                    )
    
            return {
                "success": True,
                "message": _tr(
                    http_request,
                    "ontology.accepted_saved",
                    regest_id=request.regest_id,
                    version=request.version,
                ),
            }
        
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error accepting ontology: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
    
    return router

