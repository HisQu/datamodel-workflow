"""The browser's network namespace (scripts/browser_namespace.py, D3), which the sandbox's walks
and the visible-ids check run their browsers in: a driver run through it reaches the app at its
own 127.0.0.1 origin, and the run says how its browser reached the network."""

from __future__ import annotations

import importlib
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from types import ModuleType

    import pytest

browser_namespace: ModuleType = importlib.import_module("browser_namespace")
PAGE: Final = b"A fictional page"


class _Page(BaseHTTPRequestHandler):
    served: list[str] = []  # noqa: RUF012 - the requests the app answered, read by the test

    def do_GET(self) -> None:
        self.served.append(self.path)
        self.send_response(200)
        self.send_header("Content-Length", str(len(PAGE)))
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002, ARG002 - its signature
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
