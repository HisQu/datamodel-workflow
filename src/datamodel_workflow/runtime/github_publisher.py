"""GitHub Git database adapter using the application's installation authentication."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TYPE_CHECKING
from urllib.parse import quote
import requests


from . import github as github_io
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    StateConflict,
)
from ..github_errors import GitHubPublicationConflictError
from datamodel_workflow.datamodel.publish.core import PublicationCandidate

if TYPE_CHECKING:
    from .demo_sources.git import LocalGitPublisher


def get_git_publisher(repository: str) -> GitHubPublisher | LocalGitPublisher:
    """Select local Git only for an explicitly installed fictional demo."""
    from .demo import demo_root, REPOSITORY
    from .demo_sources.git import LocalGitPublisher

    root = demo_root()
    return (
        LocalGitPublisher(root, REPOSITORY)
        if root is not None
        else GitHubPublisher(repository)
    )


class GitHubPublisher:
    def __init__(self, repository: str) -> None:
        if "/" not in repository or repository.split("/", 1)[0] != github_io.REPO_OWNER:
            raise InvalidRequest(
                "repository must belong to configured GitHub owner",
                code="publication.repository.owner_mismatch",
            )
        self.repository = repository
        self.repo_name = repository.split("/", 1)[1]

    def _repository_name(self, repository: str) -> str:
        if repository != self.repository:
            raise InvalidRequest(
                "publication repository differs from the configured adapter",
                code="publication.repository.adapter_mismatch",
            )
        return self.repo_name

    def _request(
        self, method: str, path: str, *, json: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        return github_io.git_request(self.repo_name, method, path, json=json)

    def head(self, repository: str, branch: str) -> str:
        self._repository_name(repository)
        return str(
            self._request("GET", f"/ref/heads/{quote(branch, safe='/')}")["object"][
                "sha"
            ]
        )

    def branch_head(self, repository: str, branch: str) -> str | None:
        try:
            return self.head(repository, branch)
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code == 404:
                return None
            raise

    def create_branch(self, repository: str, branch: str, commit: str) -> None:
        try:
            github_io.create_branch_at_commit(
                self._repository_name(repository), branch, commit
            )
        except requests.HTTPError as error:
            if error.response is not None and error.response.status_code in {409, 422}:
                raise StateConflict(
                    "Git branch already exists or cannot be created",
                    code="project.branch.create_conflict",
                ) from None
            raise

    def commit(
        self,
        candidate: PublicationCandidate,
        files: Mapping[str, bytes],
        commit_time: str,
    ) -> str:
        repo_name = self._repository_name(candidate.repository)
        parent = self._request("GET", f"/commits/{candidate.expected_head}")
        base_tree = str(parent["tree"]["sha"])
        created = candidate.new_source_paths()
        if created:
            tree = self._request("GET", f"/trees/{base_tree}?recursive=1")
            entries = tree.get("tree")
            if tree.get("truncated") is not False or not isinstance(entries, list):
                raise IntegrityViolation(
                    "cannot verify new source paths against complete base tree"
                )
            existing = {
                entry.get("path") for entry in entries if isinstance(entry, dict)
            }
            if created & existing:
                raise InvalidRequest(
                    "new owned source path already exists at expected Git head",
                    code="publication.source.already_exists",
                )
        return github_io.commit_files(
            repo_name,
            files,
            base_tree=base_tree,
            parent_commit=candidate.expected_head,
            message=f"Publish reviewed datamodel draft {candidate.thread_id}/{candidate.draft_item_id}",
            commit_time=commit_time,
        )

    def advance(self, repository: str, branch: str, commit: str) -> None:
        try:
            github_io.advance_branch(self._repository_name(repository), branch, commit)
        except GitHubPublicationConflictError:
            raise InvalidRequest(
                "publication branch changed or cannot be advanced",
                code="publication.branch.advance_conflict",
            ) from None

    def tag(self, repository: str, tag: str) -> str | None:
        value = github_io.get_tag_ref(self._repository_name(repository), tag)
        if value is None:
            return None
        obj = value["object"]
        if obj["type"] != "commit":
            raise InvalidRequest(
                "version tag must directly reference a commit",
                code="publication.tag.direct_commit_required",
            )
        return str(obj["sha"])

    def create_tag(self, repository: str, tag: str, commit: str) -> None:
        try:
            github_io.create_tag_ref(self._repository_name(repository), tag, commit)
        except GitHubPublicationConflictError:
            raise InvalidRequest(
                "version tag points to another commit",
                code="publication.tag.commit_conflict",
            ) from None
