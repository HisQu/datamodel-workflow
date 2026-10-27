"""The quarantine of a private mirror fetch (ADR-0035 D5): a repository inside the source's
folder that borrows the source's objects (Git alternates) and starts from its refs, so the
fetch stays incremental while nothing new enters the source's object store. What it holds
is admitted only while module A keeps the grant; otherwise it is deleted. DMW's Git host
serves only `info/refs`, `git-upload-pack` and `git-receive-pack` of a repository, so the
folder itself is never served.
"""

from __future__ import annotations

import logging
import shutil
import stat
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pygit2

from dmw.content.git_host.mirror import MIRROR_TRACKING_PREFIX, fetch_tracking_refs
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.content.git_host.model import UpstreamLease

_PREFIX: Final = "dmw-quarantine-"
_logger: Final = logging.getLogger(__name__)


def new_quarantine(directory: Path) -> Path:
    """An empty quarantine folder inside the source's `directory`. Leftovers of a fetch that
    stopped half-way are deleted first; the caller holds the repository's write lock."""
    for stale in directory.glob(f"{_PREFIX}*"):
        discard_quarantine(stale)
    return Path(tempfile.mkdtemp(prefix=_PREFIX, dir=directory))


def fill_quarantine(
    directory: Path, quarantine: Path, remote: str, branches: Sequence[str], lease: UpstreamLease
) -> None:
    """Fetch the private upstream into `quarantine`, borrowing the source's objects."""
    held: pygit2.Repository | None = None
    source: pygit2.Repository | None = None
    try:
        held = pygit2.init_repository(str(quarantine), bare=True)
        objects = (directory / "objects").resolve().as_posix()
        (quarantine / "objects" / "info" / "alternates").write_text(
            f"{objects}\n", encoding="utf-8"
        )
        source = pygit2.Repository(str(directory))
        for name in source.references:
            if name.startswith(("refs/heads/", MIRROR_TRACKING_PREFIX)):
                held.references.create(name, source.references[name].target, force=True)
    finally:
        for repository in (held, source):
            if repository is not None:
                repository.free()
    fetch_tracking_refs(quarantine, remote, branches, lease)


def admit_quarantine(directory: Path, quarantine: Path, branches: Sequence[str]) -> None:
    """Copy what the quarantine fetched into the source and set its tracking refs; a local
    fetch, without credentials."""
    source: pygit2.Repository | None = None
    try:
        source = pygit2.Repository(str(directory))
        source.remotes.create_anonymous(str(quarantine)).fetch(
            [f"+{ref}:{ref}" for ref in (f"{MIRROR_TRACKING_PREFIX}{name}" for name in branches)]
        )
    except (pygit2.GitError, OSError, ValueError) as error:
        raise DmwError(
            ErrorCode.CONTENT_STORE_FAILED,
            "A fetched upstream could not be taken into the source.",
            cause=error,
        ) from error
    finally:
        if source is not None:
            source.free()


def discard_quarantine(quarantine: Path) -> None:
    """Delete a quarantine; never raises, so it cannot hide the error that ended a fetch.
    Git writes pack files read-only, which Windows will not delete, so they are made
    writable first. One that cannot be deleted now goes with the source's next fetch."""

    def writable_and_again(function: Callable[[str], object], path: str, _: BaseException) -> None:
        Path(path).chmod(stat.S_IWRITE | stat.S_IREAD)
        function(path)

    try:
        if quarantine.exists():
            shutil.rmtree(quarantine, onexc=writable_and_again)
    except OSError:
        _logger.warning("A mirror quarantine could not be deleted yet; the next fetch will")
