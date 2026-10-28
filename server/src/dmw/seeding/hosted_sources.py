"""Hosted sources a seed carries: files of an upstream repository, byte for byte, that the
project's tools read as a `source_version` (content.md D-18), loaded without GitHub access.

A private upstream cannot be fetched by a fresh installation yet, and a seed must load the same
everywhere. So `seed.json` names each source by `name`, its `upstream` (repository and commit,
recorded as provenance) and its `files`: each by its path in the upstream repository and the
SHA-256 of its bytes, the pin, the way Daniel's ontology files and the reviewed tool wheels are
pinned. The seed keeps the files under `directory`, unchanged and never edited in DMW.

The loader checks every file against its pin, makes one commit of exactly those files with fixed
metadata (so its ID is the same in every installation), creates the hosted source in the project
and pushes the commit as its `main` through the server's own Git host, with a Git token of the
loading user, as a maintainer would. A source whose `main` is that commit is left as it is; one
whose `main` moved on is never reset. Git runs as a subprocess with a deadline.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from dmw.seeding.failures import SeedingFailedError

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.seeding.api_client import DmwApiClient

GIT_TIMEOUT_SECONDS: Final = 120.0
MAIN_REFERENCE: Final = "refs/heads/main"
GIT_TOKEN_LABEL: Final = "dmw-seed-processes"  # noqa: S105 - the token's label, no secret
COMMIT_IDENTITY: Final = {
    "GIT_AUTHOR_NAME": "DMW seed",
    "GIT_AUTHOR_EMAIL": "seed@dmw.invalid",
    "GIT_COMMITTER_NAME": "DMW seed",
    "GIT_COMMITTER_EMAIL": "seed@dmw.invalid",
}
"""Fixed, with the upstream commit's time, so the carried commit has one ID everywhere."""
_SHA256: Final = r"^[0-9a-f]{64}$"
_COMMIT: Final = r"^[0-9a-f]{40}$"


