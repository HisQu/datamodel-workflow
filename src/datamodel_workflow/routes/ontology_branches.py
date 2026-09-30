"""Retained historical ontology branches routes."""

from __future__ import annotations

from datetime import date
from typing import Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Request

from .. import branch_storage
from ..annotation_guidelines import generate_annotation_guidelines
from ..api_models import (
    OntologyBranchCreateRequest,
    OntologyBranchImportRequest,
)
from ..auth import get_authorized_user, get_current_user
from ..github_io import (
    ANNOTATION_GUIDELINES_PATH,
    CHANGELOG_FILE,
    ONTOLOGY_REPO_NAME,
    ONTOLOGY_TTL_PROCESSED,
    ONTOLOGY_TTL_RAW,
    VERSION_FILE,
    _get_file_from_branch,
    _get_file_sha,
    invalidate_snapshot_refs,
    _put_github_file,
    create_branch_ref,
    create_tag_ref,
    get_head_commit_sha,
)
from ..application_settings import ApplicationSettings
from ..i18n import tr as _tr

from rg_ontology_processor import process_ttl_content


from .ontology_publication import require_legacy_publication, _validate_turtle_content
from .error_contracts import domain_errors


def create_ontology_branches_router(source_settings: ApplicationSettings) -> APIRouter:
    router = APIRouter()

    @router.get("/api/github_ontology/branches")
    async def get_ontology_branches(
        http_request: Request, current_user: dict[str, Any] = Depends(get_current_user)
    ) -> dict[str, object]:
        try:
            branches = await branch_storage.list_branches()
            return {
                "success": True,
                "branches": [branch.model_dump() for branch in branches],
            }
        except Exception:
            with domain_errors():
                raise

    @router.post("/api/github_ontology/branches")
    async def create_ontology_branch(
        payload: OntologyBranchCreateRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, object]:
        require_legacy_publication(source_settings)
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
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except branch_storage.BranchAlreadyExistsError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        except requests.RequestException:
            raise HTTPException(
                status_code=502,
                detail=_tr(http_request, "common.internal_server_error"),
            ) from None
        except Exception:
            with domain_errors():
                raise

    @router.post("/api/github_ontology/branches/import")
    async def import_ontology_branch_examples(
        payload: OntologyBranchImportRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> dict[str, object]:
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
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except branch_storage.BranchNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from None
        except Exception:
            with domain_errors():
                raise

    return router
