"""NRESE as a child of the DMW server (ADR-0049 decision 4), kept by the kernel's one owner of
child processes (`dmw.kernel.child_processes`): started on first use, restarted after a crash
with back-off, stopped when idle and with the server.

- **Loopback, a port the system picks, a token per start.** NRESE binds `127.0.0.1:0` and its
  start log names the address bound (OWL-RS `config-reference.md`, `server.bind_address`).
  Every request carries an administrator token made when this object is: never a setting,
  never logged, never in the environment of anything but this child.
- **Its whole environment is set here**, so none of the server's own variables (keys,
  connection strings) reaches NRESE. The store is in memory; check runs keep nothing.
- **Standard output is drained for the child's life.** NRESE writes its server log there; a
  pipe nobody reads would stop it. Its warnings and errors go to DMW's log, the rest is
  dropped (it may name repositories, never data).
- **Only the pinned build** (ADR-0049, version skew): a child whose build does not name the
  revision the deployment pins is ended before any use, and the start fails. The pin's one
  home is versions.toml's `[[built_image]] nrese`; the deployment that ships the binary passes
  it here.
- **No NRESE outlives the server.** NRESE does not read its standard input, so it runs under
  a POSIX `sh` wrapper that ends it when that input closes: when the owner stops it, and when
  the server dies, since the kernel closes a dead process's pipes. The owner's kill ends the
  wrapper's whole process group. NRESE has no Windows build (G-19), so there is none here.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import secrets
from collections import deque
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Final, final

from pydantic import SecretStr

from dmw.data.nrese.client import NreseClient
from dmw.kernel.child_processes import ChildProcess, ChildTiming
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.kernel.child_processes import ChildState, ChildStreams

CHILD_NAME: Final = "nrese"
WRAPPER: Final = (
    'exec 3<&0; "$0" 3<&- & nrese=$!; (cat <&3 > /dev/null; kill "$nrese") & exec 3<&-; '
    'wait "$nrese"; kill 0'
)
"""`$0` is NRESE's binary. A background job's input is /dev/null, so the wrapper's own input is
handed to `cat` as descriptor 3: `cat` ends NRESE when that input closes. When NRESE ends,
`kill 0` ends the group, `cat` included, so the wrapper exits and the owner sees it gone."""
_STARTED: Final = "nrese-server bootstrap complete"
_BOUND: Final = re.compile(r"bind_address=(\S+)")
_ANSI: Final = re.compile(r"\x1b\[[0-9;]*m")
_LOUD: Final = re.compile(r"\b(WARN|ERROR)\b")
_READY_POLL_SECONDS: Final = 0.05
_LOGGED_CHARACTERS: Final = 500
_KEPT_START_LINES: Final = 5
_logger: Final = logging.getLogger(__name__)


@final
class NreseServer:
    """One NRESE child; `client()` gives a client of the running child for one use."""

    __slots__ = (
        "_child",
        "_drain",
        "_expected_revision",
        "_response_limit_bytes",
        "_root",
        "_token",
    )

    def __init__(  # noqa: PLR0913 - the binary, its pin and how it is kept
        self,
        binary: Path,
        *,
        expected_revision: str | None,
        data_directory: Path,
        response_limit_bytes: int,
        idle_stop_seconds: float | None,
        start_deadline_seconds: float = 30,
    ) -> None:
        """`expected_revision`: the OWL-RS commit the binary must be built from; `None` only
        for a binary built without one (the gate's, from OWL-RS's image), never on a server.
        `data_directory`: a directory of this server's own; NRESE locks it while it runs."""
        if os.name != "posix":
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "NRESE has no Windows build (G-19).")
        token = secrets.token_urlsafe(32)
        self._token = SecretStr(token)
        self._response_limit_bytes = response_limit_bytes
        self._expected_revision = expected_revision
        self._root: str | None = None
        self._drain: asyncio.Task[None] | None = None
        environment = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "NO_COLOR": "1",
            "NRESE_BIND_ADDR": "127.0.0.1:0",
            "NRESE_STORE_MODE": "in-memory",
            "NRESE_DATA_DIR": str(data_directory),
            "NRESE_AUTH_MODE": "bearer-static",
            "NRESE_AUTH_ADMIN_TOKEN": token,
        }
        self._child = ChildProcess(
            ("sh", "-c", WRAPPER, str(binary)),
            name=CHILD_NAME,
            environment=environment,
            ready=self._ready,
            timing=ChildTiming(
                start_deadline_seconds=start_deadline_seconds,
                stop_grace_seconds=10,
                idle_stop_seconds=idle_stop_seconds,
            ),
        )

    @property
    def state(self) -> ChildState:
        return self._child.state

    @property
    def process_id(self) -> int | None:
        """The wrapper's process ID; NRESE is its only other process (its group)."""
        return self._child.process_id

    @asynccontextmanager
    async def client(self) -> AsyncIterator[NreseClient]:
        """A client of the running child, started first if needed; the idle stop waits
        until no use holds it. `DEPENDENCY_UNAVAILABLE` if it cannot start."""
        async with self._child.use():
            if self._root is None:
                message = "NRESE started without naming its address."
                raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, message)
            yield NreseClient(
                self._root, token=self._token, response_limit_bytes=self._response_limit_bytes
            )

    async def restart(self, reason: str) -> None:
        """For a caller that can no longer trust the child (an answer past its deadline)."""
        await self._child.restart(reason)

    async def stop(self) -> None:
        await self._child.stop()
        if self._drain is not None:
            await asyncio.gather(self._drain, return_exceptions=True)

    async def _ready(self, streams: ChildStreams) -> None:
        """The address from the start log, then the drain, then `/readyz` answering."""
        self._root = None
        said: deque[str] = deque(maxlen=_KEPT_START_LINES)
        while True:
            line = await streams.reader.readline()
            if not line:
                message = "NRESE ended before it said it serves."
                raise DmwError(
                    ErrorCode.DEPENDENCY_UNAVAILABLE, message, details={"last_lines": list(said)}
                )
            text = _ANSI.sub("", line.decode("utf-8", errors="replace"))
            said.append(text.strip()[:_LOGGED_CHARACTERS])
            if _STARTED in text and (bound := _BOUND.search(text)) is not None:
                root = f"http://{bound.group(1)}"
                break
        self._drain = asyncio.create_task(_drain(streams.reader))
        client = NreseClient(root, token=self._token, response_limit_bytes=64 * 1024)
        while True:  # bounded by the owner's start deadline
            if await asyncio.to_thread(client.ready, 1.0):
                break
            await asyncio.sleep(_READY_POLL_SECONDS)
        build = await asyncio.to_thread(client.build_id, 5.0)
        expected = self._expected_revision
        if expected is not None and build.split()[-1:] != [expected]:
            message = f"NRESE's build is {build!r}, not the pinned {expected}."
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, message)
        self._root = root


async def _drain(reader: asyncio.StreamReader) -> None:
    """Read NRESE's server log until it ends; its warnings and errors go to DMW's log."""
    while line := await reader.readline():
        text = _ANSI.sub("", line.decode("utf-8", errors="replace")).strip()
        if _LOUD.search(text):
            _logger.warning(
                "NRESE logged a warning or an error.",
                extra=log_fields(child=CHILD_NAME, line=text[:_LOGGED_CHARACTERS]),
            )
