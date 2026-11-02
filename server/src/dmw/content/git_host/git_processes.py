"""How the server runs `git` as a child process: what it gets from the environment, and how
it is stopped. Each `git` runs in its own process group, so stopping it at a deadline stops
what it started too (`upload-pack`, `pack-objects`)."""

from __future__ import annotations

import contextlib
import os
import signal
import sys
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import asyncio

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
OWN_PROCESS_GROUP: Final = sys.platform != "win32"
"""`start_new_session` for a `git` child: a group of its own, which `kill_with_children`
stops whole. Windows, where the server does not run in production, has none."""


def git_process_environment() -> dict[str, str]:
    """What a `git` child process of the server gets: the few variables it needs to run, and
    no system configuration."""
    environment = {name: os.environ[name] for name in _INHERITED_ENVIRONMENT if name in os.environ}
    environment["GIT_CONFIG_NOSYSTEM"] = "1"
    return environment


def kill_with_children(process: asyncio.subprocess.Process) -> None:
    """Kill `git`, started with `OWN_PROCESS_GROUP`, and what it started. The group's ID is
    `git`'s own PID, which stays taken while `git` is not reaped (`returncode` is `None`),
    so the kill cannot reach another process. On Windows only `git` itself is killed."""
    if process.returncode is not None:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        if sys.platform != "win32":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
