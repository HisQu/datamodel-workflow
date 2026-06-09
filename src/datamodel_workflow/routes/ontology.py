import asyncio
import json
import logging
import os
import uuid
from datetime import date, datetime
from typing import Any, Callable

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
# from ontology_merging import ont_diff

from MongoDBAPI import annotated, ontologies
from MongoDBAPI.annotated import get_collection

DB_NAME = os.getenv("MONGO_DB", "UserData")
ANNOTATION_COLLECTION_NAME = os.getenv("ANNOTATION_COLLECTION", "annotations")
ONTOLOGY_COLLECTION_NAME = os.getenv("ONTOLOGIES_COLLECTION", "ontologies")

from ..api_models import (
    OntologyAcceptRequest,
    OntologyGenerateRequest,
    OntologyMergeApplyRequest,
    OntologyMergeDecisionDebugRequest,
    OntologyMergeReviewRequest,
    OntologyRejectRequest,
    OntologyReviewRequest,
    OntologyReviewResponse,
    OntologyUploadRequest,
)
from ..auth import get_authorized_user, get_authorized_root_user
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
    get_changelog_entry_for_tag,
    get_head_commit_sha,
)
from ..ontology_contracts import (
    OntologyGenerateStartResponse,
    OntologyGeneratedData,
    OntologyGenerationTerminalResult,
    OntologyProgressResponse,
    build_ontology_generation_request_data,
)
from ..ontology_payloads import build_generated_data_from_entry
from ..ontology_helpers import (
    CONTEXT_MODE_FULL_ONTOLOGY,
    _ensure_opa_full_ontology_char_limit,
    _resolve_context_mode_policy,
)
from ..model_catalog import build_model_catalog, get_model_context_window
from ..mock_ontology_generation import build_mock_ontology_generated_data
from ..ontology_merge_review import (
    MergeReviewError,
    build_merge_review,
    evaluate_and_apply_merge,
    get_target_ontology_context,
    validate_and_write_debug_decisions,
)
from ..progress_sessions import get_progress
from ..i18n import request_locale as _request_locale
from ..i18n import tr as _tr
from ._shared import (
    create_progress_session_with_start_event,
    finalize_progress_and_emit_event,
    warn_if_terminal_event_missing_for_completed_progress,
)
from .ontology_support import (
    create_placeholder_ontology,
    ensure_ontology_absent,
    safe_delete_ontology_entry,
    validate_regest_and_optional_annotation,
)

from rg_ontology_processor import process_ttl_content
from rg_ontology_processor.generate_annotation_guidelines import (
    generate_guidelines_with_annotation_labels,
)

logger = logging.getLogger(__name__)

DEFAULT_ONTOLOGY_WORKER_TIMEOUT_SECONDS = 20 * 60


def _to_local_name(iri_or_label: Any) -> str:
    text = str(iri_or_label or "")
    if "#" in text:
        return text.rsplit("#", maxsplit=1)[-1]
    if "/" in text:
        return text.rsplit("/", maxsplit=1)[-1]
    return text


# def _adapt_ont_diff_payload(raw_diff: dict[str, Any]) -> dict[str, Any]:
#     classes_payload: list[dict[str, Any]] = []
#     summary = {
#         "new_classes": 0,
#         "existing_classes": 0,
#         "changed_classes": 0,
#         "new_properties": 0,
#         "existing_properties": 0,
#     }

#     common_labels = raw_diff.get("common_labels") if isinstance(raw_diff, dict) else {}
#     if isinstance(common_labels, dict):
#         for label_term, class_payload in common_labels.items():
#             if not isinstance(class_payload, dict):
#                 continue

#             class_label = str(label_term)
#             class_iri = str(class_payload.get("new_subj") or class_payload.get("old_subj") or class_label)
#             diff_preds = class_payload.get("diff_preds")
#             if not isinstance(diff_preds, dict):
#                 diff_preds = {}

#             class_status = "changed" if diff_preds else "existing"
#             if class_status == "changed":
#                 summary["changed_classes"] += 1
#             else:
#                 summary["existing_classes"] += 1

