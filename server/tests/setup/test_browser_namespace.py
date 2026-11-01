"""The browser's network namespace (scripts/browser_namespace.py, D3), which the sandbox's walks
and the visible-ids check run their browsers in: a driver run through it reaches the app at its
own 127.0.0.1 origin, the run says how its browser reached the network, and a stopped run takes
its relay's socket folder with it."""

from __future__ import annotations

import importlib
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Final, override

import pytest

if TYPE_CHECKING:
    from types import ModuleType

browser_namespace: ModuleType = importlib.import_module("browser_namespace")
PAGE: Final = b"A fictional page"
# How long the stop test waits for `run` to catch SIGTERM before it sends none.
STOP_WAIT_SECONDS: Final = 10


class _Page(BaseHTTPRequestHandler):
    served: list[str] = []  # noqa: RUF012 - the requests the app answered, read by the test

    def do_GET(self) -> None:
        self.served.append(self.path)
        self.send_response(200)
        self.send_header("Content-Length", str(len(PAGE)))
        self.end_headers()
        self.wfile.write(PAGE)

    @override
    def log_message(self, format: str, *args: object) -> None:
        return


# Spec: D3 (S7's probes and README, 31 Oct 2026; the orchestrator, 1 Nov 2026): the browser's
# origin stays 127.0.0.1:<web port> whether it runs in a namespace of its own (a Linux host that
# can make one: carried to the host over the relay) or, said so, on the host's network.
def test_a_driver_reaches_the_app_at_its_origin_and_the_run_says_how(
    capfd: pytest.CaptureFixture[str],
) -> None:
    _Page.served.clear()
    app = ThreadingHTTPServer(("127.0.0.1", 0), _Page)
    port = app.server_address[1]
    threading.Thread(target=app.serve_forever, daemon=True).start()
    fetch = (
        "import urllib.request; "
        f"assert urllib.request.urlopen('http://127.0.0.1:{port}/', timeout=10).read() == {PAGE!r}"
    )
    try:
        code = browser_namespace.main(
            ["run", "--port", str(port), "--", sys.executable, "-c", fetch]
        )
    finally:
        app.shutdown()
        app.server_close()

    assert (code, _Page.served) == (0, ["/"])
    said = capfd.readouterr().err
    assert (
        "The browser's network: its own namespace." in said
        or "The browser's network: the host's (no namespace: " in said
    ), said


# Spec: Sol r1 on the visible-ids namespace (R2, 1 Nov 2026): a gate stopped while its check runs
# sends SIGTERM, and the run unwinds, so its relay's socket folder doesn't stay behind.
@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM ends a Windows process outright")
def test_a_stopped_run_leaves_no_relay_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    # The relay's folder in one of the test's own, as short as the module's: a socket path holds
    # at most 107 bytes, which pytest's tmp_path on a fleet host outgrows.
    short = Path(tempfile.mkdtemp(prefix="dmw-nst-", dir=browser_namespace.SHORT_FOLDER))
    monkeypatch.setattr(browser_namespace, "SHORT_FOLDER", str(short))
    ended = threading.Event()
    stop = threading.Thread(target=_stop_once_run_catches_it, args=(ended,), daemon=True)
    stop.start()
    try:
        with pytest.raises(SystemExit) as stopped:
            browser_namespace.run([sys.executable, "-c", "import time; time.sleep(5)"], 8080)
        left = sorted(entry.name for entry in short.iterdir())
    finally:
        ended.set()
        stop.join()
        shutil.rmtree(short, ignore_errors=True)

    assert stopped.value.code == 128 + signal.SIGTERM
    assert left == []


def _stop_once_run_catches_it(ended: threading.Event) -> None:
    """SIGTERM to this process, as a stopped gate sends it, once `run` has put its own handler in
    place of the earlier one, so it never lands on pytest's (Sol r3); nothing if it never does."""
    earlier = signal.getsignal(signal.SIGTERM)
    deadline = time.monotonic() + STOP_WAIT_SECONDS
    while not ended.is_set() and time.monotonic() < deadline:
        if signal.getsignal(signal.SIGTERM) is not earlier:
            time.sleep(1)  # into the driver's run
            os.kill(os.getpid(), signal.SIGTERM)
            return
        time.sleep(0.05)
