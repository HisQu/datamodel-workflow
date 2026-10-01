"""Local Git prompt I/O for the isolated research-trial developer process."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from datetime import datetime, UTC
from pathlib import Path
from typing import Any
from collections.abc import Mapping

import requests
from pymongo.database import Database

from datamodel_workflow.datamodel_snapshots.content_cache import MongoSnapshotCache
from datamodel_workflow.datamodel_snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.generation.prompt_repository import (
    BranchPrompt,
    PersonalPromptPage,
    PromptWriteReceipt,
)
from datamodel_workflow.generation.prompts import PromptSource, personal_prompt_path

REPOSITORY = "HisQu/research-trial"
BRANCH = "main"
_SHA = re.compile(r"[0-9a-f]{40}\Z")


def _git_environment(extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """Keep caller Git overrides from redirecting this isolated repository."""
    return {
        **{
            key: value
            for key, value in os.environ.items()
            if not key.upper().startswith("GIT_")
        },
        **(extra or {}),
    }


def snapshot_cache(database: Database[dict[str, Any]]) -> MongoSnapshotCache:
    return MongoSnapshotCache(
        refs=database["dmw_snapshot_refs"],
        blobs=database["dmw_snapshot_blobs"],
        manifests=database["dmw_snapshot_manifests"],
    )


class LocalPromptGit:
    def __init__(
        self, path: Path, cache: MongoSnapshotCache, *, repository: str = REPOSITORY
    ):
        self.path = path.resolve()
        self.cache = cache
        self.repository = repository

    def _git(
        self, *args: str, input: bytes | None = None, env: dict[str, str] | None = None
    ) -> bytes:
        result = subprocess.run(
            ["git", *args],
            cwd=self.path,
            input=input,
            capture_output=True,
            env=_git_environment(env),
            check=False,
        )
        if result.returncode:
            raise RuntimeError(
                f"local research-trial Git operation failed: {' '.join(args[:2])}"
            )
        return result.stdout

    def _head(self) -> str:
        return self._git("rev-parse", f"refs/heads/{BRANCH}").decode("ascii").strip()

    def _check(self, repository: str, branch: str) -> None:
        if repository != self.repository or branch != BRANCH:
            raise ValueError(
                "research-trial Git repository or branch differs from configuration"
            )

    def _entry(self, commit: str, path: str) -> tuple[str, bytes] | None:
        if _SHA.fullmatch(commit) is None:
            raise ValueError("invalid Git commit")
        PinnedSource(
            repository=self.repository, commit_sha=commit, path=path, content=b""
        )
        listing = self._git("ls-tree", "-z", commit, "--", path).rstrip(b"\0")
        if not listing:
            return None
        fields, _, listed_path = listing.partition(b"\t")
        if listed_path != path.encode("utf-8") or fields.split()[:2] != [
            b"100644",
            b"blob",
        ]:
            raise RuntimeError("local Git file differs from requested path")
        blob = fields.split()[2].decode("ascii")
        content = self._git("cat-file", "blob", blob)
        if git_blob_sha(content) != blob:
            raise RuntimeError("local Git blob identity differs from bytes")
        return blob, content

    def _publish(self, commit: str, path: str, blob: str, content: bytes) -> None:
        self.cache.put_source(
            PinnedSource(
                repository=self.repository,
                commit_sha=commit,
                path=path,
                content=content,
                expected_blob_sha=blob,
            )
        )

    def read(self, repository: str, branch: str, path: str) -> BranchPrompt:
        self._check(repository, branch)
        head = self._head()
        entry = self._entry(head, path)
        if entry is None:
            return BranchPrompt(head, None, None)
        blob, content = entry
        self._publish(head, path, blob, content)
        return BranchPrompt(head, content.decode("utf-8"), blob)

    def list(
        self,
        repository: str,
        branch: str,
        owner_id: str,
        cursor: str | None = None,
        limit: int = 50,
    ) -> PersonalPromptPage:
        self._check(repository, branch)
        if not 1 <= limit <= 100:
            raise ValueError("invalid personal prompt page size")
        directory = personal_prompt_path(owner_id, "catalogue").rsplit("/", 1)[0]
        if cursor is None:
            commit, after = self._head(), ""
        else:
            commit, separator, after = cursor.partition(":")
            if separator != ":" or _SHA.fullmatch(commit) is None:
                raise ValueError("invalid personal prompt cursor")
            personal_prompt_path(owner_id, after)
        listing = self._git("ls-tree", "-r", "-z", commit, "--", directory)
        candidates: list[tuple[str, str]] = []
        for line in listing.split(b"\0"):
            if not line:
                continue
            path = line.partition(b"\t")[2].decode("utf-8")
            if not path.startswith(directory + "/") or not path.endswith(".yaml"):
                continue
            set_id = path[len(directory) + 1 : -5]
            try:
                if personal_prompt_path(owner_id, set_id) == path and set_id > after:
                    candidates.append((set_id, path))
            except ValueError:
                continue
        candidates.sort()
        items = []
        for set_id, path in candidates[:limit]:
            entry = self._entry(commit, path)
            if entry is None:
                raise RuntimeError(
                    "listed research-trial prompt disappeared from its commit"
                )
            blob, content = entry
            self._publish(commit, path, blob, content)
            items.append((set_id, BranchPrompt(commit, content.decode("utf-8"), blob)))
        next_cursor = f"{commit}:{items[-1][0]}" if len(candidates) > limit else None
        return PersonalPromptPage(tuple(items), next_cursor)

    def write(
        self,
        repository: str,
        branch: str,
        path: str,
        content: str,
        expected_blob_sha: str | None,
    ) -> PromptWriteReceipt:
        self._check(repository, branch)
        head = self._head()
        current = self._entry(head, path)
        if (current[0] if current else None) != expected_blob_sha:
            self._conflict()
        data = content.encode("utf-8")
        blob = (
            self._git("hash-object", "-w", "--stdin", input=data)
            .decode("ascii")
            .strip()
        )
        if blob != git_blob_sha(data):
            raise RuntimeError("local Git did not store the expected blob")
        with tempfile.TemporaryDirectory(prefix="dmw-trial-index-") as temporary:
            env = {
                "GIT_INDEX_FILE": str(Path(temporary) / "index"),
                "GIT_AUTHOR_NAME": "Research Trial",
                "GIT_AUTHOR_EMAIL": "trial@localhost",
                "GIT_COMMITTER_NAME": "Research Trial",
                "GIT_COMMITTER_EMAIL": "trial@localhost",
            }
            self._git("read-tree", head, env=env)
            self._git(
                "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env
            )
            tree = self._git("write-tree", env=env).decode("ascii").strip()
            commit = (
                self._git(
                    "commit-tree",
                    tree,
                    "-p",
                    head,
                    "-m",
                    "Save personal recipe",
                    env=env,
                )
                .decode("ascii")
                .strip()
            )
        result = subprocess.run(
            ["git", "update-ref", f"refs/heads/{BRANCH}", commit, head],
            cwd=self.path,
            env=_git_environment(),
            capture_output=True,
            check=False,
        )
        if result.returncode:
            self._conflict()
        self._publish(commit, path, blob, data)
        return PromptWriteReceipt(commit, blob)

    @staticmethod
    def _conflict() -> None:
        response = requests.Response()
        response.status_code = 409
        raise requests.HTTPError(
            "personal prompt changed during save", response=response
        )

    def last_changed_at(self, source: PromptSource) -> str | None:
        if source.repository != self.repository:
            raise ValueError("unexpected research-trial prompt repository")
        value = self._git(
            "log", "-1", "--format=%cI", source.commit_sha, "--", source.path
        )
        if not value:
            return None
        return (
            datetime.fromisoformat(value.decode("ascii").strip())
            .astimezone(UTC)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        )


def seed_repository(
    repo_path: Path, database: Database[dict[str, Any]], files: Mapping[str, bytes]
) -> str:
    """Commit fixture files and publish their exact pinned bytes into the usual cache."""
    repo_path.mkdir(parents=True, exist_ok=True)
    if not (repo_path / ".git").exists():
        subprocess.run(
            ["git", "init", "-b", BRANCH, str(repo_path)],
            env=_git_environment(),
            check=True,
            capture_output=True,
        )
    adapter = LocalPromptGit(repo_path, snapshot_cache(database))
    previous = subprocess.run(
        ["git", "rev-parse", "--verify", f"refs/heads/{BRANCH}"],
        cwd=repo_path,
        env=_git_environment(),
        capture_output=True,
        check=False,
    )
    head = previous.stdout.decode("ascii").strip() if previous.returncode == 0 else None
    with tempfile.TemporaryDirectory(prefix="dmw-trial-seed-") as temporary:
        env = {
            "GIT_INDEX_FILE": str(Path(temporary) / "index"),
            "GIT_AUTHOR_NAME": "Research Trial",
            "GIT_AUTHOR_EMAIL": "trial@localhost",
            "GIT_COMMITTER_NAME": "Research Trial",
            "GIT_COMMITTER_EMAIL": "trial@localhost",
        }
        adapter._git("read-tree", head if head else "--empty", env=env)
        for path, content in files.items():
            PinnedSource(
                repository=REPOSITORY, commit_sha="0" * 40, path=path, content=content
            )
            target = repo_path / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            blob = (
                adapter._git("hash-object", "-w", "--stdin", input=content)
                .decode("ascii")
                .strip()
            )
            adapter._git(
                "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env
            )
        tree = adapter._git("write-tree", env=env).decode("ascii").strip()
        prior_tree = (
            adapter._git("rev-parse", f"{head}^{{tree}}").decode("ascii").strip()
            if head
            else None
        )
        if tree != prior_tree:
            parents = ("-p", head) if head else ()
            commit = (
                adapter._git(
                    "commit-tree", tree, *parents, "-m", "Seed research trial", env=env
                )
                .decode("ascii")
                .strip()
            )
            expected = head or "0" * 40
            adapter._git("update-ref", f"refs/heads/{BRANCH}", commit, expected)
    commit = adapter._head()
    for path in files:
        entry = adapter._entry(commit, path)
        if entry is None or entry[1] != files[path]:
            raise RuntimeError(f"seeded Git file differs from fixture: {path}")
        adapter._publish(commit, path, *entry)
    prior = adapter.cache.ensure_ref(REPOSITORY, "commit", commit)
    adapter.cache.put_ref(
        REPOSITORY,
        "commit",
        commit,
        commit_sha=commit,
        etag=None,
        generation=prior["generation"],
    )
    return commit
