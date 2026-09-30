"""Retained historical ontology publication routes."""

from __future__ import annotations

from .error_contracts import domain_errors, server_failure

import asyncio
import logging
from datetime import date
from typing import Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from rdflib import Graph
from rdflib.exceptions import ParserError

from .. import branch_storage
from ..annotation_guidelines import generate_annotation_guidelines
from ..api_models import (
    OntologyMergePublishRequest,
    OntologyUploadRequest,
)
from ..auth import get_authorized_user
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    CHANGELOG_FILE,
    ONTOLOGY_REPO_NAME,
    ONTOLOGY_TTL_PROCESSED,
    ONTOLOGY_TTL_RAW,
    VERSION_FILE,
    _get_file_from_branch,
    _get_file_from_ref,
    _get_file_sha,
    invalidate_snapshot_refs,
    _put_github_file,
    create_tag_ref,
    get_head_commit_sha,
)
from ..generation_placeholders import clear_generation_placeholder_fields
from ..application_settings import ApplicationSettings
from ..runtime.snapshots import get_snapshot_source
from ..datamodel_snapshots.source import SnapshotSourceError
from ..ontology_merge_review import (
    MergeReviewError,
    validate_generated_abox,
    validate_generated_tbox,
)
from ..i18n import tr as _tr

from rg_ontology_processor import process_ttl_content


from .ontology_review import _persist_ontology_updates

logger = logging.getLogger(__name__)


def _validate_turtle_content(ttl_content: str) -> None:
    """Validate that the provided Turtle content is syntactically correct."""
    try:
        Graph().parse(data=ttl_content, format="turtle")
    except (SyntaxError, ValueError, ParserError) as exc:
        error_message = str(exc).strip() or exc.__class__.__name__
        raise HTTPException(
            status_code=400,
            detail=f"Invalid Turtle/RDF syntax: {error_message}",
        ) from exc


async def _upload_ontology_files_to_github(
    *,
    payload: OntologyUploadRequest | OntologyMergePublishRequest,
    http_request: Request,
    current_user: dict[str, Any],
    branch_context: branch_storage.BranchContext | None = None,
) -> tuple[dict[str, Any], branch_storage.BranchContext]:
    version_identity = payload.ontology_identity
    prefix = payload.commit_prefix or "[RELEASE]"
    ver = version_identity.version

    logger.info(f"Processing ontology file for version {ver}...")

    _validate_turtle_content(payload.ttl_content)
    resolved_branch_context = (
        branch_context
        or await branch_storage.resolve_branch_context(version_identity.branch)
    )
    source = get_snapshot_source()
    try:
        publish_base = await asyncio.to_thread(
            source.resolve_ref, f"HisQu/{ONTOLOGY_REPO_NAME}", "branch",
            resolved_branch_context.github_branch,
        )
    except (SnapshotSourceError, requests.RequestException) as error:
        raise HTTPException(409, "The current publication branch could not be verified.") from error

    logger.info("  Processing TTL content...")
    processed_ttl_content = process_ttl_content(payload.ttl_content)

    logger.info("Generating annotation guidelines from ontology...")
    with domain_errors():
        annotation_label_classes_content, _, _ = _get_file_from_ref(
            ONTOLOGY_REPO_NAME, "files/raw/annotation_label_classes.md",
            ref_type="commit", ref_name=publish_base.commit_sha,
        )
        guidelines_content = generate_annotation_guidelines(
            processed_ttl_content,
            annotation_label_classes_content,
        )

    logger.info("Uploading raw file...")
    try:
        await asyncio.to_thread(source.require_fresh_for_publish, publish_base)
    except (SnapshotSourceError, requests.RequestException) as error:
        raise HTTPException(409, "The publication branch changed or is unavailable; review again.") from error
    _put_github_file(
        ONTOLOGY_REPO_NAME,
        ONTOLOGY_TTL_RAW,
        payload.ttl_content,
        f"{prefix} add raw TTL {ver}",
        branch=resolved_branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_TTL_RAW,
            resolved_branch_context.github_branch,
        ),
    )

    logger.info("Uploading processed file...")
    _put_github_file(
        ONTOLOGY_REPO_NAME,
        ONTOLOGY_TTL_PROCESSED,
        processed_ttl_content,
        f"{prefix} update processed TTL to {ver}",
        branch=resolved_branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            ONTOLOGY_TTL_PROCESSED,
            resolved_branch_context.github_branch,
        ),
    )

    logger.info("Uploading annotation guidelines...")
    _put_github_file(
        ONTOLOGY_REPO_NAME,
        ANNOTATION_GUIDELINES_PATH,
        guidelines_content,
        f"{prefix} auto-generate guidelines for {ver}",
        branch=resolved_branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            ANNOTATION_GUIDELINES_PATH,
            resolved_branch_context.github_branch,
        ),
    )

    logger.info("Updating version file...")
    _put_github_file(
        ONTOLOGY_REPO_NAME,
        VERSION_FILE,
        ver + "\n",
        f"{prefix} bump VERSION to {ver}",
        branch=resolved_branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            VERSION_FILE,
            resolved_branch_context.github_branch,
        ),
    )

    logger.info("Updating changelog...")
    try:
        old_changelog_content, _ = _get_file_from_branch(
            ONTOLOGY_REPO_NAME, CHANGELOG_FILE, resolved_branch_context.github_branch
        )
    except requests.RequestException as e:
        logger.warning("Could not fetch optional changelog (%s)", type(e).__name__)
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
        branch=resolved_branch_context.github_branch,
        sha=_get_file_sha(
            ONTOLOGY_REPO_NAME,
            CHANGELOG_FILE,
            resolved_branch_context.github_branch,
        ),
    )

    tag_name = version_identity.tag_name
    logger.info("Creating tag %s...", tag_name)
    commit_sha = get_head_commit_sha(
        ONTOLOGY_REPO_NAME, resolved_branch_context.github_branch
    )

    create_tag_ref(ONTOLOGY_REPO_NAME, tag_name, commit_sha)
    await branch_storage.update_branch_latest_version(
        resolved_branch_context.branch_slug, ver
    )

    invalidate_snapshot_refs(
        ONTOLOGY_REPO_NAME,
        tag_name=tag_name, branch=resolved_branch_context.github_branch,
    )

    return (
        {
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
        },
        resolved_branch_context,
    )


