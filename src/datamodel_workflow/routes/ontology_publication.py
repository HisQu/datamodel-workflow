"""Retained historical ontology publication routes."""

from __future__ import annotations


from .ontology_responses import (
    OntologyPublicationResponse,
    OntologyMergePublishedResponse,
)
from datamodel_workflow.http_transport.errors import domain_errors, server_failure

import asyncio
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from ..http_transport.project_access import (
    ProjectAuthorizer,
    project_permission_dependency,
)
from ..projects.permissions import Permission
from ..rdf.graphs import RdfParseError, parse_rdf_syntax

from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..annotation.guideline_generation import generate_annotation_guidelines
from ..annotation.label_selection import resolve_annotation_label_selection
from ..http_transport.request_payloads import (
    OntologyFileUpload,
    OntologyMergePublishRequest,
    OntologyUploadRequest,
)
from ..http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.datamodel.sources.defaults import (
    ANNOTATION_GUIDELINES_PATH,
    ANNOTATION_RELEVANT_LABELS_PATH,
)
from ..runtime.github import (
    CHANGELOG_FILE,
    ONTOLOGY_REPO_NAME,
    VERSION_FILE,
    read_github_file_at_ref,
    create_tag_ref,
    get_head_commit_sha,
    get_tag_ref_sha,
)
from ..github_errors import GitHubPublicationConflictError
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.datamodel.sources.file_manifest import (
    OntologyManifestError,
    generation_context_entry,
    ontology_file_manifest,
    validate_complete_file_ids,
)
from datamodel_workflow.datamodel.sources.references import OntologyVersionIdentity
from datamodel_workflow.datamodel.merge.review import (
    validate_generated_abox,
    validate_generated_tbox,
)
from ..i18n import tr as _tr

from rg_ontology_processor import OntologyProcessingError, process_ttl_contents


from ..runtime.ontology_records import create_published_ontology_version
from ..runtime.ontology_source import read_optional_release_file, publish_release_files
from ..runtime.io_failures import SOURCE_FAILURES

logger = logging.getLogger(__name__)


def _validate_turtle_content(ttl_content: str) -> None:
    if not ttl_content.strip():
        raise InvalidRequest(
            "Ontology Turtle content is empty.",
            code="ontology.publication.turtle_empty",
        )
    try:
        parse_rdf_syntax(ttl_content, "turtle")
    except RdfParseError:
        raise InvalidRequest(
            "Invalid Turtle/RDF syntax.", code="ontology.publication.turtle_syntax"
        ) from None


def raw_ontology_contents_from_uploads(
    ontology_files: list[OntologyFileUpload],
) -> dict[str, str]:
    raw_contents: dict[str, str] = {}
    for uploaded in ontology_files:
        file_id = uploaded.id.strip()
        if not file_id:
            raise InvalidRequest(
                "Ontology file identifiers must be non-empty.",
                code="ontology.publication.file_id_empty",
            )
        if file_id in raw_contents:
            raise InvalidRequest(
                "Ontology file identifiers must be unique.",
                code="ontology.manifest.file_ids_duplicate",
            )
        _validate_turtle_content(uploaded.ttl_content)
        raw_contents[file_id] = uploaded.ttl_content
    validate_complete_file_ids(raw_contents)
    return {entry.id: raw_contents[entry.id] for entry in ontology_file_manifest()}


def process_ontology_file_set(raw_contents: dict[str, str]) -> dict[str, str]:
    validate_complete_file_ids(raw_contents)
    try:
        processed: dict[str, str] = process_ttl_contents(raw_contents)
    except OntologyProcessingError:
        raise InvalidRequest(
            "Ontology files could not be processed; check labels and Turtle content.",
            code="ontology.publication.processing_invalid",
        ) from None
    try:
        validate_complete_file_ids(processed)
    except OntologyManifestError:
        raise IntegrityViolation(
            "Processed ontology file set does not match the manifest."
        ) from None
    return {entry.id: processed[entry.id] for entry in ontology_file_manifest()}