class UpstreamCommit(BaseModel):
    """Where the carried files come from: provenance, not fetched."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    repository: str = Field(min_length=1, max_length=2000)
    commit: str = Field(pattern=_COMMIT)
    committed_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
    """The upstream commit's time, UTC: the carried commit's time."""


class CarriedFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str = Field(
        min_length=1, max_length=1000, pattern=r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$"
    )
    """Its path in the upstream repository, and in the hosted source."""
    sha256: str = Field(pattern=_SHA256)


class HostedSourceSeed(BaseModel):
    """A hosted source a seed carries (`seed.json` `hosted_sources`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    directory: str = Field(min_length=1)
    """Where the seed keeps the files, relative to the seed, each at its upstream path."""
    upstream: UpstreamCommit
    files: tuple[CarriedFile, ...] = Field(min_length=1)

    def message(self) -> str:
        paths = ", ".join(carried.path for carried in self.files)
        return (
            f"{self.name} at {self.upstream.commit}\n\nFrom {self.upstream.repository}, "
            f"carried by the seed unchanged and pinned by SHA-256: {paths}.\n"
        )


class _SourceRead(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    repository_id: str
    name: str


class _TokenRead(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    token: str


_SOURCES: Final = TypeAdapter(list[_SourceRead])


@dataclass(frozen=True, slots=True)
class HostedSourceReport:
    name: str
    repository_id: str
    commit: str
    outcome: str
    """`pushed`, `present`, or `kept at <commit>` for a `main` that moved on."""


def seed_hosted_sources(
    api: DmwApiClient,
    project_id: str,
    sources: Sequence[HostedSourceSeed],
    *,
    seed_directory: Path,
    origin: str,
) -> tuple[HostedSourceReport, ...]:
    """Create each source in the project with its carried files as `main`; no network but
    the server at `origin`."""
    if not sources:
        return ()
    path = f"/projects/{project_id}/sources"
    existing = {
        source.name: source.repository_id for source in _read(_SOURCES, api.json("GET", path))
    }
    issued = api.json(
        "POST", f"/projects/{project_id}/git-tokens", json_body={"label": GIT_TOKEN_LABEL}
    )
    authorised = _basic_authorisation(_read(TypeAdapter(_TokenRead), issued).token)
    reports: list[HostedSourceReport] = []
    for source in sources:
        with tempfile.TemporaryDirectory(prefix="dmw-seed-source-") as scratch:
            repository = Path(scratch) / "repository"
            commit = _carried_commit(source, seed_directory / source.directory, repository)
            repository_id = (
                existing.get(source.name)
                or _read(
                    TypeAdapter(_SourceRead),
                    api.json("POST", path, json_body={"name": source.name}),
                ).repository_id
            )
            remote = f"{origin.rstrip('/')}/git/{repository_id}.git"
            head = _remote_main(remote, authorised)
            if head is None:
                _git(
                    "push",
                    "--quiet",
                    remote,
                    f"{MAIN_REFERENCE}:{MAIN_REFERENCE}",
                    directory=repository,
                    environment=authorised,
                )
                outcome = "pushed"
            else:
                outcome = "present" if head == commit else f"kept at {head}"
        reports.append(HostedSourceReport(source.name, repository_id, commit, outcome))
    return tuple(reports)


def carried_commit_id(source: HostedSourceSeed, files: Path) -> str:
    """The ID of the commit the loader makes of the carried files."""
    with tempfile.TemporaryDirectory(prefix="dmw-seed-source-") as scratch:
        return _carried_commit(source, files, Path(scratch) / "repository")


def _carried_commit(source: HostedSourceSeed, files: Path, repository: Path) -> str:
    """One commit of exactly the pinned files, as `main` of a new repository at `repository`;
    `SeedingFailedError` if a file is missing or differs from its pin."""
    _git("init", "--quiet", str(repository))
    for carried in source.files:
        # Absolute: Git runs in the scratch repository, and seeds are named relative to server/.
        path = files.joinpath(*PurePosixPath(carried.path).parts).resolve()
        try:
            content = path.read_bytes()
        except OSError as error:
            message = f"The seed lacks {carried.path} of {source.name} at {path}."
            raise SeedingFailedError(message) from error
        digest = hashlib.sha256(content).hexdigest()
        if digest != carried.sha256:
            message = f"{path} has SHA-256 {digest}, not the pinned {carried.sha256}."
            raise SeedingFailedError(message)
        blob = _git(
            "hash-object", "-w", "--no-filters", str(path), directory=repository
        ).stdout.strip()
        _git(
            "update-index",
            "--add",
            "--cacheinfo",
            f"100644,{blob},{carried.path}",
            directory=repository,
        )
    tree = _git("write-tree", directory=repository).stdout.strip()
    at = f"{source.upstream.committed_at.removesuffix('Z')} +0000"
    commit = _git(
        "commit-tree",
        tree,
        "-m",
        source.message(),
        directory=repository,
        environment={**COMMIT_IDENTITY, "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at},
    ).stdout.strip()
    _git("update-ref", MAIN_REFERENCE, commit, directory=repository)
    return commit


def _read[ReadT](adapter: TypeAdapter[ReadT], value: object) -> ReadT:
    try:
        return adapter.validate_python(value)
    except ValidationError as error:
        message = f"The server's answer about hosted sources cannot be read: {error}"
        raise SeedingFailedError(message) from error


def _remote_main(remote: str, authorised: Mapping[str, str]) -> str | None:
    listed = _git("ls-remote", remote, MAIN_REFERENCE, environment=authorised).stdout.split()
    return listed[0] if listed else None


def _basic_authorisation(token: str) -> dict[str, str]:
    """The Git token as the password of HTTP Basic, in Git's environment configuration, so it
    shows in no command line, remote URL or message."""
    credentials = base64.b64encode(f"dmw:{token}".encode()).decode()
    return {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.extraHeader",
        "GIT_CONFIG_VALUE_0": f"Authorization: Basic {credentials}",
    }


def _git(
    *arguments: str,
    directory: Path | None = None,
    environment: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    executable = shutil.which("git")
    if executable is None:
        message = "Git is not on PATH; a seed with hosted sources needs it."
        raise SeedingFailedError(message)
    command = [executable, *(("-C", str(directory)) if directory is not None else ()), *arguments]
    try:
        completed = subprocess.run(  # noqa: S603 - Git, with arguments this module builds
            command,
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
            # Without the user's own Git settings: the commit's ID depends on nothing of theirs.
            env={
                **os.environ,
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_TERMINAL_PROMPT": "0",
                **(environment or {}),
            },
        )
    except subprocess.TimeoutExpired as error:
        message = f"git {arguments[0]} took longer than {GIT_TIMEOUT_SECONDS:.0f} s."
        raise SeedingFailedError(message) from error
    if completed.returncode != 0:
        shown = " ".join(re.sub(r"//[^/@]*@", "//", argument) for argument in arguments[:2])
        message = f"git {shown} failed: {completed.stderr.strip()}"
        raise SeedingFailedError(message)
    return completed
