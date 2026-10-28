"""The client address throttling counts by cannot be named by the client (security review
M-1): the server trusts no proxy by default, compose trusts only the `web` container, and
`web` overwrites X-Forwarded-For with the address it trusts."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from dmw.kernel.config import load_settings

if TYPE_CHECKING:
    from uvicorn._types import ASGIReceiveCallable, ASGISendCallable, Scope

REPOSITORY_ROOT: Final = Path(__file__).resolve().parents[3]
COMPOSE: Final = (REPOSITORY_ROOT / "compose.yaml").read_text(encoding="utf-8")
PRODUCTION: Final = (REPOSITORY_ROOT / "compose.production.yml").read_text(encoding="utf-8")
SERVER_INSTALLATION: Final = (REPOSITORY_ROOT / "deploy" / "dmw.toml").read_text(encoding="utf-8")
NGINX: Final = (REPOSITORY_ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")
WEB_ADDRESS: Final = "172.28.71.10"


async def _client_seen(trusted: list[str], peer: str, forwarded_for: str) -> str:
    seen: list[str] = []

    async def application(
        scope: Scope, _receive: ASGIReceiveCallable, _send: ASGISendCallable
    ) -> None:
        client = scope.get("client")
        assert isinstance(client, tuple)
        seen.append(str(client[0]))

    middleware = ProxyHeadersMiddleware(application, trusted_hosts=trusted)
    scope = {
        "type": "http",
        "client": (peer, 50000),
        "headers": [(b"x-forwarded-for", forwarded_for.encode())],
    }
    await middleware(scope, None, None)  # type: ignore[arg-type]
    return seen[0]


def test_the_server_trusts_no_proxy_by_default() -> None:
    assert load_settings(local_configuration_file=None).server.trusted_proxy_addresses == ()


@pytest.mark.asyncio
async def test_without_a_trusted_proxy_a_forwarded_address_is_ignored() -> None:
    assert await _client_seen([], "127.0.0.1", "203.0.113.7") == "127.0.0.1"


@pytest.mark.asyncio
async def test_only_the_web_container_names_the_client() -> None:
    trusted = [WEB_ADDRESS]

    assert await _client_seen(trusted, WEB_ADDRESS, "203.0.113.7") == "203.0.113.7"
    assert await _client_seen(trusted, "172.28.71.20", "203.0.113.7") == "172.28.71.20"


def test_compose_trusts_the_web_containers_fixed_address_only() -> None:
    trusted = re.search(r"DMW_SERVER__TRUSTED_PROXY_ADDRESSES: '\[\"([^\"]+)\"\]'", COMPOSE)
    web = re.search(r"ipv4_address: (\S+)", COMPOSE)
    assert trusted is not None
    assert web is not None
    assert trusted[1] == web[1] == WEB_ADDRESS
    assert '"*"' not in COMPOSE
    # A server installation names the same address in its one configuration file.
    assert f'trusted_proxy_addresses = ["{WEB_ADDRESS}"]' in SERVER_INSTALLATION


def test_nginx_takes_the_client_from_the_proxies_in_front_only_and_overwrites_the_header() -> None:
    # The host's TLS proxy reaches `web` through the gateway; a server installation's Caddy
    # sits inside the network at its fixed address (compose.production.yml).
    gateway = re.search(r"gateway: (\S+)", COMPOSE)
    caddy = re.search(r"ipv4_address: (\S+)", PRODUCTION)
    assert gateway is not None
    assert caddy is not None
    assert re.findall(r"set_real_ip_from (\S+);", NGINX) == [gateway[1], caddy[1]]
    assert "real_ip_recursive on;" in NGINX
    assert "$proxy_add_x_forwarded_for" not in NGINX
    assert "limit_req_zone $binary_remote_addr" in NGINX
    assert NGINX.count("proxy_set_header X-Forwarded-For $remote_addr;") == 2
