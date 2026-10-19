"""A server that breaks a download off mid-file (seen with a real report on 2026-10-19) is
asked again; if it keeps doing so, the download fails cleanly and leaves no partial file.
The server is local and its PDF fictional."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, ClassVar, override

import pytest

from dmw_ar import fetch

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

FICTIONAL_PDF = b"%PDF-1.7\n% Fabelwerk AG, fictional\n%%EOF\n"


class _BreakingOffHandler(BaseHTTPRequestHandler):
    """Promises the whole PDF but sends a few bytes on its first `broken` requests."""

    broken: ClassVar[int] = 0
    served: ClassVar[int] = 0

    def do_GET(self) -> None:
        type(self).served += 1
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(FICTIONAL_PDF)))
        self.end_headers()
        if type(self).served <= type(self).broken:
            self.wfile.write(FICTIONAL_PDF[:6])
            self.close_connection = True
            return
        self.wfile.write(FICTIONAL_PDF)

    @override
    def log_message(self, format: str, *args: object) -> None:
        del format, args


@pytest.fixture
def server() -> Iterator[str]:
    _BreakingOffHandler.served = 0
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _BreakingOffHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}/fabelwerk-2025.pdf"
    httpd.shutdown()
    httpd.server_close()


def test_a_download_broken_off_is_tried_again(server: str, tmp_path: Path) -> None:
    _BreakingOffHandler.broken = fetch.DOWNLOAD_ATTEMPTS - 1
    target = tmp_path / "fabelwerk-2025-de.pdf"

    fetch._download(server, target)  # noqa: SLF001 - the download itself, without a source list

    assert target.read_bytes() == FICTIONAL_PDF
    assert _BreakingOffHandler.served == fetch.DOWNLOAD_ATTEMPTS
    assert list(tmp_path.iterdir()) == [target]


def test_a_download_that_keeps_breaking_off_fails_and_leaves_nothing(
    server: str, tmp_path: Path
) -> None:
    _BreakingOffHandler.broken = fetch.DOWNLOAD_ATTEMPTS
    target = tmp_path / "fabelwerk-2025-de.pdf"

    with pytest.raises(fetch.FetchError, match="after 3 attempt"):
        fetch._download(server, target)  # noqa: SLF001

    assert list(tmp_path.iterdir()) == []
