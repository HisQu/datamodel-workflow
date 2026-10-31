"""The walk's browser in a network namespace of its own (D3).

Chromium flushes every connection, loopback included, whenever any interface on the host gains or
loses an address or a link: another job's Docker network or container coming or going (probes on
the fleet, 31 Oct: 72 to 140 aborted loads per event). In a namespace of its own, made without
privileges (`unshare --user --map-root-user --net`), the browser sees only its own loopback, and
none of that (probe: 0 aborted loads through the same events). The walk's origin,
127.0.0.1:<web port>, is carried from the namespace to the host's loopback over a Unix socket,
which lives in the file system and so crosses namespaces: the driver, its origin and the stack
stay as they are.
"""

from __future__ import annotations

import contextlib
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Final

from gate_runner.common import ROOT

from . import SandboxError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

CHUNK_BYTES: Final = 65536
BACKLOG: Final = 256
# How often the accepting thread looks whether it should stop, and how long a stop waits for it.
ACCEPT_POLL_SECONDS: Final = 0.5
STOP_SECONDS: Final = 5
SANDBOX_PY: Final = ROOT / "scripts" / "sandbox.py"
# Inside the namespace: loopback up, then the relay's inside half, which runs the driver.
INSIDE: Final = 'ip link set lo up && exec "$@"'
NAMESPACE: Final = ("--user", "--map-root-user", "--net")
# Where the relay's socket gets its short folder: Linux's own temporary folder.
SHORT_FOLDER: Final = "/tmp"  # noqa: S108 - a folder of its own in it, made by mkdtemp, removed after


class _Relay:
    """Each connection a listener accepts, joined to a new one `connect` opens, both ways, until
    `stop`. One side's end of input half-closes the other side only (an HTTP client may close
    its sending half and still read); a pair closes once both directions have ended, and an
    error tears it down."""

    def __init__(self, listener: socket.socket, connect: Callable[[], socket.socket]) -> None:
        self._listener = listener
        self._connect = connect
        self._stopped = threading.Event()
        self._lock = threading.Lock()
        self._open: set[socket.socket] = set()
        listener.settimeout(ACCEPT_POLL_SECONDS)
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._stopped.is_set():
            try:
                accepted, _ = self._listener.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            accepted.settimeout(None)
            try:
                other = self._connect()
            except OSError:
                accepted.close()
                continue
            self._join(accepted, other)

    def _join(self, one: socket.socket, other: socket.socket) -> None:
        with self._lock:
            self._open.update((one, other))
        directions = [2]

        def ended() -> None:
            with self._lock:
                directions[0] -= 1
                if directions[0]:
                    return
                self._open.difference_update((one, other))
            for each in (one, other):
                each.close()

        for source, target in ((one, other), (other, one)):
            threading.Thread(target=self._pipe, args=(source, target, ended), daemon=True).start()

    @staticmethod
    def _pipe(source: socket.socket, target: socket.socket, ended: Callable[[], None]) -> None:
        try:
            while data := source.recv(CHUNK_BYTES):
                target.sendall(data)
            with contextlib.suppress(OSError):
                target.shutdown(socket.SHUT_WR)
        except OSError:
            for each in (source, target):
                with contextlib.suppress(OSError):
                    each.shutdown(socket.SHUT_RDWR)
        finally:
            ended()

    def stop(self) -> None:
        """No new connections, and every open one shut down, which wakes its threads."""
        self._stopped.set()
        self._thread.join(STOP_SECONDS)
        self._listener.close()
        with self._lock:
            still_open = list(self._open)
        for each in still_open:
            with contextlib.suppress(OSError):
                each.shutdown(socket.SHUT_RDWR)


def _unix_socket() -> socket.socket:
    """A Unix stream socket: fleet hosts run walks on Linux, the only place this module runs."""
    if sys.platform == "win32":
        message = "a walk's browser namespace is Linux's"
        raise SandboxError(message)
    else:  # noqa: RET506 - mypy checks each platform's branch only where it runs
        return socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)


def _refused() -> str | None:
    """Why this host can't make the walk's namespace, or None when it can."""
    unshare, ip = shutil.which("unshare"), shutil.which("ip")
    if unshare is None or ip is None:
        return "no unshare or ip on this host"
    tried = subprocess.run(  # noqa: S603 - fixed arguments
        [unshare, *NAMESPACE, ip, "link", "set", "lo", "up"],
        capture_output=True,
        text=True,
        check=False,
    )
    return (
        None
        if tried.returncode == 0
        else (tried.stderr.strip()[:200] or f"exit {tried.returncode}")
    )


@contextlib.contextmanager
def isolated(argv: Sequence[str], port: int) -> Iterator[tuple[list[str], str]]:
    """The command that runs `argv` (the walk's driver) with its browser in a namespace of its
    own, and how its browser reaches the network, for the walk's record. Its 127.0.0.1:`port`
    reaches the host's through a socket in a folder of its own while the block runs, removed
    after. Where the host can't make the namespace, `argv` as it is, and the reason: the driver's
    NETWORK CHANGED check stays."""
    if (reason := _refused()) is not None:
        yield list(argv), f"the host's (no namespace: {reason})"
        return
    # A socket's path holds at most 107 bytes, which a job's own temporary folder can outgrow
    # (dmw-sandbox-step-kinds-and-1-26e9935a-d6e1's did): a short folder of its own in /tmp.
    folder = Path(tempfile.mkdtemp(prefix="dmw-relay-", dir=SHORT_FOLDER))
    path = folder / "s"
    listener = _unix_socket()
    try:
        listener.bind(str(path))
        listener.listen(BACKLOG)
    except OSError as error:
        listener.close()
        shutil.rmtree(folder, ignore_errors=True)
        message = f"the browser's relay socket {path}: {error}"
        raise SandboxError(message) from error
    host = _Relay(listener, lambda: socket.create_connection(("127.0.0.1", port)))
    inside = [
        sys.executable,
        str(SANDBOX_PY),
        "relay-in",
        "--socket",
        str(path),
        "--port",
        str(port),
    ]
    try:
        yield (
            ["unshare", *NAMESPACE, "sh", "-c", INSIDE, "sh", *inside, "--", *argv],
            "its own namespace",
        )
    finally:
        host.stop()
        shutil.rmtree(folder, ignore_errors=True)


def run_inside(path: str, port: int, command: Sequence[str]) -> int:
    """In the namespace: 127.0.0.1:`port` carried to the host's over the Unix socket at `path`
    while `command` runs; its exit code."""
    listener = socket.create_server(("127.0.0.1", port), backlog=BACKLOG)

    def to_host() -> socket.socket:
        other = _unix_socket()
        other.connect(path)
        return other

    inside = _Relay(listener, to_host)
    try:
        return subprocess.run(list(command), check=False).returncode  # noqa: S603 - the driver
    finally:
        inside.stop()
