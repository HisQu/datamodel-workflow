import asyncio
import json
import logging
import os
import uuid
from datetime import date, datetime
from typing import Any, Callable, Literal

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from MongoDBAPI.annotated import get_collection
from MongoDBAPI.ontologies import OntologyCreate
from rdflib import Graph

from .. import branch_storage
from ..annotation_labels import (
    extract_annotation_label_options,
    parse_relevant_annotation_labels,
)
from ..annotation_guidelines import generate_annotation_guidelines
from ..api_models import (
    OntologyMergeAboxUpdateRequest,
    OntologyBranchCreateRequest,
    OntologyBranchImportRequest,
    OntologyAcceptRequest,
    OntologyGenerateRequest,
    OntologyPromptPreviewRequest,
    OntologyMergeDecisionDebugRequest,
    OntologyMergePrepareRequest,
    OntologyMergePublishRequest,
    OntologyMergeReviewRequest,
    OntologyLabelOptionsRequest,
    OntologyMergeTboxUpdateRequest,
    OntologyRejectRequest,
    OntologyReviewRequest,
    OntologyReviewResponse,
    OntologyUploadRequest,
)
from ..auth import get_authorized_user, get_authorized_root_user, get_current_user
from ..background_workers import submit_ontology_generation
from ..env_utils import parse_positive_int
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    ANNOTATION_RELEVANT_LABELS_PATH,
    CHANGELOG_FILE,
    ONTOLOGY_REPO_NAME,
    VERSION_FILE,
    _get_file_from_branch,
    _get_file_from_ref,
    _get_file_sha,
    _get_github_tags,
    _get_processed_ontology_content,
    _invalidate_cache_urls,
    _put_github_file,
    build_scoped_tag_name,
    create_branch_ref,
    create_tag_ref,
    get_changelog_entry_for_tag,
    get_head_commit_sha,
)
from ..generation_placeholders import clear_generation_placeholder_fields
from ..generation_dependencies import build_ontology_dependency
from ..ontology_file_manifest import (
    OntologyManifestError,
    generation_context_entry,
    manifest_by_id,
    ontology_cache_paths,
    ontology_file_manifest,
    ontology_manifest_payload,
    validate_complete_file_ids,
)
from ..ontology_contracts import (
    OntologyGenerateStartResponse,
    OntologyGeneratedData,
    OntologyGenerationTerminalResult,
    OntologyProgressResponse,
    build_ontology_generation_request_data,
)
from ..ontology_refs import (
    DEFAULT_ONTOLOGY_FAMILY_ID,
    OntologyVersionIdentity,
    build_ontology_ref,
    ttl_sha256,
)
from ..ontology_payloads import build_generated_data_from_entry
from ..ontology_helpers import (
    CONTEXT_MODE_FULL_ONTOLOGY,
    _augment_candidate_tbox_with_base_prefixes,
    _ensure_opa_full_ontology_char_limit,
    _resolve_context_mode_policy,
)
from ..model_catalog import (
    ONTOLOGY_TEST_MODEL_NAME,
    build_model_catalog,
    get_model_context_window,
)
from ..mock_ontology_generation import build_mock_ontology_generated_data
from ..ontology_merge_review import (
    MergeReviewError,
    build_merge_review,
    evaluate_and_apply_merge,
    get_target_ontology_context,
    validate_generated_abox,
    validate_generated_tbox,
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
from ..services import (
    ontology_diagnostics,
    ontology_identity,
    ontology_preview,
    ontology_viewer,
)

from rg_ontology_processor import process_ttl_contents

DB_NAME = branch_storage.DB_NAME

logger = logging.getLogger(__name__)
DEFAULT_ONTOLOGY_WORKER_TIMEOUT_SECONDS = 40 * 60


def _validate_turtle_content(ttl_content: str) -> None:
    """Validate that the provided Turtle content is syntactically correct."""
    if not ttl_content or not ttl_content.strip():
        raise HTTPException(status_code=400, detail="Ontology Turtle content is empty.")
    try:
        Graph().parse(data=ttl_content, format="turtle")
    except Exception as exc:
        error_message = str(exc).strip() or exc.__class__.__name__
        raise HTTPException(
            status_code=400,
            detail=f"Invalid Turtle/RDF syntax: {error_message}",
        ) from exc


def _raw_ontology_contents_from_uploads(ontology_files: list[Any]) -> dict[str, str]:
    seen_ids: set[str] = set()
    duplicate_ids: set[str] = set()
    raw_contents: dict[str, str] = {}
    for uploaded_file in ontology_files:
        file_id = str(getattr(uploaded_file, "id", "") or "").strip()
        if not file_id:
            raise HTTPException(status_code=400, detail="Ontology file id is required.")
        if file_id in seen_ids:
            duplicate_ids.add(file_id)
        seen_ids.add(file_id)
        ttl_content = str(getattr(uploaded_file, "ttl_content", "") or "")
        _validate_turtle_content(ttl_content)
        raw_contents[file_id] = ttl_content

    if duplicate_ids:
        raise HTTPException(
            status_code=400,
            detail="Duplicate ontology file id(s): " + ", ".join(sorted(duplicate_ids)),
        )
    try:
        validate_complete_file_ids(raw_contents.keys())
    except OntologyManifestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        entry.id: raw_contents[entry.id]
        for entry in ontology_file_manifest()
    }


def _process_ontology_file_set(raw_contents: dict[str, str]) -> dict[str, str]:
    try:
        validate_complete_file_ids(raw_contents.keys())
    except OntologyManifestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    processed_contents = process_ttl_contents(raw_contents)
    try:
        validate_complete_file_ids(processed_contents.keys())
    except OntologyManifestError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Processed ontology file set does not match manifest: {exc}",
        ) from exc
    return {
        entry.id: processed_contents[entry.id]
        for entry in ontology_file_manifest()
    }


def _generate_guidelines_for_processed_files(
    processed_contents: dict[str, str],
    annotation_labels_content: str,
) -> str:
    return generate_annotation_guidelines(
        processed_contents,
        annotation_labels_content,
    )


