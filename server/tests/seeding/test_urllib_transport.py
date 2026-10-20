"""A slow import may opt into a longer wait without changing every client's default."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from dmw.seeding.api_client import HttpRequest
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.urllib_transport import UrllibTransport


def test_explicit_timeout_reaches_http_and_default_stays_unchanged() -> None:
    with patch("urllib.request.urlopen") as open_url:
        response = open_url.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b"{}"
        transport = UrllibTransport("http://example.invalid", request_timeout_seconds=600)
        assert transport.send(HttpRequest("GET", "/api/check")).status == 200
        assert open_url.call_args.kwargs["timeout"] == 600
    assert UrllibTransport("http://example.invalid").request_timeout_seconds == 120


@pytest.mark.parametrize("timeout", [0, -1])
def test_nonpositive_timeout_is_refused(timeout: int) -> None:
    with pytest.raises(SeedingFailedError, match="greater than zero"):
        UrllibTransport("http://example.invalid", request_timeout_seconds=timeout)