#             properties_payload: list[dict[str, str]] = []
#             for predicate_term, predicate_payload in diff_preds.items():
#                 property_iri = str(predicate_term)
#                 old_obj = None
#                 if isinstance(predicate_payload, dict):
#                     old_obj = predicate_payload.get("old_obj")

#                 property_status = "new" if old_obj is None else "existing"
#                 if property_status == "new":
#                     summary["new_properties"] += 1
#                 else:
#                     summary["existing_properties"] += 1

#                 properties_payload.append(
#                     {
#                         "property_iri": property_iri,
#                         "property_label": _to_local_name(property_iri),
#                         "status": property_status,
#                     }
#                 )

#             properties_payload.sort(key=lambda value: (value["property_label"].lower(), value["property_iri"]))
#             classes_payload.append(
#                 {
#                     "class_iri": class_iri,
#                     "class_label": class_label,
#                     "status": class_status,
#                     "properties": properties_payload,
#                 }
#             )

#     diff_labels = raw_diff.get("diff_labels") if isinstance(raw_diff, dict) else {}
#     if isinstance(diff_labels, dict):
#         for label_term, class_payload in diff_labels.items():
#             class_label = str(label_term)
#             class_iri = class_label
#             if isinstance(class_payload, dict):
#                 class_iri = str(class_payload.get("new_subj") or class_label)

#             summary["new_classes"] += 1
#             classes_payload.append(
#                 {
#                     "class_iri": class_iri,
#                     "class_label": class_label,
#                     "status": "new",
#                     "properties": [],
#                 }
#             )

#     classes_payload.sort(key=lambda value: (value["class_label"].lower(), value["class_iri"]))
#     return {
#         "classes": classes_payload,
#         "summary": summary,
#     }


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


