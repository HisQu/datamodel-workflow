"""The network part of a mirror fetch: `git fetch` as a child process (SC-23, ADR-0035 D6).

The child runs in a process group of its own, so its deadline kills it with what it started
(`git_processes.run_git`); git's own low-speed limit ends a fetch that stalls. The deadline
comes at once when the data volume falls below its floor. It fetches into a
quarantine (`quarantine.py`), never into the source.

A private upstream's lease reaches the child through its environment only: two variables
that only this child has, read by a credential helper scoped to the leased remote. The
helper list is cleared first, so no other helper is asked or told; the lease is in no
argument, no log line, no error and no file, and is gone when the child ends. A redirect to
another address, or another remote, is offered nothing.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.git_host.git_processes import git_process_environment, run_git
from dmw.content.git_host.mirror import MIRROR_TRACKING_PREFIX
from dmw.content.git_host.model import FetchFailure
from dmw.kernel.data_volume import StorageLowError
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.content.git_host.model import UpstreamLease
    from dmw.kernel.config import HostingSettings
    from dmw.kernel.data_volume import DataVolume

_logger: Final = logging.getLogger(__name__)

_CREDENTIAL_HELPER: Final = (
    '!f() { test "$1" = get && '
    'printf \'username=%s\\npassword=%s\\n\' "$DMW_LEASE_USERNAME" "$DMW_LEASE_PASSWORD"; }; f'
)
"""Answers `get` from the child's own two variables; `store` and `erase` do nothing."""
_FORBIDDEN_IN_A_CREDENTIAL: Final = ("\n", "\r", "\0")
_REASONS: Final = (
    ("operation too slow", FetchFailure.STALLED),
    ("timed out", FetchFailure.STALLED),
    ("could not resolve host", FetchFailure.UNREACHABLE),
    ("failed to connect", FetchFailure.UNREACHABLE),
    ("couldn't connect", FetchFailure.UNREACHABLE),
    ("connection refused", FetchFailure.UNREACHABLE),
    ("authentication failed", FetchFailure.NOT_FOUND),
    ("could not read username", FetchFailure.NOT_FOUND),
    ("not found", FetchFailure.NOT_FOUND),
    ("does not appear to be a git repository", FetchFailure.NOT_FOUND),
    ("returned error: 40", FetchFailure.NOT_FOUND),
)


ONE_REF_READ: Final = "refs/dmw/read"
"""Where `fetch_one_into` puts the commit it fetched."""
_FLOOR_CHECK_SECONDS: Final = 1.0
"""How often a fetch looks at the free space: one `statvfs`."""
_NOT_IN_A_REF: Final = frozenset(" \t\r\n\0:^~*?[\\")


@dataclass(frozen=True, slots=True)
class FetchLimits:
    git_executable: str
    deadline_seconds: float
    stall_seconds: int

    @classmethod
    def of(cls, hosting: HostingSettings) -> FetchLimits:
        """The limits the `content.hosting` settings name."""
        return cls(
            git_executable=hosting.git_executable,
            deadline_seconds=hosting.mirror_fetch_deadline_seconds,
            stall_seconds=hosting.mirror_fetch_stall_seconds,
        )


async def fetch_into(  # noqa: PLR0913 - one fetch's facts
    quarantine: Path,
    remote: str,
    branches: Sequence[str],
    lease: UpstreamLease | None,
    limits: FetchLimits,
    *,
    volume: DataVolume,
) -> None:
    """Fetch the branches of `remote` into `refs/dmw/mirror/<branch>` of `quarantine`.
    `DEPENDENCY_UNAVAILABLE` with a `reason` when it fails, `STORAGE_LOW` when it was ended
    because `volume` fell below its floor."""
    refspecs = tuple(
        f"+refs/heads/{branch}:{MIRROR_TRACKING_PREFIX}{branch}" for branch in branches
    )
    await _fetch(quarantine, remote, refspecs, lease, limits, volume=volume)


async def fetch_one_into(  # noqa: PLR0913 - one read's facts
    quarantine: Path,
    remote: str,
    ref: str,
    lease: UpstreamLease | None,
    limits: FetchLimits,
    *,
    volume: DataVolume,
    stop: asyncio.Event | None = None,
) -> None:
    """Fetch the branch, tag or commit `ref` of `remote`, its last commit only, into
    `ONE_REF_READ` of `quarantine`, as `fetch_into` does a mirror's branches. The caller
    checked `ref` as a mirror's branch is (`check_mirror_settings`); a ref holding what a
    refspec reads is refused here too. Once `stop` is set, no `git` starts (`run_git`)."""
    if any(character in ref for character in _NOT_IN_A_REF) or ref.startswith("-"):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A branch, tag or commit name holds no space, colon or pattern.",
            details={"field": "ref", "rule": "plain_ref"},
        )
    refspecs = (f"+{ref}:{ONE_REF_READ}",)
    await _fetch(quarantine, remote, refspecs, lease, limits, volume=volume, depth=1, stop=stop)


