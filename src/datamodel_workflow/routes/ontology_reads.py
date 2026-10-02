"""Retained historical ontology reads routes."""

from __future__ import annotations

from datamodel_workflow.github_errors import SourceReadError

import asyncio
import logging
from typing import Any, Literal

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import TypeAdapter

from .. import branch_storage
from ..auth import get_current_user
from datamodel_workflow.core.text_references import ReferenceId
from ..runtime.github import (
    ONTOLOGY_REPO_NAME,
    read_github_file_at_ref,
    list_github_release_tags,
    get_changelog_entry_for_tag,
)
from ..ontology_versions import build_scoped_tag_name
from ..github_errors import MovedReleaseTagError
from ..ontology_file_manifest import generation_context_entry, ontology_manifest_payload
from ..ontology_refs import (
    build_ontology_ref,
    ttl_sha256,
    DEFAULT_ONTOLOGY_FAMILY_ID,
)
from ..application_settings import ApplicationSettings
from ..projects.config import DatamodelSourceConfig
from datamodel_workflow.core.context import ActorRef, DatamodelSelector, RunContext
from ..services.ontology_files import (
    ProjectAccessError,
    build_ontology_files_response,
    configuration_sha256,
    read_ontology_files,
    read_manifest_modules,
    OntologyModuleFiles,
)
from ..i18n import tr as _tr
from ..services import ontology_viewer
from .ontology_read_responses import (
    OntologyFilesView,
    OntologyManifestView,
    OntologyRefPage,
    OntologyTagPage,
    OntologyVersionFilesView,
    OntologyViewerView,
)
from datamodel_workflow.http_errors import domain_errors, request_data_errors


logger = logging.getLogger(__name__)


def ontology_refs(
    branches: list[branch_storage.OntologyBranchInDB],
    include_tags: bool,
) -> list[dict[str, Any]]:
    """Build branch and release choices using their existing scoped tag identities."""
    refs: list[dict[str, Any]] = []
    for branch in branches:
        payload = branch.model_dump()
        github_branch = payload["github_branch"]
        refs.append(
            {
                "ref_type": "branch",
                "ref_name": github_branch,
                "branch_slug": payload["branch_slug"],
                "branch_name": payload["branch_name"],
                "base_ref_name": None,
                "latest_version": payload.get("latest_version"),
                "commit_sha": None,
            }
        )
        if include_tags:
            for tag in list_github_release_tags(
                ONTOLOGY_REPO_NAME, payload["branch_slug"]
            ):
                refs.append(
                    {
                        "ref_type": "tag",
                        "ref_name": tag["scoped_name"],
                        "branch_slug": payload["branch_slug"],
                        "branch_name": payload["branch_name"],
                        "base_ref_name": github_branch,
                        "version": tag["name"],
                        "commit_sha": tag.get("commit"),
                    }
                )
    return refs


def _build_ontology_files_response(
    *,
    ref_type: Literal["branch", "tag", "commit"],
    ref_name: str,
    base_ref_name: str | None = None,
) -> dict[str, Any]:
    # Tag and viewer endpoints still use the compatibility settings adapter.
    return build_ontology_files_response(
        source=DatamodelSourceConfig(
            repository=ONTOLOGY_REPO_NAME,
            raw_path=generation_context_entry().raw_path,
            processed_path=generation_context_entry().processed_path,
        ),
        selector=DatamodelSelector(
            ref_type=ref_type,
            ref_name=ref_name,
            base_ref_name=base_ref_name,
        ),
        fetch_file=read_github_file_at_ref,
    )


def read_manifest_processed_ontology_contents(
    version: str,
    *,
    branch_slug: str = branch_storage.MAIN_BRANCH,
) -> dict[str, str]:
    modules = read_manifest_modules(
        repository=ONTOLOGY_REPO_NAME,
        selector=DatamodelSelector(
            ref_type="tag", ref_name=build_scoped_tag_name(branch_slug, version)
        ),
        fetch_file=read_github_file_at_ref,
    )
    return {module.entry.id: module.processed_ttl for module in modules}


