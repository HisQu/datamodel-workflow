"""Existing owner-scoped personal prompt ports backed by the same local Git."""

from datetime import UTC, datetime
from pathlib import Path

from datamodel_workflow.core.errors import StateConflict
from datamodel_workflow.generation.prompts import (
    BranchPrompt,
    PromptWriteReceipt,
    require_personal_prompt_path,
)
from .git import LocalGitPublisher


class LocalGitPersonalPrompts:
    def __init__(self, root: Path, repository: str) -> None:
        self.publisher = LocalGitPublisher(root, repository)

    def read(self, repository: str, branch: str, path: str) -> BranchPrompt:
        require_personal_prompt_path(path)
        commit = self.publisher.head(repository, branch)
        git = self.publisher.git
        blob = git.blob(commit, path)
        if blob is None:
            return BranchPrompt(commit, None, None)
        source = git.read_file(commit, path)
        return BranchPrompt(commit, source.content.decode("utf-8"), blob)

    def write(
        self,
        repository: str,
        branch: str,
        path: str,
        content: str,
        expected_blob_sha: str | None,
    ) -> PromptWriteReceipt:
        current = self.read(repository, branch, path)
        if current.blob_sha != expected_blob_sha:
            raise StateConflict(
                "Personal recipe changed; refresh and retry.",
                code="prompt.write_conflict",
            )
        git = self.publisher.git
        commit = git.commit_files(
            {path: content.encode("utf-8")},
            parent=current.commit_sha,
            message="Update personal workflow prompt",
            commit_time=datetime.now(UTC).isoformat(),
        )
        git.update(
            git.ref("heads", branch),
            commit,
            current.commit_sha,
            code="prompt.write_conflict",
        )
        blob = git.blob(commit, path)
        if blob is None:
            raise StateConflict(
                "Saved personal recipe is unavailable.", code="prompt.write_conflict"
            )
        return PromptWriteReceipt(commit_sha=commit, blob_sha=blob)
