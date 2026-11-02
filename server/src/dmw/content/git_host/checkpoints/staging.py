"""A checkpoint's repository, built without copying objects, and its Git bundle (ADR-0042 D3,
D4; built provisionally, awaiting acceptance).

The staging repository borrows the objects of the project's repositories (alternates) and
writes only the manifest commit of its own. `git update-ref --stdin` then sets every ref in
one transaction and `git bundle create --all` writes every ref, HEAD and the objects they
reach into one file; libgit2 cannot write bundles. Both run with long paths allowed, since a
checkpoint's ref names are long, and share one deadline.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import signal
import sys
from typing import TYPE_CHECKING, Final

import pygit2
from pygit2.enums import FileMode

from dmw.content.git_host.cgi_backend import git_process_environment
from dmw.content.git_host.checkpoints.layout import (
    CHECKPOINT_FORMAT,
    MANIFEST_BRANCH,
    MANIFEST_FILE_NAME,
    MANIFEST_REFERENCE,
    manifest_document,
)
from dmw.content.git_host.scratch_repositories import borrow_objects
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import GitObjectId
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.content.git_host.checkpoints.layout import ProjectCheckpoint
    from dmw.content.versioning.ports import ReferenceName
    from dmw.content.versioning.pygit2_store import CommitterIdentity

_STDERR_LOGGED_CHARACTERS: Final = 2000
_logger: Final = logging.getLogger(__name__)


def stage_checkpoint(
    directory: Path,
    checkpoint: ProjectCheckpoint,
    *,
    repositories: Sequence[Path],
    committer: CommitterIdentity,
) -> tuple[tuple[ReferenceName, GitObjectId], ...]:
    """Make the checkpoint's bare repository at `directory`, borrowing the objects of
    `repositories` (the project's repository folders), with its manifest commit. HEAD names
    the manifest branch. No ref is set yet: this returns every ref `write_bundle` sets, the
    manifest branch included."""
    repository = pygit2.init_repository(str(directory), bare=True, initial_head=MANIFEST_BRANCH)
    try:
        borrow_objects(directory, repositories)
        manifest = _manifest_commit(repository, checkpoint, committer)
    finally:
        repository.free()
    return (
        *((reference.checkpoint, reference.target) for reference in checkpoint.references),
        (MANIFEST_REFERENCE, manifest),
    )


async def write_bundle(
    directory: Path,
    references: Sequence[tuple[ReferenceName, GitObjectId]],
    output: Path,
    *,
    git_executable: str,
    timeout_seconds: float,
) -> None:
    """Set `references` in the staged repository in one transaction, then write it to the
    Git bundle `output`. A `git` still running at the deadline is killed."""
    creations = "".join(f"create {name} {target}\n" for name, target in references)
    try:
        async with asyncio.timeout(timeout_seconds):
            await _git(git_executable, directory, ("update-ref", "--stdin"), creations)
            await _git(git_executable, directory, ("bundle", "create", str(output), "--all"), None)
    except TimeoutError as error:
        raise DmwError(
            ErrorCode.CONTENT_STORE_FAILED,
            "Writing the project's checkpoint took longer than this server allows.",
            details={"rule": "timeout", "limit_seconds": timeout_seconds},
            cause=error,
        ) from error


async def _git(
    git_executable: str, directory: Path, arguments: Sequence[str], given: str | None
) -> None:
    """Run one `git` command on the repository at `directory`, fed `given`; killed if the
    caller stops waiting. `CONTENT_STORE_FAILED` if it cannot start or fails."""
    try:
        process = await asyncio.create_subprocess_exec(
            git_executable,
            "-c",
            "core.longpaths=true",
            f"--git-dir={directory}",
            *arguments,
            stdin=asyncio.subprocess.DEVNULL if given is None else asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            env=git_process_environment(),
            # Its own process group, so a kill reaches the `pack-objects` it starts too.
            start_new_session=sys.platform != "win32",
        )
    except OSError as error:
        _logger.warning("git could not be started for a checkpoint", exc_info=error)
        raise _not_written(error) from error
    try:
        _, stderr = await process.communicate(None if given is None else given.encode())
    except BaseException:
        _kill_group(process)
        with contextlib.suppress(Exception):
            await process.wait()
        raise
    if process.returncode != 0:
        _logger.warning(
            "git failed for a checkpoint",
            extra=log_fields(
                command=arguments[0],
                returncode=process.returncode,
                stderr=stderr.decode("utf-8", "replace")[-_STDERR_LOGGED_CHARACTERS:],
            ),
        )
        raise _not_written(None)


def _kill_group(process: asyncio.subprocess.Process) -> None:
    """Kill `git` and what it started. The group's ID is `git`'s own PID, which stays taken
    while `git` is not reaped (`returncode` is `None`), so the kill cannot reach another
    process. On Windows, where the server does not run in production, only `git` itself is
    killed."""
    if process.returncode is not None:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        if sys.platform != "win32":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()


def _not_written(cause: BaseException | None) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_STORE_FAILED,
        "The project's checkpoint could not be written.",
        cause=cause,
    )


def _manifest_commit(
    repository: pygit2.Repository, checkpoint: ProjectCheckpoint, committer: CommitterIdentity
) -> GitObjectId:
    """One commit without parents holding `checkpoint.json`, by the server at the time the
    checkpoint was taken."""
    builder = repository.TreeBuilder()
    builder.insert(
        MANIFEST_FILE_NAME, repository.create_blob(manifest_document(checkpoint)), FileMode.BLOB
    )
    signature = pygit2.Signature(
        committer.name, committer.email, int(checkpoint.taken_at.timestamp()), 0
    )
    message = (
        f"Checkpoint of {checkpoint.project_name}\n\n"
        f"{CHECKPOINT_FORMAT}, taken {checkpoint.taken_at.isoformat()}.\n"
    )
    commit = repository.create_commit(None, signature, signature, message, builder.write(), [])
    return GitObjectId.parse(str(commit))