def _resolve_release_annotation_labels(
    *,
    processed_contents: dict[str, str],
    annotation_labels: list[str] | None,
    branch: str,
) -> tuple[list[str], str]:
    """Validate a submitted labellist or preserve matching branch labels."""

    options = extract_annotation_label_options(processed_contents)
    available_ids = {option["id"] for option in options}

    # Read the current branch labellist and keep entries still present in the
    # proposed ontology. This supports branch-based edit and release flows.
    if annotation_labels is None:
        try:
            current_content, _ = _get_file_from_branch(
                ONTOLOGY_REPO_NAME,
                ANNOTATION_RELEVANT_LABELS_PATH,
                branch,
            )
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code != 404:
                raise
            raise HTTPException(
                status_code=409,
                detail=(
                    "An annotation labellist is required for this ontology release. "
                    "The current branch has no labellist to carry forward."
                ),
            ) from exc
        selected = [
            label
            for label in parse_relevant_annotation_labels(current_content)
            if label in available_ids
        ]
    # If the editor submits a list, validate its identifiers against the
    # proposed ontology and preserve the user's order.
    else:
        selected = []
        seen: set[str] = set()
        for raw_label in annotation_labels:
            label = str(raw_label or "").strip()
            if not label or any(character.isspace() for character in label):
                raise HTTPException(
                    status_code=400,
                    detail="Annotation labellist entries must be non-empty identifiers.",
                )
            if label not in seen:
                seen.add(label)
                selected.append(label)
        unknown = sorted(set(selected) - available_ids)
        if unknown:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Annotation labellist contains identifiers that are not "
                    "available in this ontology: " + ", ".join(unknown)
                ),
            )

    if not selected:
        raise HTTPException(
            status_code=400,
            detail="At least one available annotation label must be selected.",
        )
    return selected, "\n".join(selected) + "\n"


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
    branch_context: branch_storage.BranchContext,
    session_id: str,
    owner_user_id: str,
    kind: str,
    http_request: Request,
    message: str,
) -> None:
    await safe_delete_ontology_entry(placeholder_id, branch_context)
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

    return {
        "success": True,
        "message": _tr(
            http_request,
            "ontology.rejected_deleted",
            regest_id=request.regest_id,
            version=request.version,
        ),
    }


async def _persist_ontology_tbox(
    *,
    branch_context: branch_storage.BranchContext,
    regest_id: str,
    version: str,
    tbox: str,
    updates: dict[str, Any],
) -> Any | None:
    """Persist and verify ontology TBox content before reporting success."""
    return await _persist_ontology_updates(
        branch_context=branch_context,
        regest_id=regest_id,
        lookup_version=version,
        updates={**updates, "tbox": tbox},
    )


async def _persist_ontology_abox(
    *,
    branch_context: branch_storage.BranchContext,
    regest_id: str,
    version: str,
    abox: str,
    updates: dict[str, Any],
) -> Any | None:
    """Persist and verify ontology ABox content before reporting success."""
    return await _persist_ontology_updates(
        branch_context=branch_context,
        regest_id=regest_id,
        lookup_version=version,
        updates={**updates, "abox": abox},
    )


async def _persist_ontology_merge_graphs(
    *,
    branch_context: branch_storage.BranchContext,
    regest_id: str,
    version: str,
    tbox: str,
    abox: str,
    updates: dict[str, Any],
) -> Any | None:
    """Persist and verify ontology TBox and ABox content before reporting success."""
    return await _persist_ontology_updates(
        branch_context=branch_context,
        regest_id=regest_id,
        lookup_version=version,
        updates={**updates, "tbox": tbox, "abox": abox},
    )


