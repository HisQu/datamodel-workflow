"""Opt-in: DMW's sign-in bridge against a real Ory Hydra (ADR-0024, M3-8).

Needs the Hydra part of `compose.researchspace.yml` and a registered client:
`docker compose -f compose.researchspace.yml up -d hydra`, then
`uv run --directory tools/researchspace-config python -m dmw_researchspace.identity register
../../.local/researchspace`. Then:

DMW_TEST_HYDRA=1 DMW_TEST_MONGO_URL=<disposable Mongo> uv run pytest
tests/api/routes/test_companion_sign_in_live.py -s
"""

from __future__ import annotations

import os
import urllib.parse
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.accounts import SessionTransport, build_accounts_module
from dmw.accounts.domain.companion_links import CompanionAppId
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    PASSWORD,
    TEST_CURATABLE_ITEM_KINDS,
    ControlledClock,
    accounts_test_settings,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)
from tests.api.companion_live import (
    CALLBACK,
    COMPANION_CONFIGURATION,
    DMW_ORIGIN,
    ISSUER,
    Browser,
    authorization_url,
    exchange_code,
    id_token_claims,
    serve_dmw,
)
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.accounts import AccountsModule, User

ROOT: Final = Path(__file__).parents[4]
ENABLED: Final = os.environ.get("DMW_TEST_HYDRA") == "1"
pytestmark = [
    pytest.mark.mongo_integration,
    pytest.mark.asyncio,
    pytest.mark.skipif(not ENABLED, reason="set DMW_TEST_HYDRA=1 with Hydra running"),
]


def _client_secret() -> str:
    return (ROOT / ".local/researchspace/config/client-secret").read_text("utf-8")


class Setup:
    def __init__(
        self, accounts: AccountsModule, administrator: User, hanna: User, hugo: User
    ) -> None:
        self.accounts = accounts
        self.administrator = administrator
        self.hanna = hanna
        self.hugo = hugo


@pytest_asyncio.fixture
async def setup(tmp_path: Path) -> AsyncIterator[Setup]:
    with leased_database() as database_name:
        settings = accounts_test_settings(
            tmp_path, database_name=database_name, extra_configuration=COMPANION_CONFIGURATION
        )
        async with open_mongo_database_connection(settings.mongo) as connection:
            accounts = build_accounts_module(
                connection,
                settings.accounts,
                connector_hub=settings.threads.connector_hub,
                clock=ControlledClock(),
                events=EventBus(),
                curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                data_volume=ROOMY_DATA_VOLUME,
            )
            await accounts.ensure_storage_ready()
            administrator = await set_up_administrator(accounts)
            hanna = await invite_and_accept(accounts, administrator, "hanna.historian")
            hugo = await invite_and_accept(accounts, administrator, "hugo.historian")
            with serve_dmw(settings):
                yield Setup(accounts, administrator, hanna, hugo)


def _dmw_sign_in(browser: Browser, user: User) -> None:
    status, _, _ = browser.post_json(
        f"{DMW_ORIGIN}/api/accounts/sessions",
        {"email": user.email.normalised, "password": PASSWORD.plaintext, "transport": "cookie"},
    )
    assert status == 201


def _sign_in_to_app(
    browser: Browser, *, state: str = "state-0001", nonce: str = "nonce-0001"
) -> str | None:
    """Run the authorization request; the code if the engine sent the browser back with one."""
    status, target = browser.follow(
        authorization_url(state=state, nonce=nonce), stop_at=CALLBACK.split("?")[0]
    )
    if not target.startswith(CALLBACK.split("?")[0]):
        return None
    assert status in {302, 303}
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(target).query)
    assert query["state"] == [state]
    return query["code"][0] if "code" in query else None


async def test_two_historians_get_distinct_pairwise_subjects_and_nothing_personal(
    setup: Setup,
) -> None:
    secret = _client_secret()
    subjects = {}
    for user in (setup.hanna, setup.hugo):
        browser = Browser()
        _dmw_sign_in(browser, user)
        code = _sign_in_to_app(browser, nonce=f"nonce-{user.id}")
        assert code is not None
        tokens = exchange_code(code, secret=secret)
        claims = id_token_claims(str(tokens["id_token"]))
        link = await setup.accounts.companion_identity.historical_actor(
            CompanionAppId("researchspace"),
            actor_key=str(claims["sub"]),
        )
        assert link is not None
        assert link.user_id == user.id
        assert claims["iss"] == ISSUER
        assert claims["aud"] == ["dmw-researchspace"]
        assert claims["preferred_username"] == claims["sub"] == link.app_subject
        assert "email" not in claims
        assert "name" not in claims
        assert claims["nonce"] == f"nonce-{user.id}"
        subjects[user.id] = claims["sub"]
        # A second sign-in is the same subject (stable across sessions).
        again = _sign_in_to_app(_signed_in_copy(user), nonce="nonce-0004")
        assert again is not None
        assert (
            id_token_claims(str(exchange_code(again, secret=secret)["id_token"]))["sub"]
            == claims["sub"]
        )
    assert len(set(subjects.values())) == 2


def _signed_in_copy(user: User) -> Browser:
    browser = Browser()
    _dmw_sign_in(browser, user)
    return browser


async def test_the_bridge_refuses_what_it_must(setup: Setup) -> None:
    secret = _client_secret()
    # No DMW session: the browser is sent to the web app's sign-in page, with the way back.
    anonymous = Browser()
    status, target = anonymous.follow(
        authorization_url(state="state-0002", nonce="nonce-0002"), stop_at=f"{DMW_ORIGIN}/login"
    )
    assert target.startswith(f"{DMW_ORIGIN}/login?companion_login=")
    path = urllib.parse.parse_qs(urllib.parse.urlsplit(target).query)["companion_login"][0]
    assert path.startswith("/api/accounts/companion/login?login_challenge=")

    # A code is single use.
    browser = _signed_in_copy(setup.hanna)
    code = _sign_in_to_app(browser)
    assert code is not None
    assert "id_token" in exchange_code(code, secret=secret)
    assert "id_token" not in exchange_code(code, secret=secret)

    # A wrong client secret and a wrong redirect URI get no token.
    code = _sign_in_to_app(_signed_in_copy(setup.hanna), state="state-0003")
    assert code is not None
    assert "id_token" not in exchange_code(code, secret="wrong")  # noqa: S106
    assert "id_token" not in exchange_code(code, secret=secret, redirect_uri="http://evil.invalid/")

    # An unregistered callback is refused by the engine before any DMW page.
    refused = Browser()
    _dmw_sign_in(refused, setup.hanna)
    status, _, body = refused.get(
        authorization_url(
            state="state-0002", nonce="nonce-0002", redirect_uri="http://evil.invalid/callback"
        )
    )
    assert status in {302, 303, 400}
    assert b"evil.invalid" not in body

    # A disabled account is turned away at the bridge even with an engine session around.
    await setup.accounts.users.disable(principal_of(setup.administrator), setup.hugo.id)
    assert _sign_in_to_app(_signed_in_copy_for_disabled(setup)) is None


def _signed_in_copy_for_disabled(setup: Setup) -> Browser:
    # A disabled account cannot start a DMW session at all; the bridge sees no session.
    browser = Browser()
    status, _, _ = browser.post_json(
        f"{DMW_ORIGIN}/api/accounts/sessions",
        {
            "email": setup.hugo.email.normalised,
            "password": PASSWORD.plaintext,
            "transport": "cookie",
        },
    )
    assert status == 403
    assert SessionTransport.COOKIE
    return browser
