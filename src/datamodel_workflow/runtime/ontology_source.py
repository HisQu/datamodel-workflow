"""Pinned historical ontology source and release I/O."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import requests
from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from ..core.context import ActorRef, DatamodelSelector, RunContext
from ..github_errors import GitHubFileNotFoundError, GitHubPublicationConflictError
from ..ontology.ontology_versions import build_scoped_tag_name
from ..services.ontology_files import (
    OntologyModuleFiles,
    configuration_sha256,
    read_ontology_files,
    read_manifest_modules,
)
from .io_failures import SOURCE_FAILURES
from .github import (
    ONTOLOGY_REPO_NAME,
    read_github_file_at_ref,
    git_request,
    commit_files,
    advance_branch,
    get_head_commit_sha,
)


def legacy_ontology_publication_allowed(settings: ApplicationSettings) -> bool:
    return (
        settings.snapshot_catalog is None
        and settings.workflow.publication_repository is None
    )


def release_modules(
    version: str, *, branch_slug: str, include_raw: bool = False
) -> tuple[OntologyModuleFiles, ...]:
    return read_manifest_modules(
        repository=ONTOLOGY_REPO_NAME,
        selector=DatamodelSelector(
            ref_type="tag", ref_name=build_scoped_tag_name(branch_slug, version)
        ),
        fetch_file=read_github_file_at_ref,
        include_raw=include_raw,
    )


def read_manifest_processed_ontology_contents(
    version: str,
    *,
    branch_slug: str = branch_storage.MAIN_BRANCH,
) -> dict[str, str]:
    modules = release_modules(version, branch_slug=branch_slug)
    return {module.entry.id: module.processed_ttl for module in modules}


def read_optional_release_file(path: str, expected_head: str) -> str | None:
    try:
        return read_github_file_at_ref(
            ONTOLOGY_REPO_NAME,
            path,
            ref_type="commit",
            ref_name=expected_head,
        )[0]
    except (requests.HTTPError, GitHubFileNotFoundError) as error:
        if isinstance(error, GitHubFileNotFoundError) or (
            error.response is not None and error.response.status_code == 404
        ):
            return None
        raise


def publish_release_files(
    files: dict[str, str], message: str, branch: str, expected_head: str
) -> str:
    parent = git_request(ONTOLOGY_REPO_NAME, "GET", f"commits/{expected_head}")
    commit = commit_files(
        ONTOLOGY_REPO_NAME,
        {path: content.encode("utf-8") for path, content in files.items()},
        base_tree=str(parent["tree"]["sha"]),
        parent_commit=expected_head,
        message=message,
    )
    try:
        current_head = get_head_commit_sha(ONTOLOGY_REPO_NAME, branch)
    except SOURCE_FAILURES:
        raise GitHubPublicationConflictError(
            "Publication branch could not be verified."
        ) from None
    if current_head != expected_head:
        raise GitHubPublicationConflictError(
            "Publication branch changed; review again."
        )
    advance_branch(ONTOLOGY_REPO_NAME, branch, commit)
    return commit


@dataclass(frozen=True)
class OntologyReadSource:
    """Bind project access and configuration identity to the repository reader."""

    settings: ApplicationSettings

    @property
    def project_id(self) -> str:
        return self.settings.project.project_id

    def read_files(
        self,
        *,
        selector: DatamodelSelector,
        project_id: str,
        user_id: str,
        permission_level: int,
    ) -> dict[str, Any]:
        configuration_hash = configuration_sha256(self.settings.model_dump_json())
        return read_ontology_files(
            project=self.settings.project,
            configuration_hash=configuration_hash,
            context=RunContext(
                project_id=project_id,
                actor=ActorRef(user_id=user_id, permission_level=permission_level),
                operation="ontology:read",
                configuration_sha256=configuration_hash,
                datamodel=selector,
            ),
            fetch_file=read_github_file_at_ref,
        )


def default_ontology_read_source() -> OntologyReadSource:
    return OntologyReadSource(ApplicationSettings())