def _viewer_module_payload(
    module: OntologyModuleFiles, *, branch: str, version: str
) -> dict[str, Any]:
    entry = module.entry
    return {
        "id": entry.id,
        "label": entry.label,
        "filename": entry.filename,
        "raw_path": entry.raw_path,
        "processed_path": entry.processed_path,
        "raw_ttl": module.raw_ttl,
        "processed_ttl_sha256": ttl_sha256(module.processed_ttl),
        "blob_sha": module.blob_sha,
        "commit_sha": module.commit_sha,
        "model": ontology_viewer.build_ontology_viewer_model(
            ttl_content=module.processed_ttl,
            branch=branch,
            version=f"{version}:{entry.id}",
        ),
    }


async def _build_ontology_viewer_response(*, tag: str, branch: str) -> dict[str, Any]:
    branch_context = await branch_storage.resolve_branch_context(branch)
    scoped_tag = build_scoped_tag_name(branch_context.branch_slug, tag)
    modules = await asyncio.to_thread(
        read_manifest_modules,
        repository=ONTOLOGY_REPO_NAME,
        selector=DatamodelSelector(ref_type="tag", ref_name=scoped_tag),
        fetch_file=read_github_file_at_ref,
        include_raw=True,
    )
    files = [
        await asyncio.to_thread(
            _viewer_module_payload,
            module,
            branch=branch_context.branch_slug,
            version=scoped_tag,
        )
        for module in modules
    ]
    context = next(module for module in modules if module.entry.generation_context)
    ref = build_ontology_ref(
        ref_type="tag",
        ref_name=scoped_tag,
        base_ref_name=branch_context.branch_slug,
        commit_sha=context.commit_sha,
        ttl_content=context.processed_ttl,
        file_path=context.entry.processed_path,
        repo_name=ONTOLOGY_REPO_NAME,
    )
    return {
        "success": True,
        "version": scoped_tag,
        "files": files,
        "ontology_ref": ref.model_dump(),
    }


async def version_files(*, tag: str, branch: str) -> dict[str, Any]:
    """Read one branch-scoped release and its optional historical changelog."""
    branch_context = await branch_storage.resolve_branch_context(branch)
    scoped_tag = build_scoped_tag_name(branch_context.branch_slug, tag)
    try:
        changelog = await asyncio.to_thread(
            get_changelog_entry_for_tag, ONTOLOGY_REPO_NAME, scoped_tag
        )
    except (requests.RequestException, SourceReadError) as error:
        logger.warning("Ontology changelog unavailable: %s", type(error).__name__)
        changelog = ""
    payload = await asyncio.to_thread(
        _build_ontology_files_response,
        ref_type="tag",
        ref_name=scoped_tag,
        base_ref_name=branch_context.branch_slug,
    )
    return {**payload, "version": scoped_tag, "changelog_entry": changelog}


