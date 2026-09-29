import asyncio
import json
import logging
import os
from datetime import date
from typing import Any, Literal

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from MongoDBAPI.annotated import get_collection
from rdflib import Graph
from pydantic import ValidationError

from .. import branch_storage
from ..annotation_guidelines import generate_annotation_guidelines
from ..api_models import (
    OntologyMergeAboxUpdateRequest,
    OntologyBranchCreateRequest,
    OntologyBranchImportRequest,
    OntologyAcceptRequest,
    OntologyMergeDecisionDebugRequest,
    OntologyMergePrepareRequest,
    OntologyMergePublishRequest,
    OntologyMergeReviewRequest,
    OntologyMergeTboxUpdateRequest,
    OntologyRejectRequest,
    OntologyReviewRequest,
    OntologyReviewResponse,
    OntologyUploadRequest,
)
from ..auth import get_authorized_user, get_authorized_root_user, get_current_user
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
    _get_github_tags,
    _get_processed_ontology_content,
    invalidate_snapshot_refs,
    _put_github_file,
    build_scoped_tag_name,
    create_branch_ref,
    create_tag_ref,
    get_changelog_entry_for_tag,
    get_head_commit_sha,
)
from ..generation_placeholders import clear_generation_placeholder_fields
from ..github_errors import MovedReleaseTagError
from ..ontology_contracts import (
    OntologyGeneratedData,
)
from ..ontology_refs import (
    DEFAULT_ONTOLOGY_FAMILY_ID,
)
from ..application_settings import ApplicationSettings
from ..projects.config import DatamodelSourceConfig
from ..projects.context import ActorRef, DatamodelSelector, RunContext
from ..services.ontology_files import (
    ProjectAccessError,
    build_ontology_files_response,
    configuration_sha256,
    read_ontology_files,
)
from ..ontology_payloads import build_generated_data_from_entry
from ..runtime.snapshots import get_snapshot_source
from ..datamodel_snapshots.source import SnapshotSourceError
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
from ..services import (
    ontology_diagnostics,
    ontology_viewer,
)

from rg_ontology_processor import process_ttl_content

DB_NAME = branch_storage.DB_NAME

logger = logging.getLogger(__name__)


def _validate_turtle_content(ttl_content: str) -> None:
    """Validate that the provided Turtle content is syntactically correct."""
    try:
        Graph().parse(data=ttl_content, format="turtle")
    except Exception as exc:
        error_message = str(exc).strip() or exc.__class__.__name__
        raise HTTPException(
            status_code=400,
            detail=f"Invalid Turtle/RDF syntax: {error_message}",
        ) from exc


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
    result_version: str | None = None,
) -> Any | None:
    """Persist ontology updates and verify the expected field values."""
    persisted_updates = dict(updates)
    updated = await branch_storage.update_ontology(
        branch_context,
        regest_id,
        lookup_version,
        persisted_updates,
    )
    if not updated:
        return None

    verification_version = result_version or str(
        persisted_updates.get("version") or lookup_version
    )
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


def _build_ontology_files_response(
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
    base_ref_name: str | None = None,
) -> dict[str, Any]:
    # Tag and viewer endpoints still use the compatibility settings adapter.
    return build_ontology_files_response(
        source=DatamodelSourceConfig(repository=ONTOLOGY_REPO_NAME),
        selector=DatamodelSelector(
            ref_type=ref_type, ref_name=ref_name, base_ref_name=base_ref_name,
        ),
        fetch_file=_get_file_from_ref,
    )


