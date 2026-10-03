"""Retained historical ontology branches routes."""

from __future__ import annotations


from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from ..http_transport.project_access import (
    ProjectAuthorizer,
    project_permission_dependency,
)
from ..projects.permissions import Permission

from datamodel_workflow.runtime import ontology_branches as branch_storage
from ..annotation.label_selection import (
    carried_annotation_labels,
    extract_annotation_label_options,
)
from ..http_transport.request_payloads import (
    OntologyBranchCreateRequest,
    OntologyBranchImportRequest,
    OntologyLabelOptionsRequest,
)
from ..http_transport.auth_dependencies import get_authorized_user, get_current_user
from datamodel_workflow.datamodel.sources.defaults import (
    ANNOTATION_RELEVANT_LABELS_PATH,
)
from ..runtime.github import (
    ONTOLOGY_REPO_NAME,
    REPO_OWNER,
    create_branch_at_commit,
    get_head_commit_sha,
    get_tag_ref_sha,
)
from ..github_errors import GitHubPublicationConflictError
from datamodel_workflow.core.errors import InvalidRequest
from ..i18n import tr as _tr

from .ontology_publication import (
    OntologyReleasePublication,
    require_legacy_publication,
    raw_ontology_contents_from_uploads,
    process_ontology_file_set,
    prepare_ontology_file_release,
    publish_ontology_file_release,
)
from ..runtime.ontology_source import read_optional_release_file
from ..runtime.io_failures import SOURCE_FAILURES
from .ontology_responses import (
    OntologyBranchesResponse,
    OntologyLabelOptionsResponse,
    OntologyBranchCreatedResponse,
    OntologyBranchImportResponse,
)
from datamodel_workflow.http_transport.errors import domain_errors, invalid_request


async def import_ontology_branch_examples(
    payload: OntologyBranchImportRequest,
    http_request: Request,
    current_user: dict[str, Any] = Depends(get_authorized_user),
) -> OntologyBranchImportResponse:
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
        return OntologyBranchImportResponse.model_validate(
            {"success": True, **result.model_dump()}
        )
    except InvalidRequest as exc:
        raise HTTPException(
            status_code=400, detail=invalid_request(exc).detail
        ) from None
    except branch_storage.BranchValidationError:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "ontology.branch.invalid",
                "message": "Select a valid ontology branch.",
            },
        ) from None
    except Exception:
        with domain_errors():
            raise


