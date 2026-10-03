"""Real local Git objects for the explicitly isolated fictional repository."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path


from datamodel_workflow.core.context import RefType
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    StateConflict,
    ResourceNotFound,
)
from datamodel_workflow.datamodel.publish.core import PublicationCandidate
from datamodel_workflow.datamodel.snapshots.models import PinnedSource
from datamodel_workflow.datamodel.snapshots.ports import (
    PinnedDirectoryFile,
    ResolvedRef,
)
from ..snapshot_content_cache import MongoSnapshotCache
from ..snapshot_source import SnapshotSource
from .repository import LocalGitRepository, _ZERO, _path, _sha

_INITIAL_DATE = "2026-01-01T00:00:00Z"
_FIXTURE_REF = "refs/dmw/fixture"


def initialized_demo_commit(root: Path, *, repository: str) -> str:
    """Read the retained fixture identity without resetting a published branch."""
    git = LocalGitRepository(root, repository)
    git.require_repository(repository)
    return git.object(_FIXTURE_REF)


def initialize_demo_repository(
    root: Path, files: Mapping[str, bytes], *, repository: str, branch: str = "main"
) -> str:
    """Install once; restart verifies fixture bytes without resetting published history."""
    git = LocalGitRepository(root, repository)
    if not git.git_dir.exists():
        root.mkdir(parents=True, exist_ok=True)
        git.run("init", "--bare", "--template=")
        git.run("config", "--local", "dmw.repository", repository)
    git.require_repository(repository)
    installed = git.run("rev-parse", "--verify", _FIXTURE_REF, optional=True)
    if installed is not None:
        commit = _sha(installed.decode("ascii").strip())
        actual = git.run("ls-tree", "-r", "--name-only", "-z", commit)
        paths = {path.decode("utf-8") for path in (actual or b"").split(b"\0") if path}
        if paths != set(files) or any(
            git.read_file(commit, path).content != content
            for path, content in files.items()
        ):
            raise IntegrityViolation(
                "Installed demo fixture bytes differ from the original Git revision."
            )
        return commit
    commit = git.commit_files(
        files,
        parent=None,
        message="Install fictional demo sources",
        commit_time=_INITIAL_DATE,
    )
    branch_ref = git.ref("heads", branch)
    existing = git.run("rev-parse", "--verify", branch_ref, optional=True)
    if existing is None:
        git.update(branch_ref, commit, _ZERO, code="demo.initialization_conflict")
    elif _sha(existing.decode("ascii").strip()) != commit:
        raise StateConflict(
            "The existing demo branch differs from the initial fixture revision.",
            code="demo.initialization_conflict",
        )
    git.update(_FIXTURE_REF, commit, _ZERO, code="demo.initialization_conflict")
    return commit


class LocalGitPublisher:
    """Existing GitPublisher port backed by atomic local Git refs."""

    def __init__(self, root: Path, repository: str) -> None:
        self.git = LocalGitRepository(root, repository)

    def head(self, repository: str, branch: str) -> str:
        self.git.require_repository(repository)
        return self.git.object(self.git.ref("heads", branch))

    def branch_head(self, repository: str, branch: str) -> str | None:
        self.git.require_repository(repository)
        try:
            return self.git.object(self.git.ref("heads", branch))
        except ResourceNotFound:
            return None

    def create_branch(self, repository: str, branch: str, commit: str) -> None:
        self.git.require_repository(repository)
        self.git.update(
            self.git.ref("heads", branch),
            commit,
            _ZERO,
            code="project.branch.create_conflict",
        )

    def commit(
        self,
        candidate: PublicationCandidate,
        files: Mapping[str, bytes],
        commit_time: str,
    ) -> str:
        self.git.require_repository(candidate.repository)
        if any(
            self.git.entry(candidate.expected_head, path) is not None
            for path in candidate.new_source_paths()
        ):
            raise InvalidRequest(
                "New owned source path already exists at expected Git head.",
                code="publication.source.already_exists",
            )
        return self.git.commit_files(
            files,
            parent=candidate.expected_head,
            message=f"Publish reviewed datamodel draft {candidate.thread_id}/{candidate.draft_item_id}",
            commit_time=commit_time,
        )

    def advance(self, repository: str, branch: str, commit: str) -> None:
        current = self.head(repository, branch)
        if current == commit:
            return
        parent = self.git.text("rev-parse", f"{_sha(commit)}^")
        if parent != current:
            raise StateConflict(
                "Publication branch changed or cannot be advanced.",
                code="publication.branch.advance_conflict",
            )
        self.git.update(
            self.git.ref("heads", branch),
            commit,
            current,
            code="publication.branch.advance_conflict",
        )

    def tag(self, repository: str, tag: str) -> str | None:
        self.git.require_repository(repository)
        value = self.git.run(
            "rev-parse", "--verify", self.git.ref("tags", tag), optional=True
        )
        if value is None:
            return None
        sha = _sha(value.decode("ascii").strip())
        if self.git.text("cat-file", "-t", sha) != "commit":
            raise InvalidRequest(
                "Version tag must directly reference a commit.",
                code="publication.tag.direct_commit_required",
            )
        return sha

    def create_tag(self, repository: str, tag: str, commit: str) -> None:
        existing = self.tag(repository, tag)
        if existing == commit:
            return
        if existing is not None:
            raise StateConflict(
                "Version tag points to another commit.",
                code="publication.tag.commit_conflict",
            )
        self.git.update(
            self.git.ref("tags", tag),
            commit,
            _ZERO,
            code="publication.tag.commit_conflict",
        )


class LocalGitSnapshotSource(SnapshotSource):
    """Immutable committed bytes with the existing shared snapshot cache."""

    def __init__(self, cache: MongoSnapshotCache, root: Path, repository: str) -> None:
        self.cache = cache
        self.git = LocalGitRepository(root, repository)

    def resolve_ref(
        self,
        repository: str,
        ref_type: RefType,
        ref_name: str,
        *,
        allow_stale: bool = False,
    ) -> ResolvedRef:
        self.git.require_repository(repository)
        selector = (
            _sha(ref_name)
            if ref_type == "commit"
            else self.git.ref("heads" if ref_type == "branch" else "tags", ref_name)
        )
        for _ in range(4):
            prior = self.cache.ensure_ref(repository, ref_type, ref_name)
            commit = self.git.object(selector)
            if self.cache.put_ref(
                repository,
                ref_type,
                ref_name,
                commit_sha=commit,
                etag=None,
                generation=prior["generation"],
            ):
                current = self.cache.get_ref(repository, ref_type, ref_name)
                if current is None:
                    raise IntegrityViolation("Local Git ref marker disappeared.")
                return ResolvedRef(
                    repository,
                    ref_type,
                    ref_name,
                    commit,
                    "verified",
                    ref_type == "tag" and commit != current["first_commit_sha"],
                )
        raise StateConflict(
            "The source reference changed during verification.",
            code="snapshot.source.ref_changed",
        )

    def read_pinned_file(
        self, repository: str, commit_sha: str, path: str
    ) -> PinnedSource:
        self.git.require_repository(repository)
        _sha(commit_sha)
        _path(path)
        cached = self.cache.get_source(repository, commit_sha, path)
        if cached is not None:
            return cached
        source = self.git.read_file(commit_sha, path)
        self.cache.put_source(source)
        return source

    def last_pinned_file_change(
        self, repository: str, commit_sha: str, path: str
    ) -> str | None:
        self.read_pinned_file(repository, commit_sha, path)
        date = self.git.text("log", "-1", "--format=%cI", commit_sha, "--", path)
        return (
            datetime.fromisoformat(date)
            .astimezone(UTC)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )

    def list_pinned_directory(
        self, repository: str, commit_sha: str, directory: str
    ) -> tuple[PinnedDirectoryFile, ...]:
        self.git.require_repository(repository)
        self.git.object(_sha(commit_sha))
        _path(f"{directory}/_")
        result = self.git.run(
            "ls-tree", "-z", f"{commit_sha}:{directory}", optional=True
        )
        entries = []
        for entry in (result or b"").split(b"\0"):
            if not entry:
                continue
            metadata, name = entry.split(b"\t", 1)
            if metadata.split()[1] == b"blob":
                filename = name.decode("utf-8")
                entries.append(
                    PinnedDirectoryFile(
                        name=filename,
                        path=_path(f"{directory}/{filename}"),
                        blob_sha=_sha(metadata.split()[2].decode("ascii")),
                    )
                )
        return tuple(entries)