async def _persist_ontology_updates(
    *,
    branch_context: branch_storage.BranchContext,
    regest_id: str,
    lookup_version: str,
    updates: dict[str, Any],
) -> Any | None:
    """Persist ontology updates and verify the expected field values."""
    if "version" in updates:
        raise ValueError(
            "Ontology versions are immutable; insert a new ontology document instead."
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


async def _create_published_ontology_version(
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


def _build_ontology_files_response(
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
    base_ref_name: str | None = None,
) -> dict[str, Any]:
    files: dict[str, dict[str, Any] | None] = {}
    context_entry = generation_context_entry()

    for file_key, file_path in (
        ("ttl_raw", context_entry.raw_path),
        ("ttl_processed", context_entry.processed_path),
    ):
        try:
            content, commit_sha, blob_sha = _get_file_from_ref(
                ONTOLOGY_REPO_NAME,
                file_path,
                ref_type=ref_type,
                ref_name=ref_name,
            )
            files[file_key] = {
                "content": content,
                "path": file_path,
                "commit_sha": commit_sha,
                "blob_sha": blob_sha,
                "ttl_sha256": ttl_sha256(content),
            }
        except requests.RequestException as exc:
            logger.warning("Warning: Could not fetch %s: %s", file_path, exc)
            files[file_key] = None

    processed = files.get("ttl_processed") or {}
    ontology_ref = None
    if processed.get("content"):
        ontology_ref = build_ontology_ref(
            ref_type=ref_type,
            ref_name=ref_name,
            base_ref_name=base_ref_name,
            commit_sha=processed.get("commit_sha"),
            ttl_content=processed["content"],
            file_path=processed["path"],
            repo_name=ONTOLOGY_REPO_NAME,
        ).model_dump()

    return {
        "success": True,
        "ref_type": ref_type,
        "ref_name": ref_name,
        "base_ref_name": base_ref_name,
        "files": files,
        "ontology_ref": ontology_ref,
    }


def _get_manifest_processed_contents_from_ref(
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
) -> dict[str, str]:
    contents: dict[str, str] = {}
    for entry in ontology_file_manifest():
        content, _, _ = _get_file_from_ref(
            ONTOLOGY_REPO_NAME,
            entry.processed_path,
            ref_type=ref_type,
            ref_name=ref_name,
        )
        contents[entry.id] = content
    return contents


def _get_manifest_processed_contents_for_version(
    ontology_version: str,
    *,
    branch_slug: str,
) -> dict[str, str]:
    return _get_manifest_processed_contents_from_ref(
        ref_type="tag",
        ref_name=build_scoped_tag_name(branch_slug, ontology_version),
    )


async def _build_ontology_viewer_response(
    *,
    tag: str,
    branch: str,
) -> dict[str, Any]:
    branch_context = await branch_storage.resolve_branch_context(branch)
    scoped_tag = build_scoped_tag_name(branch_context.branch_slug, tag)

    files: list[dict[str, Any]] = []
    ontology_ref = None
    context_entry = generation_context_entry()
    for entry in ontology_file_manifest():
        try:
            raw_ttl, _, _ = _get_file_from_ref(
                ONTOLOGY_REPO_NAME,
                entry.raw_path,
                ref_type="tag",
                ref_name=scoped_tag,
            )
            processed_ttl, commit_sha, blob_sha = _get_file_from_ref(
                ONTOLOGY_REPO_NAME,
                entry.processed_path,
                ref_type="tag",
                ref_name=scoped_tag,
            )
        except requests.RequestException as exc:
            logger.warning("Warning: Could not fetch ontology viewer file %s: %s", entry.id, exc)
            raise HTTPException(
                status_code=404,
                detail=f"Ontology file {entry.filename} is not available for this version.",
            ) from exc

        if not processed_ttl.strip():
            raise HTTPException(
                status_code=404,
                detail=f"Processed ontology TTL is not available for {entry.filename}.",
            )

        model = ontology_viewer.build_ontology_viewer_model(
            ttl_content=processed_ttl,
            branch=branch_context.branch_slug,
            version=f"{scoped_tag}:{entry.id}",
        )
        files.append(
            {
                "id": entry.id,
                "label": entry.label,
                "filename": entry.filename,
                "raw_path": entry.raw_path,
                "processed_path": entry.processed_path,
                "raw_ttl": raw_ttl,
                "processed_ttl_sha256": ttl_sha256(processed_ttl),
                "blob_sha": blob_sha,
                "commit_sha": commit_sha,
                "model": model,
            }
        )
        if entry.id == context_entry.id:
            ontology_ref = build_ontology_ref(
                ref_type="tag",
                ref_name=scoped_tag,
                base_ref_name=branch_context.branch_slug,
                commit_sha=commit_sha,
                ttl_content=processed_ttl,
                file_path=entry.processed_path,
                repo_name=ONTOLOGY_REPO_NAME,
            ).model_dump()

    return {
        "success": True,
        "version": scoped_tag,
        "files": files,
        "ontology_ref": ontology_ref,
    }


async def _upload_ontology_files_to_github(
    *,
    payload: OntologyUploadRequest | OntologyMergePublishRequest,
    http_request: Request,
    current_user: dict[str, Any],
    branch_context: branch_storage.BranchContext | None = None,
) -> tuple[dict[str, Any], branch_storage.BranchContext]:
    version_identity = payload.ontology_identity
    resolved_branch_context = (
        branch_context
        or await branch_storage.resolve_branch_context(version_identity.branch)
    )
    ontology_files = getattr(payload, "ontology_files", None)
    if isinstance(payload, OntologyUploadRequest) or ontology_files:
        raw_contents = _raw_ontology_contents_from_uploads(ontology_files or [])
    else:
        # Compatibility bridge for older merge-publish callers that still submit
        # only the generation-context file.
        generation_entry = next(
            entry for entry in ontology_file_manifest() if entry.generation_context
        )
        raw_contents = {}
        for entry in ontology_file_manifest():
            if entry.id == generation_entry.id:
                raw_contents[entry.id] = str(getattr(payload, "ttl_content", "") or "")
            else:
                raw_contents[entry.id], _ = _get_file_from_branch(
                    ONTOLOGY_REPO_NAME,
                    entry.raw_path,
                    resolved_branch_context.github_branch,
                )
        for ttl_content in raw_contents.values():
            _validate_turtle_content(ttl_content)

    return await _write_ontology_file_release_to_github(
        version_identity=version_identity,
        raw_contents=raw_contents,
        annotation_labels=getattr(payload, "annotation_labels", None),
        changelog_entry=payload.changelog_entry,
        commit_prefix=payload.commit_prefix,
        http_request=http_request,
        current_user=current_user,
        branch_context=resolved_branch_context,
    )


async def _write_ontology_file_release_to_github(
    *,
    version_identity: OntologyVersionIdentity,
    raw_contents: dict[str, str],
    annotation_labels: list[str] | None,
    changelog_entry: str,
    commit_prefix: str | None,
    http_request: Request,
    current_user: dict[str, Any],
    branch_context: branch_storage.BranchContext,
    update_latest_version: bool = True,
    include_existing_changelog: bool = True,
    actor_action: str = "Uploaded by",
) -> tuple[dict[str, Any], branch_storage.BranchContext]:
    prefix = commit_prefix or "[RELEASE]"
    ver = version_identity.version

    logger.info("Processing ontology file set for version %s...", ver)

    logger.info("Processing ontology file set...")
    processed_contents = _process_ontology_file_set(raw_contents)

    selected_labels, annotation_labels_content = _resolve_release_annotation_labels(
        processed_contents=processed_contents,
        annotation_labels=annotation_labels,
        branch=branch_context.github_branch,
    )

    logger.info("Generating annotation guidelines from ontology file set...")
    try:
        guidelines_content = _generate_guidelines_for_processed_files(
            processed_contents,
            annotation_labels_content,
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

    entries_by_id = manifest_by_id()
    for file_id, raw_content in raw_contents.items():
        entry = entries_by_id[file_id]
        logger.info("Uploading raw ontology file %s...", entry.raw_path)
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            entry.raw_path,
            raw_content,
            f"{prefix} add raw TTL {entry.filename} {ver}",
            branch=branch_context.github_branch,
            sha=_get_file_sha(
                ONTOLOGY_REPO_NAME,
                entry.raw_path,
                branch_context.github_branch,
            ),
        )

    for file_id, processed_content in processed_contents.items():
        entry = entries_by_id[file_id]
        logger.info("Uploading processed ontology file %s...", entry.processed_path)
        _put_github_file(
            ONTOLOGY_REPO_NAME,
            entry.processed_path,
            processed_content,
            f"{prefix} update processed TTL {entry.filename} to {ver}",
            branch=branch_context.github_branch,
            sha=_get_file_sha(
                ONTOLOGY_REPO_NAME,
                entry.processed_path,
                branch_context.github_branch,
            ),
        )

    logger.info("Uploading annotation labellist...")
    _put_github_file(
        ONTOLOGY_REPO_NAME,
        ANNOTATION_RELEVANT_LABELS_PATH,
        annotation_labels_content,
        f"{prefix} update annotation labellist for {ver}",
        branch=branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            ANNOTATION_RELEVANT_LABELS_PATH,
            branch_context.github_branch,
        ),
    )

    logger.info("Uploading annotation guidelines...")
    _put_github_file(
        ONTOLOGY_REPO_NAME,
        ANNOTATION_GUIDELINES_PATH,
        guidelines_content,
        f"{prefix} auto-generate guidelines for {ver}",
        branch=branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            ANNOTATION_GUIDELINES_PATH,
            branch_context.github_branch,
        ),
    )

    logger.info("Updating version file...")
    _put_github_file(
        ONTOLOGY_REPO_NAME,
        VERSION_FILE,
        ver + "\n",
        f"{prefix} bump VERSION to {ver}",
        branch=branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            VERSION_FILE,
            branch_context.github_branch,
        ),
    )

    logger.info("Updating changelog...")
    old_changelog_content = ""
    if include_existing_changelog:
        try:
            old_changelog_content, _ = _get_file_from_branch(
                ONTOLOGY_REPO_NAME, CHANGELOG_FILE, branch_context.github_branch
            )
        except Exception as e:
            logger.warning(f"Warning: Could not fetch existing changelog: {e}")
            old_changelog_content = ""

    today = date.today().strftime("%Y-%m-%d")
    actor_name = current_user.get("username") or f"User {current_user['_id']}"
    actor_email = current_user.get("email") or f"{current_user['_id']}@hisqu.de"
    new_entry = (
        f"## {ver} ({today})\n"
        f"{changelog_entry}\n"
        f"_{actor_action} {actor_name} ({actor_email})_\n\n"
    )
    new_changelog_content = new_entry + old_changelog_content

    _put_github_file(
        ONTOLOGY_REPO_NAME,
        CHANGELOG_FILE,
        new_changelog_content,
        f"{prefix} update changelog for {ver}",
        branch=branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            CHANGELOG_FILE,
            branch_context.github_branch,
        ),
    )

    tag_name = version_identity.tag_name
    logger.info("Creating tag %s...", tag_name)
    commit_sha = get_head_commit_sha(
        ONTOLOGY_REPO_NAME, branch_context.github_branch
    )

    create_tag_ref(ONTOLOGY_REPO_NAME, tag_name, commit_sha)
    if update_latest_version:
        await branch_storage.update_branch_latest_version(branch_context.branch_slug, ver)

    _invalidate_cache_urls(
        ONTOLOGY_REPO_NAME,
        ontology_cache_paths()
        + [
            ANNOTATION_GUIDELINES_PATH,
            ANNOTATION_RELEVANT_LABELS_PATH,
            VERSION_FILE,
            CHANGELOG_FILE,
        ],
        tag_name,
        branch_context.github_branch,
    )

    return (
        {
            "success": True,
            "version": ver,
            "tag": tag_name,
            "commit": commit_sha,
            "annotation_labels": selected_labels,
            "files": {
                entry.id: {
                    "raw": entry.raw_path,
                    "processed": entry.processed_path,
                }
                for entry in ontology_file_manifest()
            }
            | {
                "guidelines": ANNOTATION_GUIDELINES_PATH,
                "annotation_labels": ANNOTATION_RELEVANT_LABELS_PATH,
            },
            "message": _tr(http_request, "ontology.upload_success", version=ver),
        },
        branch_context,
    )