def create_ontology_branches_router(
    *, legacy_publication: bool = True, authorize: ProjectAuthorizer | None = None
) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/api/github_ontology/branches",
        dependencies=[
            Depends(project_permission_dependency(Permission.CORPUS_READ, authorize))
        ],
        response_model=OntologyBranchesResponse,
        response_model_exclude_unset=True,
    )
    async def get_ontology_branches(
        http_request: Request, current_user: dict[str, Any] = Depends(get_current_user)
    ) -> OntologyBranchesResponse:
        try:
            branches = await branch_storage.list_branches()
            return OntologyBranchesResponse.model_validate(
                {
                    "success": True,
                    "branches": [branch.model_dump() for branch in branches],
                }
            )
        except Exception:
            with domain_errors():
                raise

    @router.post(
        "/api/github_ontology/annotation-label-options",
        dependencies=[
            Depends(project_permission_dependency(Permission.CORPUS_READ, authorize))
        ],
        response_model=OntologyLabelOptionsResponse,
        response_model_exclude_unset=True,
    )
    async def get_annotation_label_options(
        payload: OntologyLabelOptionsRequest,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> OntologyLabelOptionsResponse:
        """Offer classes from the complete proposed file set and the pinned selection."""
        with domain_errors():
            try:
                context = await branch_storage.resolve_branch_context(payload.branch)
                raw = raw_ontology_contents_from_uploads(payload.ontology_files)
                processed = process_ontology_file_set(raw)
                options = extract_annotation_label_options(processed)
                commit_sha = get_head_commit_sha(
                    ONTOLOGY_REPO_NAME, context.github_branch
                )
                existing = read_optional_release_file(
                    ANNOTATION_RELEVANT_LABELS_PATH, commit_sha
                )
                return OntologyLabelOptionsResponse.model_validate(
                    {
                        "success": True,
                        "branch": context.branch_slug,
                        "options": options,
                        "selected_labels": carried_annotation_labels(
                            options, existing or ""
                        ),
                        "source": {
                            "repo": f"{REPO_OWNER}/{ONTOLOGY_REPO_NAME}",
                            "ref_type": "commit",
                            "ref": commit_sha,
                            "commit_sha": commit_sha,
                            "path": ANNOTATION_RELEVANT_LABELS_PATH,
                        },
                    }
                )
            except branch_storage.BranchValidationError:
                raise InvalidRequest(
                    "Select a valid ontology branch.", code="ontology.branch.invalid"
                ) from None
            except SOURCE_FAILURES:
                raise HTTPException(
                    502,
                    detail={
                        "code": "github_source_unavailable",
                        "message": "The GitHub source is unavailable; retry the request.",
                    },
                ) from None

    @router.post(
        "/api/github_ontology/branches",
        dependencies=[
            Depends(
                project_permission_dependency(Permission.ONTOLOGY_PUBLISH, authorize)
            )
        ],
        response_model=OntologyBranchCreatedResponse,
        response_model_exclude_unset=True,
    )
    async def create_ontology_branch(
        payload: OntologyBranchCreateRequest,
        http_request: Request,
        current_user: dict[str, Any] = Depends(get_authorized_user),
    ) -> OntologyBranchCreatedResponse:
        require_legacy_publication(legacy_publication)
        with domain_errors():
            try:
                identity = payload.ontology_identity
                branch_slug = identity.branch
                if branch_slug == branch_storage.MAIN_BRANCH:
                    raise HTTPException(
                        409, detail="The main ontology branch already exists."
                    )
                try:
                    await branch_storage.get_branch(branch_slug)
                except branch_storage.BranchNotFoundError:
                    pass
                else:
                    raise HTTPException(
                        409, detail=f"Ontology branch '{branch_slug}' already exists."
                    )
                if get_tag_ref_sha(ONTOLOGY_REPO_NAME, identity.tag_name) is not None:
                    raise HTTPException(
                        409, detail="This ontology release already exists."
                    )
                raw = raw_ontology_contents_from_uploads(payload.ontology_files)
                expected_head = get_head_commit_sha(
                    ONTOLOGY_REPO_NAME, branch_storage.MAIN_BRANCH
                )
                prepared = prepare_ontology_file_release(
                    raw_contents=raw,
                    annotation_labels=payload.annotation_labels,
                    expected_head=expected_head,
                )
                context = branch_storage.build_branch_context(branch_slug)
                create_branch_at_commit(ONTOLOGY_REPO_NAME, branch_slug, expected_head)
                response, _ = await publish_ontology_file_release(
                    publication=OntologyReleasePublication(
                        version_identity=identity,
                        prepared_release=prepared,
                        changelog_entry=payload.changelog_entry,
                        commit_prefix="[BRANCH]",
                        branch_context=context,
                        expected_head=expected_head,
                        purpose="branch_creation",
                    ),
                    http_request=http_request,
                    current_user=current_user,
                )
                record = await branch_storage.create_branch_record(
                    branch_slug=branch_slug,
                    branch_name=payload.branch_name,
                    creator_id=str(current_user["_id"]),
                    latest_version=identity.version,
                )
                return OntologyBranchCreatedResponse.model_validate(
                    {**response, "branch": record.model_dump()}
                )
            except branch_storage.BranchAlreadyExistsError as exc:
                raise HTTPException(409, detail=invalid_request(exc).detail) from None
            except GitHubPublicationConflictError:
                raise HTTPException(
                    409, detail="The ontology branch changed; retry branch creation."
                ) from None
            except SOURCE_FAILURES:
                raise HTTPException(
                    502, detail=_tr(http_request, "common.internal_server_error")
                ) from None

    async def require_import_enabled() -> None:
        require_legacy_publication(legacy_publication)

    router.post(
        "/api/github_ontology/branches/import",
        dependencies=[
            Depends(
                project_permission_dependency(Permission.ONTOLOGY_PUBLISH, authorize)
            ),
            Depends(require_import_enabled),
        ],
        response_model=OntologyBranchImportResponse,
        response_model_exclude_unset=True,
    )(import_ontology_branch_examples)

    return router