class _OntologyReadEndpoints:
    """HTTP adapters bound to one application-owned source configuration."""

    def __init__(self, settings: ApplicationSettings) -> None:
        self.settings = settings
        self.configuration_hash = configuration_sha256(settings.model_dump_json())

    async def get_ontology_manifest(
        self, current_user: dict[str, Any] = Depends(get_current_user)
    ) -> OntologyManifestView:
        return OntologyManifestView.model_validate(
            {"success": True, **ontology_manifest_payload()}
        )

    async def get_ontology_tags(
        self,
        http_request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> OntologyTagPage:
        """Get all available tags from the Ontology-Development repository."""
        try:
            branch_context = await branch_storage.resolve_branch_context(branch)
            tag_list = list_github_release_tags(
                ONTOLOGY_REPO_NAME, branch_context.branch_slug
            )
            return OntologyTagPage.model_validate({"success": True, "tags": tag_list})
        except (requests.RequestException, SourceReadError) as e:
            logger.warning("Ontology tags source unavailable: %s", type(e).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_tags"),
            ) from None
        except Exception:
            with domain_errors():
                raise

    async def get_ontology_refs(
        self,
        http_request: Request,
        include_tags: bool = True,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> OntologyRefPage:
        """List ontology refs available for branch-aware selection."""
        try:
            branches = await branch_storage.list_branches()
            refs = await asyncio.to_thread(ontology_refs, branches, include_tags)

            return OntologyRefPage.model_validate(
                {
                    "success": True,
                    "repo": (
                        f"HisQu/{ONTOLOGY_REPO_NAME}"
                        if ONTOLOGY_REPO_NAME
                        else DEFAULT_ONTOLOGY_FAMILY_ID
                    ),
                    "refs": refs,
                }
            )
        except (requests.RequestException, SourceReadError) as exc:
            logger.warning("Ontology refs source unavailable: %s", type(exc).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_tags"),
            ) from None
        except Exception:
            with domain_errors():
                raise

    async def get_ontology_files_by_ref(
        self,
        http_request: Request,
        ref_type: Literal["branch", "tag", "commit"],
        ref_name: str,
        base_ref_name: str | None = None,
        project_id: str | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> OntologyFilesView:
        """Get raw and processed ontology files from an explicit GitHub ref."""
        if not current_user.get("_id"):
            raise HTTPException(status_code=401, detail="Authentication required.")
        try:
            with request_data_errors(
                "Check the ontology reference fields.",
                code="ontology.reference.invalid",
            ):
                selector = DatamodelSelector(
                    ref_type=ref_type,
                    ref_name=ref_name,
                    base_ref_name=base_ref_name,
                )
            selected_project = self.settings.project.project_id
            if project_id is not None:
                with request_data_errors(
                    "Select a valid project ID.", code="ontology.project_id.invalid"
                ):
                    selected_project = TypeAdapter(ReferenceId).validate_python(
                        project_id
                    )
            context = RunContext(
                project_id=selected_project,
                actor=ActorRef(
                    user_id=str(current_user["_id"]),
                    permission_level=current_user.get("permission_level", 0),
                ),
                operation="ontology:read",
                configuration_sha256=self.configuration_hash,
                datamodel=selector,
            )
            return OntologyFilesView.model_validate(
                await asyncio.to_thread(
                    read_ontology_files,
                    project=self.settings.project,
                    configuration_hash=self.configuration_hash,
                    context=context,
                    fetch_file=read_github_file_at_ref,
                )
            )

        except ProjectAccessError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        except MovedReleaseTagError:
            raise HTTPException(
                status_code=409,
                detail="Release tag moved; select its recorded commit.",
            ) from None
        except (requests.RequestException, SourceReadError) as e:
            logger.warning("Ontology files source unavailable: %s", type(e).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            ) from None
        except Exception:
            with domain_errors():
                raise

    async def get_ontology_viewer_model(
        self,
        tag: str,
        http_request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> OntologyViewerView:
        """Get a presentation-oriented ontology viewer model for a tag/version."""
        try:
            return OntologyViewerView.model_validate(
                await _build_ontology_viewer_response(tag=tag, branch=branch)
            )

        except HTTPException:
            raise
        except MovedReleaseTagError:
            raise HTTPException(
                status_code=409,
                detail="Release tag moved; select its recorded commit.",
            ) from None
        except (requests.RequestException, SourceReadError) as e:
            logger.warning("Ontology viewer source unavailable: %s", type(e).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            ) from None
        except Exception:
            with domain_errors():
                raise

    async def get_ontology_files(
        self,
        tag: str,
        http_request: Request,
        branch: str = branch_storage.MAIN_BRANCH,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> OntologyVersionFilesView:
        """Get ttl file (raw and processed) from a tag/version."""
        try:
            return OntologyVersionFilesView.model_validate(
                await version_files(tag=tag, branch=branch)
            )

        except MovedReleaseTagError:
            raise HTTPException(
                status_code=409,
                detail="Release tag moved; select its recorded commit.",
            ) from None
        except (requests.RequestException, SourceReadError) as e:
            logger.warning("Ontology files source unavailable: %s", type(e).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            ) from None
        except Exception:
            with domain_errors():
                raise


def create_ontology_reads_router(source_settings: ApplicationSettings) -> APIRouter:
    router = APIRouter()
    endpoints = _OntologyReadEndpoints(source_settings)
    router.get(
        "/api/github_ontology/file-manifest",
        response_model=OntologyManifestView,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_manifest)
    router.get(
        "/api/github_ontology/tags",
        response_model=OntologyTagPage,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_tags)
    router.get(
        "/api/github_ontology/refs",
        response_model=OntologyRefPage,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_refs)
    router.get(
        "/api/github_ontology/files/by-ref",
        response_model=OntologyFilesView,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_files_by_ref)
    router.get(
        "/api/github_ontology/viewer/{tag}",
        response_model=OntologyViewerView,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_viewer_model)
    router.get(
        "/api/github_ontology/files/{tag}",
        response_model=OntologyVersionFilesView,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_files)
    return router