def require_legacy_publication(source_settings: ApplicationSettings) -> None:
    if (source_settings.snapshot_catalog is not None
            or source_settings.workflow.publication_repository is not None):
        raise HTTPException(
            409,
            "This project uses reviewed thread publication. Prepare and approve the "
            "exact contract through /api/threads/{thread_id}/publication/prepare; "
            "legacy uploads and branch release creation are unavailable.",
        )


def create_ontology_publication_router(source_settings: ApplicationSettings) -> APIRouter:
    router = APIRouter()

    @router.post("/api/github_ontology/upload")
    async def upload_ontology_files(
        payload: OntologyUploadRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, object]:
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
        require_legacy_publication(source_settings)
        with domain_errors():
            try:
                response, _ = await _upload_ontology_files_to_github(
                    payload=payload,
                    http_request=http_request,
                    current_user=current_user,
                )
                return response

            except requests.RequestException as e:
                raise server_failure(e) from None

    @router.post("/api/ontology/merge-publish")
    async def publish_prepared_ontology_merge(
        request: OntologyMergePublishRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, object]:
        """Publish a prepared merge to Git and then finalize the ontology snippet."""
        require_legacy_publication(source_settings)
        with domain_errors():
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

                ontology_updates: dict[str, Any] = {
                    "version": published_version,
                    "tbox": request.tbox,
                    "abox": request.abox,
                    **clear_generation_placeholder_fields(),
                }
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
                        ontology_updates["annotations"] = [
                            {"annotations_collection_id": annotation.mongo_id}
                        ]
                    else:
                        logger.warning(
                            "Annotation not found while publishing merge: %s v%s",
                            request.regest_id,
                            request.annotation_version,
                        )

                persisted_ontology = await _persist_ontology_updates(
                    branch_context=branch_context,
                    regest_id=request.regest_id,
                    lookup_version=request.version,
                    updates=ontology_updates,
                    result_version=published_version,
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

                if annotation and request.annotation_version is not None:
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
                raise server_failure(exc) from None
            except MergeReviewError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router