def create_ontology_router(
    *,
    schedule_progress_update: Callable[..., None],
) -> APIRouter:
    router = APIRouter()

    # Ontology versioning
    # ---------------------------------------------------------------
    @router.get("/api/github_ontology/manifest")
    async def get_ontology_file_manifest(current_user=Depends(get_current_user)):
        """Return the configured ontology file set used for versioning."""
        return {"success": True, **ontology_manifest_payload()}

    @router.post("/api/github_ontology/annotation-label-options")
    async def get_annotation_label_options(
        payload: OntologyLabelOptionsRequest,
        http_request: Request,
        current_user=Depends(get_current_user),
    ):
        """Extract options and carry-forward selections for a proposed release."""
        try:
            branch_context = await branch_storage.resolve_branch_context(payload.branch)
            raw_contents = _raw_ontology_contents_from_uploads(payload.ontology_files)
            processed_contents = _process_ontology_file_set(raw_contents)
            options = extract_annotation_label_options(processed_contents)
            available_ids = {option["id"] for option in options}

            try:
                current_content, _ = _get_file_from_branch(
                    ONTOLOGY_REPO_NAME,
                    ANNOTATION_RELEVANT_LABELS_PATH,
                    branch_context.github_branch,
                )
                selected_labels = [
                    label
                    for label in parse_relevant_annotation_labels(current_content)
                    if label in available_ids
                ]
            except requests.HTTPError as exc:
                if exc.response is None or exc.response.status_code != 404:
                    raise
                selected_labels = []

            return {
                "success": True,
                "branch": branch_context.branch_slug,
                "options": options,
                "selected_labels": selected_labels,
            }
        except HTTPException:
            raise
        except branch_storage.BranchValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except branch_storage.BranchNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Error extracting annotation label options: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.get("/api/github_ontology/branches")
    async def get_ontology_branches(
        http_request: Request, current_user=Depends(get_current_user)
    ):
        try:
            branches = await branch_storage.list_branches()
            return {
                "success": True,
                "branches": [branch.model_dump() for branch in branches],
            }
        except Exception as exc:
            logger.error("Error fetching ontology branches: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )

    @router.post("/api/github_ontology/branches")
    async def create_ontology_branch(
        payload: OntologyBranchCreateRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        try:
            # Validate branch slug and check that it is not main
            version_identity = payload.ontology_identity
            branch_slug = version_identity.branch
            if branch_slug == branch_storage.MAIN_BRANCH:
                raise HTTPException(
                    status_code=409,
                    detail="The main ontology branch already exists.",
                )

            try:
                # Exit early if branch already exists
                await branch_storage.get_branch(branch_slug)
                raise HTTPException(
                    status_code=409,
                    detail=f"Ontology branch '{branch_slug}' already exists.",
                )
            except branch_storage.BranchNotFoundError:
                pass

            raw_contents = _raw_ontology_contents_from_uploads(payload.ontology_files)

            # First create a new branch on GitHub that is based on main
            # Then write the ontology, auto-generated guidelines, version file
            # and changelog to update with the proper data
            create_branch_ref(ONTOLOGY_REPO_NAME, branch_slug, "main")
            version = version_identity.version

            branch_context = branch_storage.build_branch_context(branch_slug)
            upload_response, _ = await _write_ontology_file_release_to_github(
                version_identity=version_identity,
                raw_contents=raw_contents,
                annotation_labels=payload.annotation_labels,
                changelog_entry=payload.changelog_entry,
                commit_prefix="[BRANCH] ",
                http_request=http_request,
                current_user=current_user,
                branch_context=branch_context,
                update_latest_version=False,
                include_existing_changelog=False,
                actor_action="Branch created by",
            )
            commit_sha = upload_response["commit"]
            tag_name = version_identity.tag_name
            branch_record = await branch_storage.create_branch_record(
                branch_slug=branch_slug,
                branch_name=payload.branch_name,
                creator_id=str(current_user["_id"]),
                latest_version=version,
            )
            return {
                "success": True,
                "branch": branch_record.model_dump(),  # branch slug, annotation_collection, ontology_collection
                "version": version,
                "tag": tag_name,
                "commit": commit_sha,
                "annotation_labels": upload_response.get("annotation_labels", []),
            }
        except HTTPException:
            raise
        except branch_storage.BranchValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except branch_storage.BranchAlreadyExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except requests.RequestException as exc:
            logger.error("Error creating ontology branch on GitHub: %s", exc)
            raise HTTPException(
                status_code=502,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc
        except Exception as exc:
            logger.error("Error creating ontology branch: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.post("/api/github_ontology/branches/import")
    async def import_ontology_branch_examples(
        payload: OntologyBranchImportRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """
        Import entries from one branch to another. This can be done by either specifying a list of regest_ids to import or by copying all entries. The import starts from the latest annotations and copies their linked ontologies (if present) as well.
        """
        try:
            result = await branch_storage.import_latest_branch_examples(
                source_branch=payload.source_branch,
                target_branch=payload.target_branch,
                regest_ids=None if payload.import_all else payload.regest_ids,
                creator_id=str(current_user["_id"]),
                annotator_id=str(current_user["_id"]),
            )
            return {"success": True, **result.model_dump()}
        except branch_storage.BranchValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except branch_storage.BranchNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            logger.error("Error importing branch examples: %s", exc, exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.get("/api/github_ontology/tags")
    async def get_ontology_tags(
        http_request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """Get all available tags from the Ontology-Development repository."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            tag_list = _get_github_tags(ONTOLOGY_REPO_NAME, branch_context.branch_slug)
            return {"success": True, "tags": tag_list}
        except requests.RequestException as e:
            logger.error(f"Error fetching ontology tags from GitHub: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_tags"),
            )

    @router.get("/api/github_ontology/refs")
    async def get_ontology_refs(
        http_request: Request,
        include_tags: bool = True,
        current_user=Depends(get_current_user),
    ):
        """List ontology refs available for branch-aware selection."""
        try:
            branches = await branch_storage.list_branches()
            refs: list[dict[str, Any]] = []

            for branch in branches:
                branch_payload = branch.model_dump()
                github_branch = branch_payload["github_branch"]
                refs.append(
                    {
                        "ref_type": "branch",
                        "ref_name": github_branch,
                        "branch_slug": branch_payload["branch_slug"],
                        "branch_name": branch_payload["branch_name"],
                        "base_ref_name": None,
                        "latest_version": branch_payload.get("latest_version"),
                        "commit_sha": None,
                    }
                )

                if include_tags:
                    for tag in _get_github_tags(
                        ONTOLOGY_REPO_NAME,
                        branch_payload["branch_slug"],
                    ):
                        refs.append(
                            {
                                "ref_type": "tag",
                                "ref_name": tag["scoped_name"],
                                "branch_slug": branch_payload["branch_slug"],
                                "branch_name": branch_payload["branch_name"],
                                "base_ref_name": github_branch,
                                "version": tag["name"],
                                "commit_sha": tag.get("commit"),
                            }
                        )

            return {
                "success": True,
                "repo": (
                    f"HisQu/{ONTOLOGY_REPO_NAME}"
                    if ONTOLOGY_REPO_NAME
                    else DEFAULT_ONTOLOGY_FAMILY_ID
                ),
                "refs": refs,
            }
        except requests.RequestException as exc:
            logger.error("Error fetching ontology refs from GitHub: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_tags"),
            ) from exc
        except Exception as exc:
            logger.error("Error fetching ontology refs: %s", exc, exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.get("/api/github_ontology/files/by-ref")
    async def get_ontology_files_by_ref(
        http_request: Request,
        ref_type: Literal["branch", "tag", "commit"],
        ref_name: str,
        base_ref_name: str | None = None,
        current_user=Depends(get_current_user),
    ):
        """Get raw and processed ontology files from an explicit GitHub ref."""
        try:
            return _build_ontology_files_response(
                ref_type=ref_type,
                ref_name=ref_name,
                base_ref_name=base_ref_name,
            )

        except requests.RequestException as e:
            logger.error(f"Error fetching ontology files from GitHub: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            )

    @router.get("/api/github_ontology/viewer/{tag}")
    async def get_ontology_viewer_model(
        tag,
        http_request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """Get a presentation-oriented ontology viewer model for a tag/version."""
        try:
            return await _build_ontology_viewer_response(tag=tag, branch=branch)

        except HTTPException:
            raise
        except requests.RequestException as e:
            logger.error(f"Error fetching ontology viewer data from GitHub: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            )
        except Exception as exc:
            logger.error("Error building ontology viewer data: %s", exc, exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.get("/api/github_ontology/files/{tag}")
    async def get_ontology_files(
        tag,
        http_request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """Get ttl file (raw and processed) from a tag/version."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            tag = build_scoped_tag_name(branch_context.branch_slug, tag)

            try:
                changelog_entry = get_changelog_entry_for_tag(ONTOLOGY_REPO_NAME, tag)
            except Exception as exc:
                logger.warning(
                    "Warning: Could not fetch changelog for %s: %s", tag, exc
                )
                changelog_entry = ""

            payload = _build_ontology_files_response(
                ref_type="tag",
                ref_name=tag,
                base_ref_name=branch_context.branch_slug,
            )

            return {
                **payload,
                "version": tag,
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
            response, _ = await _upload_ontology_files_to_github(
                payload=payload,
                http_request=http_request,
                current_user=current_user,
            )
            return response

        except requests.RequestException as e:
            logger.error(f"Error uploading ontology files: {e}")
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            )
        except HTTPException:
            raise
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
        branch: str = branch_storage.MAIN_BRANCH,
        current_user=Depends(get_current_user),
    ):
        """Return full-context preview data for the selected model/version."""
        try:
            version_identity = OntologyVersionIdentity(
                branch=branch,
                version=ontology_version,
            )
            branch_context = await branch_storage.resolve_branch_context(
                version_identity.branch
            )
            ttl_content = _get_processed_ontology_content(
                version_identity.version,
                branch_slug=branch_context.branch_slug,
                processed_path=generation_context_entry().processed_path,
            )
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

        if model_name == ONTOLOGY_TEST_MODEL_NAME:
            context_window_tokens = None
            context_window_source = "synthetic"
        else:
            (
                context_window_tokens,
                context_window_source,
            ) = await get_model_context_window(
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

        response_payload: dict[str, Any] = {
            "success": True,
            "model_name": model_name,
            "ontology_identity": version_identity.model_dump(),
            "ontology_version": version_identity.version,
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

        return response_payload

    @router.post("/api/ontology/prompt-preview")
    async def preview_ontology_prompt(
        request: OntologyPromptPreviewRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Return OPA's assembled Stage-1 prompt token report without running generation."""
        try:
            return await ontology_preview.preview_ontology_prompt(
                request=request,
                user_id=str(current_user["_id"]),
            )
        except Exception as exc:
            logger.warning(
                "Could not preview OPA prompt (regest_id=%s, version=%s, model=%s): %s",
                request.regest_id,
                request.ontology_version,
                request.model_name,
                exc,
                exc_info=True,
            )
            return {
                "success": False,
                "message": _tr(http_request, "ontology.failed_load_content"),
                "prompt_estimate_error": str(exc),
            }

    @router.get("/api/ontology/workspace-diagnostics")
    async def get_ontology_workspace_diagnostics(
        http_request: Request,
        branch: str,
        ontology_version: str,
        current_user=Depends(get_current_user),
    ):
        """Return haiu workspace/cache diagnostics for one branch-scoped ontology."""
        try:
            return await ontology_diagnostics.get_ontology_workspace_diagnostics(
                branch=branch,
                ontology_version=ontology_version,
            )
        except Exception:
            logger.exception(
                "Failed to describe ontology workspace for branch=%s version=%s.",
                branch,
                ontology_version,
            )
            return {
                "success": False,
                "message": _tr(http_request, "ontology.failed_load_content"),
            }

    @router.get("/api/models/catalog")
    async def get_model_catalog(
        http_request: Request,
        use_case: str = "general",
        current_user=Depends(get_current_user),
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
        version_identity = request.ontology_identity
        ontology_version = version_identity.version
        include_annotations = bool(request.include_annotations)
        user_id = str(current_user["_id"])
        placeholder_id = None
        branch_context = await branch_storage.resolve_branch_context(
            version_identity.branch
        )
        worker_timeout_seconds = _get_ontology_worker_timeout_seconds()
        dependency = build_ontology_dependency()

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
                branch_context=branch_context,
                regest_id=regest_id,
                annotation_version=annotation_version,
                include_annotations=include_annotations,
                http_request=http_request,
                normalize_annotation_indices=True,
            )
            await ensure_ontology_absent(
                branch_context=branch_context,
                regest_id=regest_id,
                version=version,
                http_request=http_request,
                conflict_message_key="ontology.already_exists_or_generating",
            )

            logger.info(
                "Fetching ontology context from %s/%s...",
                ONTOLOGY_REPO_NAME,
                generation_context_entry().processed_path,
            )
            try:
                resolved_ontology_identity = (
                    await ontology_identity.resolve_tag_ontology_identity(
                        ontology_identity=version_identity,
                        branch_context=branch_context,
                    )
                )
            except Exception as exc:
                logger.exception(
                    "Could not resolve ontology identity for branch=%s version=%s.",
                    branch_context.branch_slug,
                    ontology_version,
                )
                raise HTTPException(
                    status_code=502,
                    detail=_tr(http_request, "ontology.failed_load_content"),
                ) from exc
            ttl_content = resolved_ontology_identity.ttl_content
            ontology_ref = resolved_ontology_identity.ref
            logger.debug(
                "Successfully fetched ontology content. Length: %s chars",
                len(ttl_content),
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
            prompt_preview_cache_key = (
                ontology_preview.prompt_preview_cache_key(
                    user_id=user_id,
                    regest_id=regest_id,
                    branch_slug=branch_context.branch_slug,
                    ontology_version=ontology_version,
                    user_input=request.user_input,
                    min_example_version=request.min_example_version,
                    model_name=request.model_name,
                    context_mode=request.context_mode,
                    include_annotations=include_annotations,
                    use_only_existing_ontology_terms=bool(
                        request.use_only_existing_ontology_terms
                    ),
                    allow_text_interpretation=bool(request.allow_text_interpretation),
                    ontology_ref=ontology_ref,
                )
                if ontology_ref is not None
                else None
            )

            # Create placeholder entry to lock regest.
            try:
                placeholder_id = await create_placeholder_ontology(
                    branch_context=branch_context,
                    regest_id=regest_id,
                    version=version,
                    user_id=user_id,
                    ontology_name=f"Ontology for Regest {regest_id} v{version}",
                    dependency=dependency or None,
                    http_request=http_request,
                )
            except Exception:
                await safe_delete_ontology_entry(placeholder_id, branch_context)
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
                    stage1_prompt_assembly = (
                        await ontology_preview.await_prompt_preview_assembly(
                            prompt_preview_cache_key
                        )
                        if prompt_preview_cache_key
                        else None
                    )
                    generation_request_data = build_ontology_generation_request_data(
                        user_id=user_id,
                        regest_id=regest_id,
                        user_input=request.user_input,
                        min_example_version=request.min_example_version,
                        ttl_content=ttl_content,
                        context_mode=context_mode_policy["effective_context_mode"],
                        use_only_existing_ontology_terms=request.use_only_existing_ontology_terms,
                        allow_text_interpretation=request.allow_text_interpretation,
                        include_annotations=request.include_annotations,
                        ontology_ref=ontology_ref,
                        stage1_prompt_assembly=stage1_prompt_assembly,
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
                    except asyncio.TimeoutError:
                        await _finalize_error_and_cleanup(
                            placeholder_id=placeholder_id,
                            branch_context=branch_context,
                            session_id=session_id,
                            owner_user_id=user_id,
                            kind="ontology",
                            http_request=http_request,
                            message=(
                                "Ontology generation timed out after "
                                f"{worker_timeout_seconds}s while waiting for "
                                "the background workflow."
                            ),
                        )
                        return
                    generated_data = worker_result.get("generated_data")
                    pipeline_error = worker_result.get("pipeline_error")
                    if pipeline_error:
                        await _finalize_error_and_cleanup(
                            placeholder_id=placeholder_id,
                            branch_context=branch_context,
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
                            branch_context=branch_context,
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
                    if ontology_ref:
                        generated_payload = generated_payload.model_copy(
                            update={"ontology_ref": ontology_ref}
                        )
                    if ttl_content:
                        repaired_tbox = _augment_candidate_tbox_with_base_prefixes(
                            generated_payload.tbox,
                            ttl_content,
                        )
                        repaired_abox = _augment_candidate_tbox_with_base_prefixes(
                            generated_payload.abox,
                            ttl_content,
                        )
                        if (
                            repaired_tbox != generated_payload.tbox
                            or repaired_abox != generated_payload.abox
                        ):
                            logger.warning(
                                "Repaired generated ontology prefixes before persistence "
                                "(regest_id=%s version=%s tbox_changed=%s abox_changed=%s).",
                                regest_id,
                                version,
                                repaired_tbox != generated_payload.tbox,
                                repaired_abox != generated_payload.abox,
                            )
                            generated_payload = generated_payload.model_copy(
                                update={
                                    "tbox": repaired_tbox,
                                    "abox": repaired_abox,
                                }
                            )

                    # Update ontology with generated data
                    try:
                        updates = {
                            "explanation": generated_payload.explanation,
                            "tbox": generated_payload.tbox,
                            "abox": generated_payload.abox,
                            "ontology_ref": (
                                ontology_ref.model_dump() if ontology_ref else None
                            ),
                            "ontology_context": generated_payload.ontology_context,
                            "dependency": dependency,
                            **clear_generation_placeholder_fields(),
                        }

                        success = await branch_storage.update_ontology(
                            branch_context, regest_id, version, updates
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
                            "ontology_ref": (
                                ontology_ref.model_dump() if ontology_ref else None
                            ),
                            "ontology_context": generated_payload.ontology_context,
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
                            "dependency": dependency,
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
                            branch_context=branch_context,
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
                        branch_context=branch_context,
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
                worker_timeout_seconds=worker_timeout_seconds,
                ontology_identity=version_identity,
                include_annotations=include_annotations,
                use_only_existing_ontology_terms=bool(
                    request.use_only_existing_ontology_terms
                ),
                allow_text_interpretation=bool(request.allow_text_interpretation),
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
            await safe_delete_ontology_entry(placeholder_id, branch_context)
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
        branch_context = await branch_storage.resolve_branch_context(request.branch)
        worker_timeout_seconds = _get_ontology_worker_timeout_seconds()
        dependency = build_ontology_dependency()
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
                branch_context=branch_context,
                regest_id=regest_id,
                annotation_version=annotation_version,
                include_annotations=include_annotations,
                http_request=http_request,
            )
            await ensure_ontology_absent(
                branch_context=branch_context,
                regest_id=regest_id,
                version=version,
                http_request=http_request,
                conflict_message_key="ontology.already_exists",
            )

            try:
                placeholder_id = await create_placeholder_ontology(
                    branch_context=branch_context,
                    regest_id=regest_id,
                    version=version,
                    user_id=user_id,
                    ontology_name=f"Test Ontology for Regest {regest_id} v{version}",
                    dependency=dependency or None,
                    http_request=http_request,
                )
            except Exception:
                await safe_delete_ontology_entry(placeholder_id, branch_context)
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
                            "dependency": dependency,
                            **clear_generation_placeholder_fields(),
                        }
                        if include_annotations and annotation:
                            updates["annotations"] = [
                                {"annotations_collection_id": annotation.mongo_id}
                            ]

                        success = await branch_storage.update_ontology(
                            branch_context, regest_id, version, updates
                        )
                        if not success:
                            raise Exception(
                                _tr(http_request, "ontology.failed_update_dummy_entry")
                            )

                        # Get updated ontology entry
                        ontology_entry = (
                            await branch_storage.get_ontology_by_id_and_version(
                                branch_context, regest_id, version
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
                                await branch_storage.update_annotated_regest(
                                    branch_context,
                                    regest_id,
                                    annotation_version,
                                    annotation_updates,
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
                            branch_context=branch_context,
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
                        branch_context=branch_context,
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
                worker_timeout_seconds=worker_timeout_seconds,
                ontology_identity=request.ontology_identity,
                include_annotations=include_annotations,
                use_only_existing_ontology_terms=bool(
                    request.use_only_existing_ontology_terms
                ),
                allow_text_interpretation=bool(request.allow_text_interpretation),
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
            await safe_delete_ontology_entry(placeholder_id, branch_context)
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
                content_loader=lambda version: _get_manifest_processed_contents_for_version(
                    version,
                    branch_slug=branch_context.branch_slug,
                ),
                cache_key=(
                    f"{branch_context.branch_slug}:"
                    f"{request.target_ontology_version.strip().lstrip('v')}"
                ),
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

    # Manual draft edits only validate and persist the generated TBox/ABox. The
    # merge-prepare step adapts the generated graphs from the accepted patch plan
    # but leaves final persistence to merge-publish, after Git upload succeeds.
    @router.patch("/api/ontology/merge-review/tbox")
    async def update_ontology_merge_review_tbox(
        request: OntologyMergeTboxUpdateRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Validate and persist only the generated TBox used by merge review."""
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
            persisted = await _persist_ontology_tbox(
                branch_context=branch_context,
                regest_id=request.regest_id,
                version=request.version,
                tbox=request.tbox,
                updates={},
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
        except Exception as exc:
            logger.exception("Error updating ontology merge-review TBox: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.patch("/api/ontology/merge-review/abox")
    async def update_ontology_merge_review_abox(
        request: OntologyMergeAboxUpdateRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Validate and persist only the generated ABox used by merge review."""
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
            persisted = await _persist_ontology_abox(
                branch_context=branch_context,
                regest_id=request.regest_id,
                version=request.version,
                abox=request.abox,
                updates={},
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
        except Exception as exc:
            logger.exception("Error updating ontology merge-review ABox: %s", exc)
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
                content_loader=lambda version: _get_manifest_processed_contents_for_version(
                    version,
                    branch_slug=branch_context.branch_slug,
                ),
                cache_key=(
                    f"{branch_context.branch_slug}:"
                    f"{request.target_ontology_version.strip().lstrip('v')}"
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
        except Exception as exc:
            logger.exception("Error writing ontology merge decision JSON: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.post("/api/ontology/merge-prepare")
    async def prepare_ontology_merge(
        request: OntologyMergePrepareRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Evaluate decisions and prepare a merged ontology when conflict-free."""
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
                content_loader=lambda version: _get_manifest_processed_contents_for_version(
                    version,
                    branch_slug=branch_context.branch_slug,
                ),
                cache_key=(
                    f"{branch_context.branch_slug}:"
                    f"{request.target_ontology_version.strip().lstrip('v')}"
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
        except Exception as exc:
            logger.exception("Error preparing ontology merge: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

    @router.post("/api/ontology/merge-publish")
    async def publish_prepared_ontology_merge(
        request: OntologyMergePublishRequest,
        http_request: Request,
        current_user=Depends(get_authorized_user),
    ):
        """Publish a prepared merge to Git and then finalize the ontology snippet."""
        try:
            branch_context = await branch_storage.resolve_branch_context(request.branch)
            published_version = request.ontology_identity.version
            source_ontology = await branch_storage.get_ontology_by_id_and_version(
                branch_context,
                request.regest_id,
                request.version,
            )
            if not source_ontology:
                raise HTTPException(
                    status_code=404,
                    detail=_tr(
                        http_request,
                        "ontology.not_found_for_version",
                        regest_id=request.regest_id,
                        version=request.version,
                    ),
                )

            if request.version != published_version:
                existing_published = (
                    await branch_storage.get_ontology_by_id_and_version(
                        branch_context,
                        request.regest_id,
                        published_version,
                    )
                )
                if existing_published and str(existing_published.mongo_id) != str(
                    source_ontology.mongo_id
                ):
                    raise HTTPException(
                        status_code=409,
                        detail=_tr(
                            http_request,
                            "ontology.failed_update_for_version",
                            regest_id=request.regest_id,
                            version=published_version,
                        ),
                    )

            await asyncio.to_thread(validate_generated_tbox, request.tbox)
            await asyncio.to_thread(validate_generated_abox, request.abox)

            upload_response, _ = await _upload_ontology_files_to_github(
                payload=request,
                http_request=http_request,
                current_user=current_user,
                branch_context=branch_context,
            )

            published_annotations: list[dict[str, Any]] | None = None
            annotation = None
            if request.annotation_version:
                annotation = (
                    await branch_storage.get_annotated_regest_by_id_and_version(
                        branch_context,
                        request.regest_id,
                        request.annotation_version,
                    )
                )
                if annotation:
                    published_annotations = [
                        {"annotations_collection_id": annotation.mongo_id}
                    ]
                else:
                    logger.warning(
                        "Annotation not found while publishing merge: %s v%s",
                        request.regest_id,
                        request.annotation_version,
                    )

            persisted_ontology = await _create_published_ontology_version(
                branch_context=branch_context,
                source_ontology=source_ontology,
                published_version=published_version,
                tbox=request.tbox,
                abox=request.abox,
                annotations=published_annotations,
            )
            if not persisted_ontology:
                raise HTTPException(
                    status_code=400,
                    detail=_tr(
                        http_request,
                        "ontology.failed_update_for_version",
                        regest_id=request.regest_id,
                        version=published_version,
                    ),
                )

            if annotation:
                await branch_storage.update_annotated_regest(
                    branch_context,
                    request.regest_id,
                    request.annotation_version,
                    {
                        "ontology": {
                            "ontology_collection_id": persisted_ontology.mongo_id,
                        }
                    },
                )

            return {
                **upload_response,
                "ontology_id": str(persisted_ontology.mongo_id),
                "snippet_persisted": True,
                "abox_persisted": True,
            }
        except HTTPException:
            raise
        except requests.RequestException as exc:
            logger.error("Error publishing ontology merge to GitHub: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc
        except MergeReviewError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Error publishing ontology merge: %s", exc)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from exc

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
            branch_context = await branch_storage.resolve_branch_context(request.branch)
            annotation_version = (request.annotation_version or "").strip()
            annotation = None
            if annotation_version:
                annotation = (
                    await branch_storage.get_annotated_regest_by_id_and_version(
                        branch_context,
                        request.regest_id,
                        annotation_version,
                    )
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

    if not any(
        getattr(route, "path", None) == "/api/ontology/prompt-preview"
        for route in router.routes
    ):
        router.add_api_route(
            "/api/ontology/prompt-preview",
            preview_ontology_prompt,
            methods=["POST"],
        )

    return router
