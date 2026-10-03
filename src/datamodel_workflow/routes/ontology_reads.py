"""Historical ontology manifest, tags and viewer transport."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any, Literal
from pydantic import TypeAdapter
from ..core.content_hash import utf8_sha256
from ..core.text_references import ReferenceId
from ..core.context import DatamodelSelector
from fastapi import APIRouter, Depends, HTTPException, Request
from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..http_transport.auth_dependencies import get_current_user
from ..github_errors import MovedReleaseTagError
from ..http_transport.errors import domain_errors, request_data_errors
from ..i18n import tr as _tr
from datamodel_workflow.datamodel.sources.file_manifest import ontology_manifest_payload
from datamodel_workflow.datamodel.sources.references import build_ontology_ref
from ..runtime.ontology_identity import coalesce_ontology_version_identity
from ..runtime.github import ONTOLOGY_REPO_NAME, list_github_release_tags
from ..runtime.io_failures import SOURCE_FAILURES
from ..runtime.ontology_source import (
    OntologyReadSource,
    default_ontology_read_source,
    release_modules,
)
from ..runtime import ontology_viewer
from datamodel_workflow.datamodel.sources.reads import (
    OntologyModuleFiles,
    ProjectAccessError,
)
from .ontology_read_responses import (
    OntologyFilesView,
    OntologyManifestView,
    OntologyTagPage,
    OntologyViewerView,
)

logger = logging.getLogger(__name__)

type OntologySourceProvider = (
    OntologyReadSource | Callable[[], Awaitable[OntologyReadSource]]
)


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
        "processed_ttl_sha256": utf8_sha256(module.processed_ttl or ""),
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
    identity = coalesce_ontology_version_identity(
        ontology_version=tag, branch_context=branch_context
    )
    scoped_tag = identity.tag_name
    modules = await asyncio.to_thread(
        release_modules,
        identity.version,
        branch_slug=identity.branch,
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


class _OntologyReadEndpoints:
    def __init__(self, source: OntologySourceProvider) -> None:
        self.source = source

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
            source = await self.source() if callable(self.source) else self.source
            selected_project = source.project_id
            if project_id is not None:
                with request_data_errors(
                    "Select a valid project ID.", code="ontology.project_id.invalid"
                ):
                    selected_project = TypeAdapter(ReferenceId).validate_python(
                        project_id
                    )
            return OntologyFilesView.model_validate(
                await asyncio.to_thread(
                    source.read_files,
                    selector=selector,
                    project_id=selected_project,
                    user_id=str(current_user["_id"]),
                    permission_level=current_user.get("permission_level", 0),
                )
            )

        except ProjectAccessError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None
        except MovedReleaseTagError:
            raise HTTPException(
                status_code=409,
                detail="Release tag moved; select its recorded commit.",
            ) from None
        except SOURCE_FAILURES as e:
            logger.warning("Ontology files source unavailable: %s", type(e).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            ) from None
        except Exception:
            with domain_errors():
                raise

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
        except SOURCE_FAILURES as e:
            logger.warning("Ontology tags source unavailable: %s", type(e).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_tags"),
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
        except SOURCE_FAILURES as e:
            logger.warning("Ontology viewer source unavailable: %s", type(e).__name__)
            raise HTTPException(
                status_code=500,
                detail=_tr(http_request, "github_ontology.failed_fetch_files"),
            ) from None
        except Exception:
            with domain_errors():
                raise


def create_ontology_reads_router(
    source: OntologySourceProvider | None = None,
) -> APIRouter:
    router = APIRouter()
    endpoints = _OntologyReadEndpoints(source or default_ontology_read_source())
    router.get(
        "/api/github_ontology/manifest",
        response_model=OntologyManifestView,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_manifest)
    router.get(
        "/api/github_ontology/tags",
        response_model=OntologyTagPage,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_tags)
    router.get(
        "/api/github_ontology/viewer/{tag}",
        response_model=OntologyViewerView,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_viewer_model)
    router.get(
        "/api/github_ontology/files/by-ref",
        response_model=OntologyFilesView,
        response_model_exclude_unset=True,
    )(endpoints.get_ontology_files_by_ref)
    return router
