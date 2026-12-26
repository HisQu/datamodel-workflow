"""Spec (#360): a server that hangs, or an installation that never ends, fails an upgrade test
within its bound, saying what did not happen and after how long."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import pytest

from tests.api import previous_release
from tests.api.test_dmw_library import _load_outcome
from tests.support import unused_local_port

if TYPE_CHECKING:
    from pathlib import Path

_STAND_IN = """
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/projects":
            threading.Event().wait()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"state": "loading"}')

def main():
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
"""
"""Live, its library load never ends, and it never answers for its projects."""


def test_a_server_or_an_installation_that_hangs_fails_within_its_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    port = unused_local_port()
    package = tmp_path / "src" / "dmw"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "entry_point.py").write_text(_STAND_IN.replace("PORT", str(port)))
    monkeypatch.setattr(previous_release, "_ANSWERED_WITHIN_SECONDS", 1.0)

    asked: list[float] = []

    def asks() -> None:
        with previous_release.running(tmp_path, tmp_path, port, tmp_path / "log") as client:
            asked.append(time.monotonic())
            with pytest.raises(AssertionError, match=r"load did not end\. Waited 0\.5 s"):
                _load_outcome(client, {}, within=0.5)
            client.get("/api/projects")

    with pytest.raises(AssertionError, match=r"did not answer GET /api/projects within 1 s"):
        asks()
    assert time.monotonic() - asked[0] < 20, "it ended long after the bounds it names"