async def _fetch(  # noqa: PLR0913 - one fetch's facts
    quarantine: Path,
    remote: str,
    refspecs: Sequence[str],
    lease: UpstreamLease | None,
    limits: FetchLimits,
    *,
    volume: DataVolume,
    depth: int | None = None,
    stop: asyncio.Event | None = None,
) -> None:
    if lease is not None and lease.remote != remote:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A mirror lease names another remote.")
    arguments = (
        f"--git-dir={quarantine}",
        "fetch",
        "--quiet",
        "--no-tags",
        "--no-write-fetch-head",
        "--no-recurse-submodules",
        *(() if depth is None else (f"--depth={depth}",)),
        "--",
        remote,
        *refspecs,
    )
    volume.require_room()
    deadline = asyncio.timeout(limits.deadline_seconds)
    watch = asyncio.create_task(_end_at_floor(volume, deadline))
    try:
        async with deadline:
            returncode, stderr = await run_git(
                limits.git_executable,
                arguments,
                environment=fetch_environment(remote, lease, limits.stall_seconds),
                stop=stop,
            )
    except TimeoutError as error:
        if watch.done():
            raise StorageLowError(watch.result()) from error
        raise _unfetched(FetchFailure.DEADLINE) from error
    except OSError as error:
        _logger.warning("git could not be started for a mirror fetch", exc_info=error)
        raise _unfetched(FetchFailure.OTHER) from error
    finally:
        watch.cancel()
    # A short fetch is over before the watch looks again, and a full disk may be why it failed.
    volume.require_room()
    if returncode != 0:
        reason = reason_of(stderr.decode("utf-8", "replace"))
        _logger.warning(
            "git fetch of a mirror failed",
            extra=log_fields(returncode=returncode, reason=reason.value),
        )
        raise _unfetched(reason)


async def _end_at_floor(volume: DataVolume, deadline: asyncio.Timeout) -> int:
    """The room there is once `volume` is below its floor (none if it can't be read), after
    bringing `deadline` to now: the fetch ends as at its deadline."""
    room = 0
    with contextlib.suppress(OSError):
        while (room := volume.read().room_bytes) >= 0:  # noqa: ASYNC110 - a disk sends no event
            await asyncio.sleep(_FLOOR_CHECK_SECONDS)
    if not deadline.expired():
        deadline.reschedule(asyncio.get_running_loop().time())
    return min(room, 0)


def fetch_environment(
    remote: str, lease: UpstreamLease | None, stall_seconds: int
) -> dict[str, str]:
    """The clean environment of a `git` child, git's settings for a fetch and, for a lease,
    its helper and two values; nothing else."""
    settings = [
        ("gc.auto", "0"),
        ("maintenance.auto", "false"),
        ("http.lowSpeedLimit", "1"),
        ("http.lowSpeedTime", str(stall_seconds)),
        ("credential.helper", ""),
        ("credential.useHttpPath", "true"),
    ]
    environment = git_process_environment() | {"GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    if lease is not None:
        username, password = lease.username, lease.password.get_secret_value()
        if any(c in value for value in (username, password) for c in _FORBIDDEN_IN_A_CREDENTIAL):
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "The connection's credential cannot be used.",
                details={"reason": FetchFailure.OTHER.value},
            )
        settings.append((f"credential.{remote}.helper", _CREDENTIAL_HELPER))
        environment |= {"DMW_LEASE_USERNAME": username, "DMW_LEASE_PASSWORD": password}
    environment["GIT_CONFIG_COUNT"] = str(len(settings))
    for index, (key, value) in enumerate(settings):
        environment[f"GIT_CONFIG_KEY_{index}"] = key
        environment[f"GIT_CONFIG_VALUE_{index}"] = value
    return environment


def reason_of(stderr: str) -> FetchFailure:
    """Why `git fetch` failed, from what it wrote; the text itself is never kept."""
    lowered = stderr.lower()
    return next((reason for marker, reason in _REASONS if marker in lowered), FetchFailure.OTHER)


def _unfetched(reason: FetchFailure) -> DmwError:
    message = (
        "The fetch took longer than this server allows."
        if reason is FetchFailure.DEADLINE
        else "The mirror's upstream could not be fetched."
    )
    return DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, message, details={"reason": reason.value})