def _resolve_release_annotation_labels(
    *,
    processed_contents: dict[str, str],
    annotation_labels: list[str] | None,
    expected_head: str,
) -> tuple[list[str], str]:
    existing = (
        read_optional_release_file(ANNOTATION_RELEVANT_LABELS_PATH, expected_head)
        if annotation_labels is None
        else None
    )
    return resolve_annotation_label_selection(
        processed_contents,
        annotation_labels,
        existing_content=existing,
    )


@dataclass(frozen=True, slots=True)
class PreparedOntologyRelease:
    files: Mapping[str, str]
    annotation_labels: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OntologyReleasePublication:
    """One prepared upload or initial branch release against its reviewed head."""

    version_identity: OntologyVersionIdentity
    prepared_release: PreparedOntologyRelease
    branch_context: branch_storage.BranchContext
    changelog_entry: str
    commit_prefix: str | None = None
    expected_head: str | None = None
    purpose: Literal["upload", "branch_creation"] = "upload"


def prepare_ontology_file_release(
    raw_contents: dict[str, str],
    annotation_labels: list[str] | None,
    expected_head: str,
) -> PreparedOntologyRelease:
    processed = process_ontology_file_set(raw_contents)
    labels, labels_content = _resolve_release_annotation_labels(
        processed_contents=processed,
        annotation_labels=annotation_labels,
        expected_head=expected_head,
    )
    guidelines = generate_annotation_guidelines(processed, labels_content)
    files = {
        path: content
        for entry in ontology_file_manifest()
        for path, content in (
            (entry.raw_path, raw_contents[entry.id]),
            (entry.processed_path, processed[entry.id]),
        )
    }
    files.update(
        {
            ANNOTATION_RELEVANT_LABELS_PATH: labels_content,
            ANNOTATION_GUIDELINES_PATH: guidelines,
        }
    )
    return PreparedOntologyRelease(MappingProxyType(files), tuple(labels))


def _publication_base(branch: str) -> str:
    try:
        return get_head_commit_sha(ONTOLOGY_REPO_NAME, branch)
    except SOURCE_FAILURES:
        raise HTTPException(
            409, "The current publication branch could not be verified."
        ) from None


async def _upload_ontology_files_to_github(
    *,
    payload: OntologyUploadRequest | OntologyMergePublishRequest,
    http_request: Request,
    current_user: dict[str, Any],
    branch_context: branch_storage.BranchContext | None = None,
) -> tuple[dict[str, Any], branch_storage.BranchContext]:
    identity = payload.ontology_identity
    context = branch_context or await branch_storage.resolve_branch_context(
        identity.branch
    )
    expected_head = _publication_base(context.github_branch)
    if isinstance(payload, OntologyUploadRequest) or payload.ontology_files:
        raw_contents = raw_ontology_contents_from_uploads(payload.ontology_files)
    else:
        raw_contents = {}
        for entry in ontology_file_manifest():
            content = (
                payload.ttl_content or ""
                if entry.id == generation_context_entry().id
                else read_github_file_at_ref(
                    ONTOLOGY_REPO_NAME,
                    entry.raw_path,
                    ref_type="commit",
                    ref_name=expected_head,
                )[0]
            )
            _validate_turtle_content(content)
            raw_contents[entry.id] = content
    return await publish_ontology_file_release(
        publication=OntologyReleasePublication(
            version_identity=identity,
            prepared_release=prepare_ontology_file_release(
                raw_contents, payload.annotation_labels, expected_head
            ),
            changelog_entry=payload.changelog_entry,
            commit_prefix=payload.commit_prefix,
            branch_context=context,
            expected_head=expected_head,
        ),
        http_request=http_request,
        current_user=current_user,
    )


