# ruff: noqa: T201
"""A headless browser in a network namespace of its own (D3): the sandbox's walks and the
visible-ids check run theirs so.

Chromium flushes every connection, loopback included, whenever any interface on the host gains or
loses an address or a link: another job's Docker network or container coming or going (probes on
the fleet, 31 Oct: 72 to 140 aborted loads per event). In a namespace of its own, made without
privileges (`unshare --user --map-root-user --net`), the browser sees only its own loopback, and
none of that (probe: 0 aborted loads through the same events). The browser's origin,
127.0.0.1:<web port>, is carried from the namespace to the host's loopback over a Unix socket,
which lives in the file system and so crosses namespaces: the browser's driver, its origin and
the app stay as they are. Moved from the sandbox (scripts/sandbox_runner/relay.py) so both use
one; standard library only, since the visible-ids check runs it from the server's environment:

    python scripts/browser_namespace.py run --port <web port> -- <driver argv>
"""

from __future__ import annotations

import argparse
import contextlib
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from types import FrameType

CHUNK_BYTES: Final = 65536
BACKLOG: Final = 256
# How often the accepting thread looks whether it should stop, and how long a stop waits for it.
ACCEPT_POLL_SECONDS: Final = 0.5
STOP_SECONDS: Final = 5
THIS_SCRIPT: Final = Path(__file__).resolve()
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


class NamespaceError(Exception):
    """The browser's relay could not be set up."""


def _unix_socket() -> socket.socket:
    """A Unix stream socket: only Linux makes the namespace, so only there does a relay run."""
    if sys.platform == "win32":
        message = "a browser's network namespace is Linux's"
        raise NamespaceError(message)
    else:  # noqa: RET506 - mypy checks each platform's branch only where it runs
        return socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)


def _refused() -> str | None:
    """Why this host can't make the browser's namespace, or None when it can."""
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
    """The command that runs `argv` (a browser's driver) with its browser in a namespace of its
    own, and how its browser reaches the network, for the run's record. Its 127.0.0.1:`port`
    reaches the host's through a socket in a folder of its own while the block runs, removed
    after. Where the host can't make the namespace, `argv` as it is, and the reason: the driver's
    own NETWORK CHANGED check (frontend/scripts/networkChange.mjs) then fails a page by name."""
    if (reason := _refused()) is not None:
        yield list(argv), f"the host's (no namespace: {reason})"
        return
    # A socket's path holds at most 107 bytes, which a job's own temporary folder can outgrow
    # (dmw-sandbox-step-kinds-and-1-26e9935a-d6e1's did): a short folder of its own in /tmp.
    folder = Path(tempfile.mkdtemp(prefix="dmw-relay-", dir=SHORT_FOLDER))
    # The folder goes however the block ends, a stop during the relay's setup or its own stop
    # included (Sol r2, 1 Nov 2026).
    try:
        path = folder / "s"
        listener = _unix_socket()
        try:
            listener.bind(str(path))
            listener.listen(BACKLOG)
        except OSError as error:
            listener.close()
            message = f"the browser's relay socket {path}: {error}"
            raise NamespaceError(message) from error
        host = _Relay(listener, lambda: socket.create_connection(("127.0.0.1", port)))
        inside = [
            sys.executable,
            str(THIS_SCRIPT),
            "inside",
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
    finally:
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


def _stopped(signal_number: int, _frame: FrameType | None) -> None:
    raise SystemExit(128 + signal_number)


def run(argv: Sequence[str], port: int) -> int:
    """`argv` with its browser in a namespace of its own where the host can make one; its exit
    code. How the browser reached the network goes to stderr, for the run's log. A SIGTERM (a
    stopped gate's process tree) unwinds it like an error: the driver is killed and the relay's
    socket folder removed (Sol r1, 1 Nov 2026)."""
    earlier = signal.signal(signal.SIGTERM, _stopped)
    try:
        with isolated(argv, port) as (command, network):
            print(f"The browser's network: {network}.", file=sys.stderr, flush=True)
            return subprocess.run(command, check=False).returncode  # noqa: S603 - the driver
    finally:
        signal.signal(signal.SIGTERM, earlier)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="A headless browser in a network namespace (D3).")
    commands = parser.add_subparsers(dest="command", required=True)
    host = commands.add_parser("run", help="the driver, its browser in a namespace of its own")
    # Inside the namespace: its origin carried to the host, then the driver (isolated's command).
    inside = commands.add_parser("inside", help=argparse.SUPPRESS)
    inside.add_argument("--socket", required=True)
    for each in (host, inside):
        each.add_argument("--port", type=int, required=True)
        each.add_argument("driver", nargs=argparse.REMAINDER)
    options = parser.parse_args(arguments)
    driver = options.driver[1:] if options.driver[:1] == ["--"] else options.driver
    if not driver:
        parser.error("no driver command after --")
    try:
        if options.command == "inside":
            return run_inside(options.socket, options.port, driver)
        return run(driver, options.port)
    except NamespaceError as error:
        print(f"BROWSER NAMESPACE FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
