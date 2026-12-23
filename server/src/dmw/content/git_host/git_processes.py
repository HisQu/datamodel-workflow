"""How the server runs `git` as a child process: what it gets from the environment, and how
it is stopped. Each `git` runs in its own process group, so stopping it at a deadline stops
what it started too (`upload-pack`, `pack-objects`)."""

from __future__ import annotations

import asyncio
import contextlib
import os
from typing import TYPE_CHECKING, Final

from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.child_processes import OWN_PROCESS_GROUP, kill_with_children

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

_INHERITED_ENVIRONMENT: Final = (
    "PATH",
    "SYSTEMROOT",
    "SystemRoot",
    "WINDIR",
    "COMSPEC",
    "TEMP",
    "TMP",
    "TMPDIR",
    "LANG",
    "LC_ALL",
)


class GitNotStarted(Exception):  # noqa: N818 - says what happened, as OSError does
    """`run_git` started no `git`: its caller is stopping."""


def git_process_environment() -> dict[str, str]:
    """What a `git` child process of the server gets: the few variables it needs to run, and
    no system configuration."""
    environment = {name: os.environ[name] for name in _INHERITED_ENVIRONMENT if name in os.environ}
    environment["GIT_CONFIG_NOSYSTEM"] = "1"
    return environment


async def run_git(
    git_executable: str,
    arguments: Sequence[str],
    *,
    environment: Mapping[str, str],
    given: bytes | None = None,
    stop: asyncio.Event | None = None,
) -> tuple[int, bytes]:
    """Run one `git` with `arguments`, fed `given`, and return its exit code and standard
    error. If the caller stops waiting (its deadline or a cancellation), `git` is killed with
    what it started, also while it is still starting. `OSError` if it cannot start;
    `GitNotStarted` once `stop` is set, checked in the same step that starts `git`, so a
    stopping server starts none."""

    async def launch() -> asyncio.subprocess.Process:
        if stop is not None and stop.is_set():
            raise GitNotStarted
        return await asyncio.create_subprocess_exec(
            git_executable,
            *arguments,
            stdin=asyncio.subprocess.DEVNULL if given is None else asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            env=dict(environment),
            start_new_session=OWN_PROCESS_GROUP,
        )

    starting = asyncio.ensure_future(launch())
    try:
        process = await asyncio.shield(starting)
    except asyncio.CancelledError:
        await _stop_once_started(starting)
        raise
    try:
        _, stderr = await process.communicate(given)
    except BaseException:
        await _stop(process)
        raise
    return (process.returncode or 0), stderr


async def _stop_once_started(starting: asyncio.Future[asyncio.subprocess.Process]) -> None:
    """The caller stopped waiting while `git` started: let the start end, so that `git` and
    what it started already are stopped as one group, never left running."""
    while not starting.done():
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.wait({starting})
    if starting.cancelled() or starting.exception() is not None:
        return
    await _stop(starting.result())


async def _stop(process: asyncio.subprocess.Process) -> None:
    """Kill `git` with what it started and wait for its end, through another cancellation
    too: what the caller does next (deleting a quarantine) never meets a `git` still alive.
    Its standard error is read to its end, which the kill brings: a full pipe whose reading
    is paused would otherwise hold the wait open after `git` has ended."""
    kill_with_children(process)
    with contextlib.suppress(Exception):
        await finish_despite_cancellation(process.communicate())