async def publish_ontology_file_release(
    *,
    publication: OntologyReleasePublication,
    http_request: Request,
    current_user: dict[str, Any],
) -> tuple[dict[str, Any], branch_storage.BranchContext]:
    branch_context = publication.branch_context
    expected_head = publication.expected_head or _publication_base(
        branch_context.github_branch
    )
    tag_name = publication.version_identity.tag_name
    if get_tag_ref_sha(ONTOLOGY_REPO_NAME, tag_name) is not None:
        raise HTTPException(409, "This ontology release already exists.")
    files = dict(publication.prepared_release.files)
    previous = (
        read_optional_release_file(CHANGELOG_FILE, expected_head) or ""
        if publication.purpose == "upload"
        else ""
    )
    actor = current_user.get("username") or f"User {current_user['_id']}"
    email = current_user.get("email") or f"{current_user['_id']}@hisqu.de"
    version = publication.version_identity.version
    actor_action = (
        "Uploaded by" if publication.purpose == "upload" else "Branch created by"
    )
    changelog = (
        f"## {version} ({date.today():%Y-%m-%d})\n{publication.changelog_entry}\n"
        f"_{actor_action} {actor} ({email})_\n\n" + previous
    )
    files.update({VERSION_FILE: version + "\n", CHANGELOG_FILE: changelog})
    try:
        commit = publish_release_files(
            files,
            f"{publication.commit_prefix or '[RELEASE]'} release ontology {version}",
            branch_context.github_branch,
            expected_head,
        )
        create_tag_ref(ONTOLOGY_REPO_NAME, tag_name, commit)
    except GitHubPublicationConflictError:
        raise HTTPException(
            409, "Publication branch or release tag changed; review again."
        ) from None
    if publication.purpose == "upload":
        await branch_storage.update_branch_latest_version(
            branch_context.branch_slug, version
        )
    return (
        {
            "success": True,
            "version": version,
            "tag": tag_name,
            "commit": commit,
            "annotation_labels": list(publication.prepared_release.annotation_labels),
            "files": {
                entry.id: {"raw": entry.raw_path, "processed": entry.processed_path}
                for entry in ontology_file_manifest()
            }
            | {
                "guidelines": ANNOTATION_GUIDELINES_PATH,
                "annotation_labels": ANNOTATION_RELEVANT_LABELS_PATH,
            },
            "message": _tr(http_request, "ontology.upload_success", version=version),
        },
        branch_context,
    )


def require_legacy_publication(allowed: bool) -> None:
    if not allowed:
        raise HTTPException(
            409,
            "This project uses reviewed thread publication. Prepare and approve the "
            "exact contract through /api/threads/{thread_id}/publication/prepare; "
            "legacy uploads and branch release creation are unavailable.",
        )


def create_ontology_publication_router(
    *,
    legacy_publication: bool = True,
    authorize: ProjectAuthorizer | None = None,
) -> APIRouter:
    router = APIRouter(
        dependencies=[
            Depends(
                project_permission_dependency(Permission.ONTOLOGY_PUBLISH, authorize)
            )
        ]
    )

    @router.post(
        "/api/github_ontology/upload",
        response_model=OntologyPublicationResponse,
        response_model_exclude_unset=True,
    )
    async def upload_ontology_files(
        payload: OntologyUploadRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> OntologyPublicationResponse:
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
        require_legacy_publication(legacy_publication)
        with domain_errors():
            try:
                response, _ = await _upload_ontology_files_to_github(
                    payload=payload,
                    http_request=http_request,
                    current_user=current_user,
                )
                return OntologyPublicationResponse.model_validate(response)

            except SOURCE_FAILURES as e:
                raise server_failure(e) from None

    @router.post(
        "/api/ontology/merge-publish",
        response_model=OntologyMergePublishedResponse,
        response_model_exclude_unset=True,
    )
    async def publish_prepared_ontology_merge(
        request: OntologyMergePublishRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> OntologyMergePublishedResponse:
        """Publish a prepared merge to Git and then finalize the ontology snippet."""
        require_legacy_publication(legacy_publication)
        with domain_errors():
            try:
                branch_context = await branch_storage.resolve_branch_context(
                    request.branch
                )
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

                persisted_ontology = await create_published_ontology_version(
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

                return OntologyMergePublishedResponse.model_validate(
                    {
                        **upload_response,
                        "ontology_id": str(persisted_ontology.mongo_id),
                        "snippet_persisted": True,
                        "abox_persisted": True,
                    }
                )
            except HTTPException:
                raise
            except SOURCE_FAILURES as exc:
                raise server_failure(exc) from None

    return router