def _build_generated_data_from_ontology_entry(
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


async def _finalize_error_and_cleanup(
    *,
    placeholder_id: Any,
    session_id: str,
    owner_user_id: str,
    kind: str,
    http_request: Request,
    message: str,
) -> None:
    await safe_delete_ontology_entry(placeholder_id)
    await finalize_progress_and_emit_event(
        session_id=session_id,
        owner_user_id=owner_user_id,
        kind=kind,
        step=_tr(http_request, "common.progress_error"),
        result_payload={
            "success": False,
            "message": message,
        },
        logger=logger,
    )


async def _reject_ontology_impl(
    request: OntologyRejectRequest,
    http_request: Request,
):
    # Get ontology to find its mongo_id
    ontology = await ontologies.get_ontology_by_id_and_version(
        request.regest_id, request.version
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
    ann_collection = await get_collection(DB_NAME, ANNOTATION_COLLECTION_NAME)
    linked_annotations = await ann_collection.find(
        {"ontology.ontology_collection_id": str(ontology.mongo_id)}
    ).to_list(length=None)

    # Remove annoation entries aswell
    if request.delete_linked_annotations:
        for ann in linked_annotations:
            await annotated.delete_annotated_regest_by_mongo_id(str(ann["_id"]))
    # Just sever the link but keep annotations
    else:
        for ann in linked_annotations:
            await ann_collection.update_one(
                {"_id": ann["_id"]}, {"$unset": {"ontology": ""}}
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


async def _persist_merged_snippet(
    *,
    regest_id: str,
    version: str,
    edited_snippet_turtle: str,
    updates: dict[str, Any],
) -> Any | None:
    """Persist and verify the edited source graph before reporting merge success."""
    persisted_updates = {**updates, "tbox": edited_snippet_turtle}
    updated = await ontologies.update_ontology(
        regest_id,
        version,
        persisted_updates,
    )
    if not updated:
        return None

    persisted = await ontologies.get_ontology_by_id_and_version(regest_id, version)
    if not persisted or str(persisted.tbox or "") != edited_snippet_turtle:
        logger.error(
            "Merged snippet persistence verification failed for %s v%s.",
            regest_id,
            version,
        )
        return None
    return persisted


def create_ontology_router(
    *,
    schedule_progress_update: Callable[..., None],
) -> APIRouter:
    router = APIRouter()

    # Ontology versioning
    # ---------------------------------------------------------------
    @router.get("/api/github_ontology/tags")
    async def get_ontology_tags(
        http_request: Request, current_user=Depends(get_authorized_user)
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
        tag, http_request: Request, current_user=Depends(get_authorized_user)
    ):
        """Get ttl file (raw and processed) from a tag/version."""
        try:
            files = {}
            file_paths = [
                ("ttl_raw", ONTOLOGY_TTL_RAW),
                ("ttl_processed", ONTOLOGY_TTL_PROCESSED),
            ]

            try:
                changelog_entry = get_changelog_entry_for_tag(ONTOLOGY_REPO_NAME, tag)
            except Exception as exc:
                logger.warning(
                    "Warning: Could not fetch changelog for %s: %s", tag, exc
                )
                changelog_entry = ""

            for file_key, file_path in file_paths:
                try:
                    content, commit_sha = _get_file_from_tag(
                        ONTOLOGY_REPO_NAME, file_path, tag
                    )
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
                "changelog_entry": changelog_entry,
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
        current_user=Depends(get_authorized_user),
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

            logger.info("  Processing TTL content...")
            processed_ttl_content = process_ttl_content(payload.ttl_content)

            logger.info("Generating annotation guidelines from ontology...")
            try:
                annotation_label_classes_content, _ = _get_file_from_branch(
                    ONTOLOGY_REPO_NAME,
                    "files/raw/annotation_label_classes.md",
                    "main",
                )
                guidelines_content = generate_guidelines_with_annotation_labels(
                    processed_ttl_content,
                    annotation_label_classes_content,
                )
            except Exception as e:
                logger.error(f"Failed to generate guidelines: {e}")
                raise HTTPException(
                    status_code=500,
                    detail=_tr(
                        http_request,
                        "ontology.failed_generate_annotation_guidelines",
                    ),
                )

            logger.info("Uploading raw file...")
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                ONTOLOGY_TTL_RAW,
                payload.ttl_content,
                f"{prefix} add raw TTL {ver}",
                _get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_RAW),
            )

            logger.info("Uploading processed file...")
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

            logger.info("Updating version file...")
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                VERSION_FILE,
                ver + "\n",
                f"{prefix} bump VERSION to {ver}",
                _get_file_sha(ONTOLOGY_REPO_NAME, VERSION_FILE),
            )

            logger.info("Updating changelog...")
            try:
                old_changelog_content, _ = _get_file_from_branch(
                    ONTOLOGY_REPO_NAME, CHANGELOG_FILE, "main"
                )
            except Exception as e:
                logger.warning(f"Warning: Could not fetch existing changelog: {e}")
                old_changelog_content = ""

            today = date.today().strftime("%Y-%m-%d")
            actor_name = current_user.get("username") or f"User {current_user['_id']}"
            actor_email = current_user.get("email") or f"{current_user['_id']}@hisqu.de"
            new_entry = (
                f"## {ver} ({today})\n"
                f"{payload.changelog_entry}\n"
                f"_Uploaded by {actor_name} ({actor_email})_\n\n"
            )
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
        current_user=Depends(get_authorized_user),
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
        http_request: Request,
        use_case: str = "general",
        current_user=Depends(get_authorized_user),
    ):
        """Return GTA-backed model catalog + capabilities for frontend model selection."""
        try:
            payload = await build_model_catalog(
                use_case=use_case,
                prefer_live_capabilities=False,
            )
            return {"success": True, **payload}
        except Exception:
            logger.exception(
                "Failed to build model catalog for use_case='%s'.", use_case
            )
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
        current_user=Depends(get_authorized_user),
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
            await validate_regest_and_optional_annotation(
                regest_id=regest_id,
                annotation_version=annotation_version,
                include_annotations=include_annotations,
                http_request=http_request,
                normalize_annotation_indices=True,
            )
            await ensure_ontology_absent(
                regest_id=regest_id,
                version=version,
                http_request=http_request,
                conflict_message_key="ontology.already_exists_or_generating",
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
                logger.warning(
                    f"Warning: Could not fetch ontology for RAG context: {e}"
                )

            (
                context_window_tokens,
                context_window_source,
            ) = await get_model_context_window(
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

            # Create placeholder entry to lock regest.
            try:
                placeholder_id = await create_placeholder_ontology(
                    regest_id=regest_id,
                    version=version,
                    user_id=user_id,
                    ontology_name=f"Ontology for Regest {regest_id} v{version}",
                    http_request=http_request,
                )
            except Exception:
                await safe_delete_ontology_entry(placeholder_id)
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "ontology.failed_create_placeholder"),
                )

            session_id = str(uuid.uuid4())
            await create_progress_session_with_start_event(
                session_id=session_id,
                kind="ontology",
                owner_user_id=user_id,
                step=_tr(http_request, "ontologyGen.progress.starting"),
                message=_tr(http_request, "ontology.generation_started"),
                logger=logger,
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
                        await _finalize_error_and_cleanup(
                            placeholder_id=placeholder_id,
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            http_request=http_request,
                            message=pipeline_error,
                        )
                        return
                    if generated_data is None:
                        await _finalize_error_and_cleanup(
                            placeholder_id=placeholder_id,
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            http_request=http_request,
                            message=_tr(
                                http_request,
                                "ontology.generation_finished_without_payload",
                            ),
                        )
                        return
                    generated_payload = OntologyGeneratedData.model_validate(
                        generated_data
                    )

                    # Update ontology with generated data
                    try:
                        updates = {
                            "explanation": generated_payload.explanation,
                            "tbox": generated_payload.tbox,
                            "abox": generated_payload.abox,
                        }

                        success = await ontologies.update_ontology(
                            regest_id, version, updates
                        )
                        if not success:
                            raise Exception(
                                "Failed to update ontology entry with generated data"
                            )

                        await finalize_progress_and_emit_event(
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
                            logger=logger,
                        )

                        # DEBUG: store the data in a file for inspection
                        debug_dir = "debug_output"
                        os.makedirs(debug_dir, exist_ok=True)
                        debug_output_path = os.path.join(
                            debug_dir, f"debug_ontology_{regest_id}_v{version}.json"
                        )

                        debug_data = {
                            "timestamp": datetime.now().isoformat(),
                            "annotation_version": annotation_version,
                            "ontology_version": ontology_version,
                            "user_input": request.user_input,
                            "context_mode_requested": context_mode_policy[
                                "requested_context_mode"
                            ],
                            "context_mode_effective": context_mode_policy[
                                "effective_context_mode"
                            ],
                            "context_mode_threshold_tokens": context_mode_policy[
                                "threshold_tokens"
                            ],
                            "context_mode_estimated_ontology_tokens": context_mode_policy[
                                "estimated_ontology_tokens"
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
                            "use_only_existing_ontology_terms": bool(
                                request.use_only_existing_ontology_terms
                            ),
                            "explanation": generated_payload.explanation,
                            "tbox": generated_payload.tbox,
                            "abox": generated_payload.abox,
                            "prompts": generated_payload.prompts.model_dump(),
                        }
                        with open(
                            debug_output_path, "w", encoding="utf-8"
                        ) as debug_file:
                            json.dump(
                                debug_data, debug_file, indent=2, ensure_ascii=False
                            )
                        logger.info(f"Debug data written to: {debug_output_path}")

                    # Handle save errors
                    except Exception:
                        await _finalize_error_and_cleanup(
                            placeholder_id=placeholder_id,
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            http_request=http_request,
                            message=_tr(
                                http_request,
                                "ontology.failed_save_generated",
                            ),
                        )

                except Exception as e:
                    logger.error(f"Background ontology pipeline error: {e}")
                    await _finalize_error_and_cleanup(
                        placeholder_id=placeholder_id,
                        session_id=session_id,
                        owner_user_id=user_id,
                        kind="ontology",
                        http_request=http_request,
                        message=_tr(http_request, "common.internal_server_error"),
                    )

            asyncio.create_task(run_ontology_pipeline_background())

            # Return immediately with session ID
            return OntologyGenerateStartResponse(
                success=True,
                message=_tr(http_request, "ontology.generation_started"),
                session_id=session_id,
                ontology_id=str(placeholder_id),
                include_annotations=include_annotations,
                use_only_existing_ontology_terms=bool(
                    request.use_only_existing_ontology_terms
                ),
                context_mode_requested=context_mode_policy["requested_context_mode"],
                context_mode_effective=context_mode_policy["effective_context_mode"],
                context_mode_threshold_tokens=context_mode_policy["threshold_tokens"],
                context_mode_estimated_ontology_tokens=context_mode_policy[
                    "estimated_ontology_tokens"
                ],
                context_mode_context_window_tokens=context_mode_policy[
                    "context_window_tokens"
                ],
                context_mode_context_window_source=context_mode_policy[
                    "context_window_source"
                ],
                context_mode_token_count_source=context_mode_policy[
                    "token_count_source"
                ],
                context_mode_context_exceeded=context_mode_policy["context_exceeded"],
                context_mode_show_overflow_warning=context_mode_policy[
                    "show_overflow_warning"
                ],
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error starting ontology generation: {e}")
            await safe_delete_ontology_entry(placeholder_id)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.get(
        "/api/ontology/progress/{session_id}", response_model=OntologyProgressResponse
    )
    async def get_ontology_progress(
        session_id: str,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Get current progress for an ontology generation session."""
        owner_user_id = str(current_user["_id"])
        progress = await get_progress(
            session_id=session_id, owner_user_id=owner_user_id
        )
        if not progress:
            return OntologyProgressResponse(
                success=False,
                message=_tr(http_request, "ontology.session_not_found_or_expired"),
            )

        terminal_result = None
        if progress.get("result") is not None:
            await warn_if_terminal_event_missing_for_completed_progress(
                session_id=session_id,
                owner_user_id=owner_user_id,
                kind=str(progress.get("kind") or "ontology"),
                logger=logger,
            )
            try:
                terminal_result = OntologyGenerationTerminalResult.model_validate(
                    progress["result"]
                )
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

    @router.post(
        "/api/ontology/generate_test", response_model=OntologyGenerateStartResponse
    )
    async def generate_ontology_test(
        request: OntologyGenerateRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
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
        generated_payload = build_mock_ontology_generated_data(
            regest_id=regest_id,
            version=version,
        )
        context_mode_policy = _resolve_context_mode_policy(
            requested_context_mode=request.context_mode,
            model_name=request.model_name,
            ttl_content=generated_payload.tbox,
        )

        placeholder_id = None

        try:
            annotation = await validate_regest_and_optional_annotation(
                regest_id=regest_id,
                annotation_version=annotation_version,
                include_annotations=include_annotations,
                http_request=http_request,
            )
            await ensure_ontology_absent(
                regest_id=regest_id,
                version=version,
                http_request=http_request,
                conflict_message_key="ontology.already_exists",
            )

            try:
                placeholder_id = await create_placeholder_ontology(
                    regest_id=regest_id,
                    version=version,
                    user_id=user_id,
                    ontology_name=f"Test Ontology for Regest {regest_id} v{version}",
                    http_request=http_request,
                )
            except Exception:
                await safe_delete_ontology_entry(placeholder_id)
                raise HTTPException(
                    status_code=500,
                    detail=_tr(http_request, "ontology.failed_create_placeholder"),
                )

            session_id = str(uuid.uuid4())
            await create_progress_session_with_start_event(
                session_id=session_id,
                kind="ontology",
                owner_user_id=user_id,
                step=_tr(http_request, "ontologyGen.progress.starting"),
                message=_tr(http_request, "ontology.test_generation_started"),
                logger=logger,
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
                    update_progress_callback(
                        _tr(http_request, "ontology.test_loading_data"), 0.2
                    )

                    # Simulate some work
                    await asyncio.sleep(0.5)

                    update_progress_callback(
                        _tr(http_request, "ontology.test_generating_dummy"), 0.5
                    )

                    update_progress_callback(
                        _tr(http_request, "ontology.test_saving_database"), 0.75
                    )

                    # Update ontology with dummy data
                    try:
                        updates = {
                            "explanation": generated_payload.explanation,
                            "tbox": generated_payload.tbox,
                            "abox": generated_payload.abox,
                            "prompts": generated_payload.prompts.model_dump(),
                        }
                        if include_annotations and annotation:
                            updates["annotations"] = [
                                {"annotations_collection_id": annotation.mongo_id}
                            ]

                        success = await ontologies.update_ontology(
                            regest_id, version, updates
                        )
                        if not success:
                            raise Exception(
                                _tr(http_request, "ontology.failed_update_dummy_entry")
                            )

                        # Get updated ontology entry
                        ontology_entry = (
                            await ontologies.get_ontology_by_id_and_version(
                                regest_id, version
                            )
                        )

                        if include_annotations and annotation and ontology_entry:
                            update_progress_callback(
                                _tr(http_request, "ontology.test_linking_annotation"),
                                0.9,
                            )
                            annotation_updates = {
                                "ontology": {
                                    "ontology_collection_id": ontology_entry.mongo_id
                                }
                            }
                            annotation_updated_success = (
                                await annotated.update_annotated_regest(
                                    regest_id, annotation_version, annotation_updates
                                )
                            )

                            if not annotation_updated_success:
                                raise Exception(
                                    _tr(
                                        http_request,
                                        "ontology.failed_link_annotation_entry",
                                    )
                                )

                        # Store final result in progress
                        await finalize_progress_and_emit_event(
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            step=_tr(http_request, "common.progress_complete"),
                            result_payload={
                                "success": True,
                                "message": _tr(
                                    http_request,
                                    "ontology.test_generated_for_regest",
                                    regest_id=regest_id,
                                    version=version,
                                ),
                                "data": generated_payload.model_dump(),
                                "ontology_id": str(placeholder_id),
                            },
                            logger=logger,
                        )

                    # Handle save errors.
                    except Exception:
                        await _finalize_error_and_cleanup(
                            placeholder_id=placeholder_id,
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            http_request=http_request,
                            message=_tr(http_request, "ontology.failed_save_test"),
                        )

                except Exception as e:
                    logger.error("Background test ontology error: %s", e)
                    await _finalize_error_and_cleanup(
                        placeholder_id=placeholder_id,
                        session_id=session_id,
                        owner_user_id=user_id,
                        kind="ontology",
                        http_request=http_request,
                        message=_tr(http_request, "common.internal_server_error"),
                    )

            asyncio.create_task(run_test_ontology_background())

            # Return immediately with session ID
            return OntologyGenerateStartResponse(
                success=True,
                message=_tr(http_request, "ontology.test_generation_started"),
                session_id=session_id,
                ontology_id=str(placeholder_id),
                include_annotations=include_annotations,
                use_only_existing_ontology_terms=bool(
                    request.use_only_existing_ontology_terms
                ),
                context_mode_requested=context_mode_policy["requested_context_mode"],
                context_mode_effective=context_mode_policy["effective_context_mode"],
                context_mode_threshold_tokens=context_mode_policy["threshold_tokens"],
                context_mode_estimated_ontology_tokens=context_mode_policy[
                    "estimated_ontology_tokens"
                ],
                context_mode_context_window_tokens=context_mode_policy[
                    "context_window_tokens"
                ],
                context_mode_context_window_source=context_mode_policy[
                    "context_window_source"
                ],
                context_mode_token_count_source=context_mode_policy[
                    "token_count_source"
                ],
                context_mode_context_exceeded=context_mode_policy["context_exceeded"],
                context_mode_show_overflow_warning=context_mode_policy[
                    "show_overflow_warning"
                ],
            )

        except HTTPException:
            raise
        except Exception as e:
            logger.error("Error starting test ontology generation: %s", e)
            await safe_delete_ontology_entry(placeholder_id)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/ontology/review", response_model=OntologyReviewResponse)
    async def review_ontology(
        request: OntologyReviewRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Fetch generated ontology for review before accepting/rejecting."""
        try:
            # Fetch the ontology from database
            ontology_entry = await ontologies.get_ontology_by_id_and_version(
                request.regest_id, request.version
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

            generated_payload = _build_generated_data_from_ontology_entry(
                ontology_entry
            )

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

    @router.post("/api/ontology/merge-review")
    async def review_ontology_merge(
        request: OntologyMergeReviewRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Match a generated TBox against a selected target ontology version."""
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

            # Get TargetOntologyContext (contains version, entities and the graph)
            generated_payload = _build_generated_data_from_ontology_entry(
                ontology_entry
            )
            target_context = await asyncio.to_thread(
                get_target_ontology_context,
                request.target_ontology_version,
                content_loader=_get_processed_ontology_content,
            )
            data = await asyncio.to_thread(
                build_merge_review,
                regest_id=request.regest_id,
                version=request.version,
                target_ontology_version=request.target_ontology_version,
                generated_data=generated_payload.model_dump(),
                target_context=target_context,
            )
            return {"success": True, "data": data}
        except HTTPException:
            raise
        except requests.RequestException as exc:
            logger.error(
                "Could not load target ontology v%s for merge review: %s",
                request.target_ontology_version,
                exc,
            )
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
        except Exception as exc:
            logger.exception("Error building ontology merge review: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.post("/api/ontology/merge-decisions/debug")
    async def write_ontology_merge_decisions_debug(
        request: OntologyMergeDecisionDebugRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Validate current primary decisions and write package-compatible debug JSON."""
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
            target_context = await asyncio.to_thread(
                get_target_ontology_context,
                request.target_ontology_version,
                content_loader=_get_processed_ontology_content,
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
        except Exception as exc:
            logger.exception("Error writing ontology merge decision JSON: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.post("/api/ontology/merge-apply")
    async def apply_ontology_merge(
        request: OntologyMergeApplyRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Evaluate decisions and write a merged debug ontology when conflict-free."""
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

            target_context = await asyncio.to_thread(
                get_target_ontology_context,
                request.target_ontology_version,
                content_loader=_get_processed_ontology_content,
            )
            merge_result = await asyncio.to_thread(
                evaluate_and_apply_merge,
                regest_id=request.regest_id,
                version=request.version,
                decisions=[
                    decision.model_dump(exclude_none=True)
                    for decision in request.decisions
                ],
                generated_tbox=str(ontology_entry.tbox or ""),
                target_context=target_context,
            )
            if merge_result.response["status"] == "conflicts":
                return merge_result.response

            edited_snippet_turtle = merge_result.edited_snippet_turtle
            if edited_snippet_turtle is None:
                raise MergeReviewError(
                    "The merge package did not return the edited snippet graph."
                )

            ontology_updates: dict[str, Any] = {}
            annotation = None
            if request.annotation_version:
                annotation = await annotated.get_annotated_regest_by_id_and_version(
                    request.regest_id,
                    request.annotation_version,
                )
                if annotation:
                    ontology_updates["annotations"] = [
                        {"annotations_collection_id": annotation.mongo_id}
                    ]
                else:
                    logger.warning(
                        "Annotation not found while finalizing merge: %s v%s",
                        request.regest_id,
                        request.annotation_version,
                    )

            persisted_ontology = await _persist_merged_snippet(
                regest_id=request.regest_id,
                version=request.version,
                edited_snippet_turtle=edited_snippet_turtle,
                updates=ontology_updates,
            )
            if not persisted_ontology:
                raise HTTPException(
                    status_code=400,
                    detail=_tr(
                        http_request,
                        "ontology.failed_update_for_version",
                        regest_id=request.regest_id,
                        version=request.version,
                    ),
                )

            if annotation:
                await annotated.update_annotated_regest(
                    request.regest_id,
                    request.annotation_version,
                    {
                        "ontology": {
                            "ontology_collection_id": persisted_ontology.mongo_id,
                        }
                    },
                )

            return {
                **merge_result.response,
                "ontology_id": str(persisted_ontology.mongo_id),
                "snippet_persisted": True,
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
        except Exception as exc:
            logger.exception("Error evaluating or applying ontology merge: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    # @router.post("/api/ontology/tbox-diff")
    # async def ontology_tbox_diff(
    #     request: OntologyTboxDiffRequest,
    #     http_request: Request,
    #     current_user=Depends(get_authorized_user),
    # ):
    #     """Compare review TBox against base ontology TBox from processed ontology file."""
    #     try:
    #         ontology_entry = await ontologies.get_ontology_by_id_and_version(
    #             request.regest_id,
    #             request.version,
    #         )
    #         if not ontology_entry:
    #             raise HTTPException(
    #                 status_code=404,
    #                 detail=_tr(
    #                     http_request,
    #                     "ontology.not_found_for_version",
    #                     regest_id=request.regest_id,
    #                     version=request.version,
    #                 ),
    #             )

    #         candidate_tbox = (request.tbox or "").strip() or str(ontology_entry.tbox or "").strip()
    #         if not candidate_tbox:
    #             raise HTTPException(
    #                 status_code=400,
    #                 detail=_tr(http_request, "ontology.no_candidate_tbox_content"),
    #             )

    #         selected_ontology_version = (request.ontology_version or request.version or "").strip()
    #         if not selected_ontology_version:
    #             raise HTTPException(status_code=400, detail=_tr(http_request, "ontology.version_missing"))

    #         tag = selected_ontology_version if selected_ontology_version.startswith("v") else f"v{selected_ontology_version}"
    #         base_ttl, _ = _get_file_from_tag(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED, tag)
    #         try:
    #             diff_payload = _adapt_ont_diff_payload(ont_diff(base_ttl, candidate_tbox))
    #         except Exception as diff_error:
    #             raise ValueError(str(diff_error)) from diff_error

    #         return {
    #             "success": True,
    #             "data": {
    #                 "regest_id": request.regest_id,
    #                 "version": request.version,
    #                 "ontology_version": selected_ontology_version.lstrip("v"),
    #                 **diff_payload,
    #             },
    #         }

    #     except HTTPException:
    #         raise
    #     except ValueError as e:
    #         return {
    #             "success": False,
    #             "message": _tr(http_request, "ontology.tbox_diff_failed"),
    #             "data": None,
    #         }
    #     except requests.RequestException as e:
    #         logger.error(f"Error loading base ontology for TBox diff: {e}")
    #         raise HTTPException(
    #             status_code=502,
    #             detail=_tr(
    #                 http_request,
    #                 "ontology.could_not_load_base_version",
    #                 version=request.ontology_version or request.version,
    #             ),
    #         )
    #     except Exception as e:
    #         logger.error(f"Error computing ontology TBox diff: {e}")
    #         raise HTTPException(
    #             status_code=500,
    #             detail=_tr(http_request, "common.internal_server_error"),
    #         )

    @router.post("/api/ontology/reject")
    async def reject_ontology(
        request: OntologyRejectRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Reject generated ontology (allowed for permission_level >= 1)."""
        try:
            return await _reject_ontology_impl(request, http_request)
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error rejecting ontology: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/ontology/delete")
    async def delete_ontology(
        request: OntologyRejectRequest,
        http_request: Request,
        current_user=Depends(get_authorized_root_user),
    ):
        """Delete ontology entry (allowed for root users only)."""
        try:
            return await _reject_ontology_impl(request, http_request)
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error deleting ontology: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/ontology/accept")
    async def accept_ontology(
        request: OntologyAcceptRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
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
                ontology_updates["annotations"] = [
                    {"annotations_collection_id": annotation.mongo_id}
                ]

            success = await ontologies.update_ontology(
                request.regest_id, request.version, ontology_updates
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
                    request.regest_id, request.version
                )
                if ontology_entry:
                    annotation_updates = {
                        "ontology": {"ontology_collection_id": ontology_entry.mongo_id}
                    }
                    await annotated.update_annotated_regest(
                        request.regest_id, annotation_version, annotation_updates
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