async def _build_ontology_viewer_response(
    *,
    tag: str,
    branch: str,
) -> dict[str, Any]:
    branch_context = await branch_storage.resolve_branch_context(branch)
    scoped_tag = build_scoped_tag_name(branch_context.branch_slug, tag)

    payload = await asyncio.to_thread(
        _build_ontology_files_response,
        ref_type="tag",
        ref_name=scoped_tag,
        base_ref_name=branch_context.branch_slug,
    )
    processed_file = (payload.get("files") or {}).get("ttl_processed") or {}
    processed_ttl_content = str(processed_file.get("content") or "")
    if not processed_ttl_content.strip():
        raise HTTPException(
            status_code=404,
            detail="Processed ontology TTL is not available for this version.",
        )

    model = await asyncio.to_thread(
        ontology_viewer.build_ontology_viewer_model,
        ttl_content=processed_ttl_content,
        branch=branch_context.branch_slug,
        version=scoped_tag,
    )
    return {
        "success": True,
        "version": scoped_tag,
        "model": model,
        "raw_ttl": processed_ttl_content,
        "ontology_ref": payload.get("ontology_ref"),
    }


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
    try:
        annotation_label_classes_content, _, _ = _get_file_from_ref(
            ONTOLOGY_REPO_NAME, "files/raw/annotation_label_classes.md",
            ref_type="commit", ref_name=publish_base.commit_sha,
        )
        guidelines_content = generate_annotation_guidelines(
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


def create_ontology_router(
    *,
    settings: ApplicationSettings | None = None,
) -> APIRouter:
    router = APIRouter()
    # Directly constructed routers use pure defaults. Application startup injects
    # its one resolved object; neither requests nor this factory load private files.
    source_settings = settings if settings is not None else ApplicationSettings()
    source_configuration_sha256 = configuration_sha256(source_settings)

    def require_legacy_publication() -> None:
        if (source_settings.snapshot_catalog is not None
                or source_settings.workflow.publication_repository is not None):
            raise HTTPException(
                409,
                "This project uses reviewed thread publication. Prepare and approve the "
                "exact contract through /api/threads/{thread_id}/publication/prepare; "
                "legacy uploads and branch release creation are unavailable.",
            )

    # Ontology versioning
    # ---------------------------------------------------------------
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
        require_legacy_publication()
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

            _validate_turtle_content(payload.ttl_content)
            processed_ttl_content = process_ttl_content(payload.ttl_content)
            # Guideline generation reads the annotation label definitions from main.
            annotation_label_classes_content, _ = _get_file_from_branch(
                ONTOLOGY_REPO_NAME,
                "files/raw/annotation_label_classes.md",
                "main",
            )
            guidelines_content = generate_annotation_guidelines(
                processed_ttl_content,
                annotation_label_classes_content,
            )

            # First create a new branch on GitHub that is based on main
            # Then write the ontology, auto-generated guidelines, version file
            # and changelog to update with the proper data
            create_branch_ref(ONTOLOGY_REPO_NAME, branch_slug, "main")
            version = version_identity.version
            prefix = "[BRANCH] "

            _put_github_file(
                ONTOLOGY_REPO_NAME,
                ONTOLOGY_TTL_RAW,
                payload.ttl_content,
                f"{prefix} add raw TTL {version}",
                branch=branch_slug,
                sha=_get_file_sha(ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_RAW, branch_slug),
            )
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                ONTOLOGY_TTL_PROCESSED,
                processed_ttl_content,
                f"{prefix} update processed TTL to {version}",
                branch=branch_slug,
                sha=_get_file_sha(
                    ONTOLOGY_REPO_NAME, ONTOLOGY_TTL_PROCESSED, branch_slug
                ),
            )
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                ANNOTATION_GUIDELINES_PATH,
                guidelines_content,
                f"{prefix} auto-generate guidelines for {version}",
                branch=branch_slug,
                sha=_get_file_sha(
                    ONTOLOGY_REPO_NAME, ANNOTATION_GUIDELINES_PATH, branch_slug
                ),
            )
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                VERSION_FILE,
                version + "\n",
                f"{prefix} set VERSION to {version}",
                branch=branch_slug,
                sha=_get_file_sha(ONTOLOGY_REPO_NAME, VERSION_FILE, branch_slug),
            )

            today = date.today().strftime("%Y-%m-%d")
            actor_name = current_user.get("username") or f"User {current_user['_id']}"
            actor_email = current_user.get("email") or f"{current_user['_id']}@hisqu.de"
            changelog_content = (
                f"## {version} ({today})\n"
                f"{payload.changelog_entry}\n"
                f"_Branch created by {actor_name} ({actor_email})_\n\n"
            )
            _put_github_file(
                ONTOLOGY_REPO_NAME,
                CHANGELOG_FILE,
                changelog_content,
                f"{prefix} initialize changelog for {version}",
                branch=branch_slug,
                sha=_get_file_sha(ONTOLOGY_REPO_NAME, CHANGELOG_FILE, branch_slug),
            )

            # build tag name and create tag pointing to the new branch (i.e. dev_test_v0.1.0)
            commit_sha = get_head_commit_sha(ONTOLOGY_REPO_NAME, branch_slug)
            tag_name = version_identity.tag_name
            create_tag_ref(ONTOLOGY_REPO_NAME, tag_name, commit_sha)
            branch_record = await branch_storage.create_branch_record(
                branch_slug=branch_slug,
                branch_name=payload.branch_name,
                creator_id=str(current_user["_id"]),
                latest_version=version,
            )
            invalidate_snapshot_refs(
                ONTOLOGY_REPO_NAME,
        tag_name=tag_name, branch=branch_slug,
            )
            return {
                "success": True,
                "branch": branch_record.model_dump(),  # branch slug, annotation_collection, ontology_collection
                "version": version,
                "tag": tag_name,
                "commit": commit_sha,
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
        project_id: str | None = None,
        current_user=Depends(get_current_user),
    ):
        """Get raw and processed ontology files from an explicit GitHub ref."""
        if not current_user.get("_id"):
            raise HTTPException(status_code=401, detail="Authentication required.")
        try:
            context = RunContext(
                project_id=project_id if project_id is not None else source_settings.project.project_id,
                actor=ActorRef(
                    user_id=str(current_user["_id"]),
                    permission_level=current_user.get("permission_level", 0),
                ),
                operation="ontology:read",
                configuration_sha256=source_configuration_sha256,
                datamodel=DatamodelSelector(
                    ref_type=ref_type, ref_name=ref_name, base_ref_name=base_ref_name,
                ),
            )
            return await asyncio.to_thread(
                read_ontology_files, settings=source_settings, context=context,
                fetch_file=_get_file_from_ref,
            )

        except ProjectAccessError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValidationError as exc:
            raise HTTPException(
                status_code=422, detail=exc.errors(include_url=False, include_context=False),
            ) from exc
        except MovedReleaseTagError as error:
            raise HTTPException(
                status_code=409,
                detail="Release tag moved; select its recorded commit.",
            ) from error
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
        except MovedReleaseTagError as error:
            raise HTTPException(
                status_code=409,
                detail="Release tag moved; select its recorded commit.",
            ) from error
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
                changelog_entry = await asyncio.to_thread(
                    get_changelog_entry_for_tag, ONTOLOGY_REPO_NAME, tag
                )
            except Exception as exc:
                logger.warning(
                    "Warning: Could not fetch changelog for %s: %s", tag, exc
                )
                changelog_entry = ""

            payload = await asyncio.to_thread(
                _build_ontology_files_response,
                ref_type="tag",
                ref_name=tag,
                base_ref_name=branch_context.branch_slug,
            )

            return {
                **payload,
                "version": tag,
                "changelog_entry": changelog_entry,
            }

        except MovedReleaseTagError as error:
            raise HTTPException(
                status_code=409,
                detail="Release tag moved; select its recorded commit.",
            ) from error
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
        require_legacy_publication()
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
        require_legacy_publication()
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

    return router
