"""A checkpoint's repository, built without copying objects, and its Git bundle (ADR-0042 D3,
D4; built provisionally, awaiting acceptance).

The staging repository borrows the objects of the project's repositories (alternates) and
writes only the manifest commit of its own. Its refs go straight into `packed-refs`, so no
ref becomes a file whose path Windows finds too long. `git bundle create --all` then writes
every ref, HEAD and the objects they reach into one file; libgit2 cannot write bundles.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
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
    from collections.abc import Iterable, Sequence
    from pathlib import Path

    from dmw.content.git_host.checkpoints.layout import ProjectCheckpoint
    from dmw.content.versioning.ports import ReferenceName
    from dmw.content.versioning.pygit2_store import CommitterIdentity

_PACKED_REFS_HEADER: Final = "# pack-refs with: sorted \n"
_STDERR_LOGGED_CHARACTERS: Final = 2000
_logger: Final = logging.getLogger(__name__)


def stage_checkpoint(
    directory: Path,
    checkpoint: ProjectCheckpoint,
    *,
    repositories: Sequence[Path],
    committer: CommitterIdentity,
) -> None:
    """Make the checkpoint's repository at `directory`, borrowing the objects of
    `repositories` (the project's repository folders). HEAD names the manifest branch."""
    repository = pygit2.init_repository(str(directory), bare=True, initial_head=MANIFEST_BRANCH)
    try:
        borrow_objects(directory, repositories)
        manifest = _manifest_commit(repository, checkpoint, committer)
    finally:
        repository.free()
    _write_packed_refs(
        directory,
        [
            *((reference.checkpoint, reference.target) for reference in checkpoint.references),
            (MANIFEST_REFERENCE, manifest),
        ],
    )


async def write_bundle(
    directory: Path, output: Path, *, git_executable: str, timeout_seconds: float
) -> None:
    """Write every ref of the repository at `directory`, with HEAD and all objects they
    reach, to the Git bundle `output`. The `git` process is killed at the deadline."""
    try:
        process = await asyncio.create_subprocess_exec(
            git_executable,
            f"--git-dir={directory}",
            "bundle",
            "create",
            str(output),
            "--all",
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            env=git_process_environment(),
        )
    except OSError as error:
        _logger.warning("git could not be started for a checkpoint", exc_info=error)
        raise _not_written(error) from error
    try:
        async with asyncio.timeout(timeout_seconds):
            _, stderr = await process.communicate()
    except TimeoutError as error:
        await _kill(process)
        raise DmwError(
            ErrorCode.CONTENT_STORE_FAILED,
            "Writing the project's checkpoint took longer than this server allows.",
            details={"rule": "timeout", "limit_seconds": timeout_seconds},
            cause=error,
        ) from error
    except BaseException:
        await _kill(process)
        raise
    if process.returncode != 0:
        _logger.warning(
            "git bundle create failed",
            extra=log_fields(
                returncode=process.returncode,
                stderr=stderr.decode("utf-8", "replace")[-_STDERR_LOGGED_CHARACTERS:],
            ),
        )
        raise _not_written(None)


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


def _write_packed_refs(
    directory: Path, references: Iterable[tuple[ReferenceName, GitObjectId]]
) -> None:
    """Git's `packed-refs` file: one `<object> <ref>` line per ref, sorted by the ref's
    bytes, as the header's `sorted` promises."""
    lines = sorted(
        (f"{target} {name}\n" for name, target in references),
        key=lambda line: line.split(" ", 1)[1].encode(),
    )
    (directory / "packed-refs").write_bytes(f"{_PACKED_REFS_HEADER}{''.join(lines)}".encode())


async def _kill(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            process.kill()
    with contextlib.suppress(Exception):
        await process.wait()
