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
import threading
from typing import TYPE_CHECKING, Final

from gate_runner.common import ROOT

from . import SandboxError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from pathlib import Path

CHUNK_BYTES: Final = 65536
BACKLOG: Final = 256
SANDBOX_PY: Final = ROOT / "scripts" / "sandbox.py"
# Inside the namespace: loopback up, then the relay's inside half, which runs the driver.
INSIDE: Final = 'ip link set lo up && exec "$@"'
NAMESPACE: Final = ("--user", "--map-root-user", "--net")


def _pipe(source: socket.socket, target: socket.socket) -> None:
    """One direction of a relayed connection, until either side closes."""
    with contextlib.suppress(OSError):
        while data := source.recv(CHUNK_BYTES):
            target.sendall(data)
    for each in (source, target):
        with contextlib.suppress(OSError):
            each.shutdown(socket.SHUT_RDWR)


def _serve(listener: socket.socket, connect: Callable[[], socket.socket]) -> None:
    """Each connection the listener accepts, joined to a new one `connect` opens, both ways."""
    with contextlib.suppress(OSError):
        while True:
            accepted, _ = listener.accept()
            try:
                other = connect()
            except OSError:
                accepted.close()
                continue
            for source, target in ((accepted, other), (other, accepted)):
                threading.Thread(target=_pipe, args=(source, target), daemon=True).start()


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
def isolated(argv: Sequence[str], port: int, folder: Path) -> Iterator[tuple[list[str], str]]:
    """The command that runs `argv` (the walk's driver) with its browser in a namespace of its
    own, and how its browser reaches the network, for the walk's record. Its 127.0.0.1:`port`
    reaches the host's through `folder`/relay.sock while the block runs. Where the host can't make
    the namespace, `argv` as it is, and the reason: the driver's NETWORK CHANGED check stays."""
    if (reason := _refused()) is not None:
        yield list(argv), f"the host's (no namespace: {reason})"
        return
    path = folder / "relay.sock"
    listener = _unix_socket()
    listener.bind(str(path))
    listener.listen(BACKLOG)
    to_web = lambda: socket.create_connection(("127.0.0.1", port))  # noqa: E731
    threading.Thread(target=_serve, args=(listener, to_web), daemon=True).start()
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
        listener.close()


def run_inside(path: str, port: int, command: Sequence[str]) -> int:
    """In the namespace: 127.0.0.1:`port` carried to the host's over the Unix socket at `path`
    while `command` runs; its exit code."""
    listener = socket.create_server(("127.0.0.1", port), backlog=BACKLOG)

    def to_host() -> socket.socket:
        other = _unix_socket()
        other.connect(path)
        return other

    threading.Thread(target=_serve, args=(listener, to_host), daemon=True).start()
    return subprocess.run(list(command), check=False).returncode  # noqa: S603 - the walk's driver
