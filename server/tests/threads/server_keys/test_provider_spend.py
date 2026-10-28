"""The providers' own spend for the admin console, monitoring only (provider-routes.md
PR-10): read with an admin key from a file, summed for the month, never shown as zero when
a reading fails, and never echoing a key. A loopback fake answers as the providers' Admin
APIs document it (OpenAI: costs in dollars, limits in cents; Anthropic: costs in cents as
decimal strings). Every key and amount is fictional."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Final, override
from urllib.parse import parse_qs, urlsplit

import pytest

from dmw.kernel.config import ProviderSpendSettings
from dmw.kernel.json_forms import compact_json_text
from dmw.threads.server_keys.provider_spend import (
    LimitSource,
    ProviderSpendReader,
    SpendProvider,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from pydantic import JsonValue

pytestmark = pytest.mark.asyncio

NOW: Final = datetime(2026, 10, 28, 9, 30, tzinfo=UTC)
OPENAI_KEY: Final = "sk-admin-fictional-0000"
ANTHROPIC_KEY: Final = "sk-ant-admin01-fictional-0000"
OPENAI_COSTS: Final[JsonValue] = {
    "object": "page",
    "data": [
        {
            "object": "bucket",
            "start_time": 1793491200,
            "end_time": 1793577600,
            "results": [
                {
                    "object": "organization.costs.result",
                    "amount": {"value": 1.25, "currency": "usd"},
                }
            ],
        },
        {
            "object": "bucket",
            "start_time": 1793577600,
            "end_time": 1793664000,
            "results": [
                {
                    "object": "organization.costs.result",
                    "amount": {"value": 0.75, "currency": "usd"},
                }
            ],
        },
    ],
    "has_more": False,
    "next_page": None,
}
OPENAI_LIMIT: Final[JsonValue] = {
    "object": "organization.spend_limit",
    "threshold_amount": 10000,
    "currency": "USD",
    "interval": "month",
    "enforcement": {"status": "enforcing"},
}
ANTHROPIC_COSTS: Final[JsonValue] = {
    "data": [
        {
            "starting_at": "2026-10-01T00:00:00Z",
            "ending_at": "2026-10-02T00:00:00Z",
            "results": [{"amount": "123.45", "currency": "USD"}],
        },
        {"starting_at": "2026-10-02T00:00:00Z", "ending_at": "2026-10-03T00:00:00Z", "results": []},
    ],
    "has_more": False,
    "next_page": None,
}


class FakeAdminApis:
    """Both providers' admin endpoints on one loopback server, recording each request."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, dict[str, list[str]], dict[str, str]]] = []
        self.refuse = False
        fake = self

        class Handler(BaseHTTPRequestHandler):
            @override
            def log_message(self, format: str, *args: object) -> None:
                del format, args

            def do_GET(self) -> None:
                parts = urlsplit(self.path)
                sent = {name.lower(): value for name, value in self.headers.items()}
                fake.requests.append((parts.path, parse_qs(parts.query), sent))
                answers: dict[str, JsonValue] = {
                    "/v1/organization/costs": OPENAI_COSTS,
                    "/v1/organization/spend_limit": OPENAI_LIMIT,
                    "/v1/organizations/cost_report": ANTHROPIC_COSTS,
                }
                status = (
                    HTTPStatus.FORBIDDEN
                    if fake.refuse
                    else HTTPStatus.OK
                    if parts.path in answers
                    else HTTPStatus.NOT_FOUND
                )
                answer = answers.get(parts.path) if status == HTTPStatus.OK else None
                # A refusal echoes the request's headers, as a careless provider might.
                body = compact_json_text(answer or {"error": self.headers.as_string()}).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def paths(self) -> list[str]:
        return [path for path, _, _ in self.requests]


@contextmanager
def _admin_apis() -> Iterator[FakeAdminApis]:
    fake = FakeAdminApis()
    serving = threading.Thread(target=fake.server.serve_forever, daemon=True)
    serving.start()
    try:
        yield fake
    finally:
        fake.server.shutdown()
        fake.server.server_close()


