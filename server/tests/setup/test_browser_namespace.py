"""The browser's network namespace (scripts/browser_namespace.py, D3), which the sandbox's walks
and the visible-ids check run their browsers in: a driver run through it reaches the app at its
own 127.0.0.1 origin, the run says how its browser reached the network, and a stopped run takes
its relay's socket folder with it."""

from __future__ import annotations

import importlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Final, override

import pytest

if TYPE_CHECKING:
    from types import ModuleType

browser_namespace: ModuleType = importlib.import_module("browser_namespace")
PAGE: Final = b"A fictional page"
SAID: Final = "The browser's network: "
# A run in a process of its own, its relay's folder in `short`, its driver waiting until a signal
# stops it, so only the test's SIGTERM ends it (Sol r5).
STOPPED_RUN: Final = (
    "import sys; sys.path.insert(0, sys.argv[1]); import browser_namespace; "
    "browser_namespace.SHORT_FOLDER = sys.argv[2]; "
    "sys.exit(browser_namespace.main("
    "['run', '--port', '8080', '--', sys.executable, '-c', 'import signal; signal.pause()']))"
)
STOP_SECONDS: Final = 30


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
    assert f"{SAID}its own namespace." in said or f"{SAID}the host's (no namespace: " in said, said


# Spec: Sol r1 on the visible-ids namespace (R2, 1 Nov 2026): a gate stopped while its check runs
# sends SIGTERM to the check's process group, and the run unwinds, so its relay's socket folder
# doesn't stay behind. The run is a process of its own, stopped once it has said it runs, so the
# signal never reaches pytest (Sol r3 and r4).
def test_a_stopped_run_leaves_no_relay_folder() -> None:
    if sys.platform == "win32":
        pytest.skip("Windows has no process-group SIGTERM")
    else:  # mypy checks each platform's branch only where it runs (os.killpg)
        # Its folder in one of the test's own, as short as the module's: a socket path holds at
        # most 107 bytes, which pytest's tmp_path on a fleet host outgrows.
        short = Path(tempfile.mkdtemp(prefix="dmw-nst-", dir=browser_namespace.SHORT_FOLDER))
        scripts = str(browser_namespace.THIS_SCRIPT.parent)
        try:
            # The context closes the child's stderr and waits for it, also when the test fails.
            with subprocess.Popen(  # noqa: S603 - this test's own command
                [sys.executable, "-c", STOPPED_RUN, scripts, str(short)],
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            ) as run:
                try:
                    assert run.stderr is not None
                    said = run.stderr.readline()
                    if run.poll() is None:
                        os.killpg(run.pid, signal.SIGTERM)
                    code = run.wait(timeout=STOP_SECONDS)
                    left = sorted(entry.name for entry in short.iterdir())
                finally:
                    if run.poll() is None:
                        os.killpg(run.pid, signal.SIGKILL)
        finally:
            shutil.rmtree(short, ignore_errors=True)

        assert said.startswith(SAID), said
        assert (code, left) == (128 + signal.SIGTERM, [])
