"""Validated local Git plumbing and atomic references for demo I/O ports."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from datamodel_workflow.core.context import SourcePath
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    StateConflict,
)
from datamodel_workflow.datamodel.snapshots.models import PinnedSource

_ZERO = "0" * 40


def _sha(value: str) -> str:
    if re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise InvalidRequest(
            "An exact Git hash is required.", code="snapshot.sha_invalid"
        )
    return value


def _path(value: str) -> str:
    TypeAdapter(SourcePath).validate_python(value)
    if any(ord(character) < 32 for character in value):
        raise InvalidRequest("Invalid Git source path.", code="snapshot.path_invalid")
    return value


def _git_environment() -> dict[str, str]:
    # Never inherit Git credentials, external config, tracing or alternate stores.
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("GIT_")
    }
    environment.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_SYSTEM=os.devnull,
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        GIT_AUTHOR_NAME="Fictional demo",
        GIT_AUTHOR_EMAIL="demo@example.test",
        GIT_COMMITTER_NAME="Fictional demo",
        GIT_COMMITTER_EMAIL="demo@example.test",
    )
    return environment


class LocalGitRepository:
    """One local object database, with validated refs and atomic ref updates."""

    def __init__(self, root: Path, repository: str) -> None:
        self.git_dir = root.resolve() / ".dmw-local-git"
        self.repository = repository
        PinnedSource(
            repository=repository, commit_sha=_ZERO, path="identity", content=b""
        )

    def run(
        self,
        *arguments: str,
        content: bytes | None = None,
        environment: Mapping[str, str] | None = None,
        optional: bool = False,
    ) -> bytes | None:
        result = subprocess.run(
            ["git", f"--git-dir={self.git_dir}", *arguments],
            input=content,
            capture_output=True,
            env={**_git_environment(), **(environment or {})},
            timeout=30,
            check=False,
        )
        if result.returncode:
            if optional:
                return None
            raise IntegrityViolation("The isolated local Git operation failed.")
        return result.stdout

    def text(
        self,
        *arguments: str,
        content: bytes | None = None,
        environment: Mapping[str, str] | None = None,
    ) -> str:
        # Required Git plumbing results are ASCII hashes/dates, never source text.
        result = self.run(*arguments, content=content, environment=environment)
        if result is None:
            raise IntegrityViolation("The local Git object is missing.")
        return result.decode("ascii").strip()

    def require_repository(self, repository: str) -> None:
        if repository != self.repository:
            raise InvalidRequest(
                "Source repository differs from the installed demo.",
                code="publication.repository.adapter_mismatch",
            )
        stored = self.text("config", "--local", "--get", "dmw.repository")
        if stored != repository:
            raise IntegrityViolation(
                "Local Git repository identity differs from its installation."
            )

    def ref(self, kind: str, name: str) -> str:
        selected = f"refs/{kind}/{name}"
        if self.run("check-ref-format", selected, optional=True) is None:
            raise InvalidRequest("Invalid Git reference.", code="snapshot.ref_invalid")
        return selected

    def object(self, selector: str, object_type: str = "commit") -> str:
        result = self.run(
            "rev-parse",
            "--verify",
            "--end-of-options",
            f"{selector}^{{{object_type}}}",
            optional=True,
        )
        if result is None:
            raise ResourceNotFound("The selected local Git object is unavailable.")
        return _sha(result.decode("ascii").strip())

    def entry(self, commit: str, path: str) -> tuple[str, str] | None:
        self.object(_sha(commit))
        selected = _path(path)
        result = self.run("ls-tree", "-z", commit, "--", selected)
        if not result:
            return None
        for entry in result.split(b"\0"):
            if not entry:
                continue
            metadata, name = entry.split(b"\t", 1)
            if name.decode("utf-8") == selected:
                return (
                    metadata.split()[1].decode("ascii"),
                    _sha(metadata.split()[2].decode("ascii")),
                )
        return None

    def blob(self, commit: str, path: str) -> str | None:
        entry = self.entry(commit, path)
        return entry[1] if entry is not None and entry[0] == "blob" else None

    def commit_files(
        self,
        files: Mapping[str, bytes],
        *,
        parent: str | None,
        message: str,
        commit_time: str,
    ) -> str:
        parsed = datetime.fromisoformat(commit_time.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise IntegrityViolation("A Git commit timestamp needs a timezone.")
        date = parsed.astimezone(UTC).isoformat(timespec="seconds")
        with TemporaryDirectory(prefix="dmw-demo-index-") as directory:
            environment = {
                "GIT_INDEX_FILE": str(Path(directory) / "index"),
                "GIT_AUTHOR_DATE": date,
                "GIT_COMMITTER_DATE": date,
            }
            self.run(
                "read-tree",
                self.object(_sha(parent)) if parent else "--empty",
                environment=environment,
            )
            for path, content in sorted(files.items()):
                blob = self.text("hash-object", "-w", "--stdin", content=content)
                self.run(
                    "update-index",
                    "--add",
                    "--cacheinfo",
                    "100644",
                    blob,
                    _path(path),
                    environment=environment,
                )
            tree = self.text("write-tree", environment=environment)
            parents = ("-p", parent) if parent else ()
            return self.text(
                "commit-tree",
                tree,
                *parents,
                content=(message + "\n").encode(),
                environment=environment,
            )

    def read_file(self, commit_sha: str, path: str) -> PinnedSource:
        blob = self.blob(commit_sha, path)
        if blob is None:
            raise ResourceNotFound("The pinned source file does not exist.")
        content = self.run("cat-file", "blob", blob)
        if content is None:
            raise IntegrityViolation("The local source blob disappeared.")
        return PinnedSource(
            repository=self.repository,
            commit_sha=commit_sha,
            path=path,
            content=content,
            expected_blob_sha=blob,
        )

    def update(self, reference: str, commit: str, previous: str, *, code: str) -> None:
        self.object(_sha(commit))
        if (
            self.run("update-ref", reference, commit, _sha(previous), optional=True)
            is None
        ):
            raise StateConflict(
                "The Git reference changed; refresh and retry.", code=code
            )