def _settings(
    tmp_path: Path, url: str, *, openai: bool = True, anthropic: bool = True
) -> ProviderSpendSettings:
    files = {}
    for name, key, wanted in (
        ("openai", OPENAI_KEY, openai),
        ("anthropic", ANTHROPIC_KEY, anthropic),
    ):
        path = tmp_path / f"{name}-admin-key"
        path.write_text(f"{key}\n", encoding="utf-8")
        files[name] = str(path) if wanted else ""
    return ProviderSpendSettings(
        openai_admin_key_file=files["openai"],
        openai_project_id="",
        openai_api_url=url,
        anthropic_admin_key_file=files["anthropic"],
        anthropic_spend_limit_usd="50",
        anthropic_api_url=url,
        request_timeout_seconds=5,
        cache_seconds=300,
    )


async def test_each_providers_month_and_limit_are_read_with_its_admin_key(tmp_path: Path) -> None:
    with _admin_apis() as fake:
        reader = ProviderSpendReader(_settings(tmp_path, fake.url), now=lambda: NOW)

        openai, anthropic = await reader.read()

    assert (openai.provider, openai.month, openai.scope) == (
        SpendProvider.OPENAI,
        "2026-10",
        "organization",
    )
    assert (openai.spent_usd, openai.limit_usd, openai.limit_source) == (
        Decimal("2.00"),
        Decimal(100),
        LimitSource.PROVIDER,
    )
    # Anthropic reports cents as decimal strings; its Console limit is typed in, as stated.
    assert (anthropic.spent_usd, anthropic.limit_usd, anthropic.limit_source) == (
        Decimal("1.2345"),
        Decimal(50),
        LimitSource.STATED,
    )
    assert [openai.spend_problem, openai.limit_problem, anthropic.spend_problem] == [None] * 3
    costs = next(query for path, query, _ in fake.requests if path == "/v1/organization/costs")
    assert costs["start_time"] == [str(int(datetime(2026, 10, 1, tzinfo=UTC).timestamp()))]
    report = next(q for path, q, _ in fake.requests if path == "/v1/organizations/cost_report")
    assert report["starting_at"] == ["2026-10-01T00:00:00Z"]
    headers = {path: sent for path, _, sent in fake.requests}
    assert headers["/v1/organization/costs"]["authorization"] == f"Bearer {OPENAI_KEY}"
    assert headers["/v1/organizations/cost_report"]["x-api-key"] == ANTHROPIC_KEY


async def test_a_refused_admin_key_is_shown_as_not_read_never_as_zero(tmp_path: Path) -> None:
    """The fake echoes the request's headers in its refusal, as a careless provider might."""
    with _admin_apis() as fake:
        fake.refuse = True
        reader = ProviderSpendReader(_settings(tmp_path, fake.url), now=lambda: NOW)

        readings = await reader.read()

    for reading in readings:
        assert reading.spent_usd is None
        assert reading.spend_problem == "the admin key was refused (HTTP 403)"
        assert OPENAI_KEY not in repr(reading)
        assert ANTHROPIC_KEY not in repr(reading)
    assert readings[0].limit_usd is None
    assert readings[0].limit_problem is not None


async def test_only_providers_with_an_admin_key_are_read_and_a_reading_is_reused(
    tmp_path: Path,
) -> None:
    now = [NOW]
    with _admin_apis() as fake:
        reader = ProviderSpendReader(
            _settings(tmp_path, fake.url, anthropic=False), now=lambda: now[0]
        )
        assert reader.configured == frozenset({SpendProvider.OPENAI})

        first = await reader.read()
        now[0] = NOW + timedelta(seconds=299)
        again = await reader.read()
        now[0] = NOW + timedelta(seconds=300)
        await reader.read()

    assert [reading.provider for reading in first] == [SpendProvider.OPENAI]
    assert again is first
    assert fake.paths().count("/v1/organization/costs") == 2
    assert "/v1/organizations/cost_report" not in fake.paths()


async def test_an_unreadable_admin_key_file_says_so(tmp_path: Path) -> None:
    settings = _settings(tmp_path, "http://127.0.0.1:9", anthropic=False)
    missing = settings.model_copy(update={"openai_admin_key_file": str(tmp_path / "missing")})

    (reading,) = await ProviderSpendReader(missing, now=lambda: NOW).read()

    assert reading.spent_usd is None
    assert reading.spend_problem == "its admin key file can't be read"
