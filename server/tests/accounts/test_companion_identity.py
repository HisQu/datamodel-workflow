"""Sign-in for companion apps (ADR-0024): pseudonymous subjects, the login and consent
bridge against a fake engine, account state, tombstones and engine revocation. The real
Hydra round trip is the opt-in test in `tests/api/routes/test_companion_sign_in_live.py`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.accounts import AuthenticatedSession, SessionTransport, build_accounts_module
from dmw.accounts.domain.companion_links import CompanionAppId, CompanionLinkState
from dmw.accounts.ports import EngineConsentRequest, EngineLoginRequest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    accounts_test_settings,
    invite_and_accept,
    log_in,
    principal_of,
    set_up_administrator,
)
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Mapping
    from pathlib import Path

    from dmw.accounts import AccountsModule, User
    from tests.accounts.support import ControlledClock

ISSUER: Final = "https://auth.example.invalid"
CLIENT_ID: Final = "fictional-researchspace"
RESEARCHSPACE: Final = CompanionAppId("researchspace")
OTHER_APP: Final = CompanionAppId("other_app")

_CONFIGURATION: Final = f"""
[accounts.companion_identity]
engine_admin_url = "http://engine.invalid"
issuer = "{ISSUER}"

[[accounts.companion_identity.apps]]
app_id = "researchspace"
client_id = "{CLIENT_ID}"
scopes = ["openid", "profile"]
roles = ["dmw-editor"]
service_token_sha256 = "c85524cb98bce24bc79f93d3a88a6b02f9fb2a7157895b0586d1592ddca98a97"

[[accounts.companion_identity.apps]]
app_id = "other_app"
client_id = "fictional-other"
scopes = ["openid"]
roles = []
service_token_sha256 = ""
"""

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


class FakeEngine:
    """Remembers what the bridge told it; every challenge is for the client in `client_id`."""

    def __init__(self) -> None:
        self.client_id = CLIENT_ID
        self.scopes = ("openid", "profile", "email")
        self.subject = ""
        self.accepted_logins: list[str] = []
        self.rejected: list[str] = []
        self.accepted_consents: list[
            tuple[tuple[str, ...], Mapping[str, object], Mapping[str, object]]
        ] = []
        self.logouts: list[str] = []
        self.revoked: list[str] = []
        self.revocation_fails = False

    async def login_request(self, challenge: str) -> EngineLoginRequest:
        return EngineLoginRequest(challenge, self.client_id, self.scopes)

    async def accept_login(self, challenge: str, *, subject: str) -> str:
        self.subject = subject
        self.accepted_logins.append(subject)
        return f"accepted:{challenge}"

    async def reject_login(self, challenge: str, *, reason: str) -> str:
        self.rejected.append(reason)
        return f"rejected:{challenge}"

    async def consent_request(self, challenge: str) -> EngineConsentRequest:
        return EngineConsentRequest(challenge, self.client_id, self.subject, self.scopes)

    async def accept_consent(
        self,
        challenge: str,
        *,
        scopes: tuple[str, ...],
        id_token_claims: Mapping[str, object],
        access_token_claims: Mapping[str, object],
    ) -> str:
        self.accepted_consents.append((scopes, id_token_claims, access_token_claims))
        return f"granted:{challenge}"

    async def reject_consent(self, challenge: str, *, reason: str) -> str:
        self.rejected.append(reason)
        return f"rejected:{challenge}"

    async def accept_logout(self, challenge: str) -> str:
        self.logouts.append(challenge)
        return f"logged-out:{challenge}"

    async def revoke_subject(self, subject: str) -> None:
        if self.revocation_fails:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The sign-in engine did not answer.")
        self.revoked.append(subject)


@pytest.fixture
def engine() -> FakeEngine:
    return FakeEngine()


@pytest_asyncio.fixture
async def accounts(
    tmp_path: Path, clock: ControlledClock, engine: FakeEngine
) -> AsyncIterator[AccountsModule]:
    with leased_database() as database_name:
        settings = accounts_test_settings(
            tmp_path, database_name=database_name, extra_configuration=_CONFIGURATION
        )
        async with open_mongo_database_connection(settings.mongo) as connection:
            module = build_accounts_module(
                connection,
                settings.accounts,
                connector_hub=settings.threads.connector_hub,
                clock=clock,
                events=EventBus(),
                oidc_engine=engine,
                curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                data_volume=ROOMY_DATA_VOLUME,
            )
            await module.ensure_storage_ready()
            yield module


async def _signed_in(accounts: AccountsModule, user: User) -> AuthenticatedSession:
    return await accounts.sessions.authenticate(
        await log_in(accounts, user), SessionTransport.BEARER
    )


async def _historians(accounts: AccountsModule) -> tuple[User, User, User]:
    administrator = await set_up_administrator(accounts)
    first = await invite_and_accept(accounts, administrator, "hanna.historian")
    second = await invite_and_accept(accounts, administrator, "hugo.historian")
    return administrator, first, second


async def test_subjects_are_random_stable_distinct_per_app_and_free_of_names(
    accounts: AccountsModule,
) -> None:
    _, hanna, hugo = await _historians(accounts)
    identity = accounts.companion_identity

    first = await identity.link_for_login(RESEARCHSPACE, hanna)
    again = await identity.link_for_login(RESEARCHSPACE, hanna)
    other_app = await identity.link_for_login(OTHER_APP, hanna)
    other_user = await identity.link_for_login(RESEARCHSPACE, hugo)

    assert again == first
    assert len({first.app_subject, other_app.app_subject, other_user.app_subject}) == 3
    for personal in ("hanna", "historian", str(hanna.id), hanna.email.normalised):
        assert personal not in first.app_subject.lower()
    assert first.issuer == ISSUER
    assert first.local_actor_key == first.app_subject


async def test_the_bridge_logs_in_with_the_pseudonym_and_releases_only_it(
    accounts: AccountsModule, engine: FakeEngine
) -> None:
    _, hanna, _ = await _historians(accounts)
    login = accounts.companion_login
    assert login is not None

    redirect = await login.complete_login("login-1", await _signed_in(accounts, hanna))
    link = await accounts.companion_identity.link_for_login(RESEARCHSPACE, hanna)
    granted = await login.complete_consent("consent-1")

    assert redirect == "accepted:login-1"
    assert engine.accepted_logins == [link.app_subject]
    assert granted == "granted:consent-1"
    assert engine.accepted_consents == [
        (("openid", "profile"), {"preferred_username": link.app_subject}, {"roles": ["dmw-editor"]})
    ]


async def test_an_unregistered_client_and_an_inactive_account_get_nothing(
    accounts: AccountsModule, engine: FakeEngine
) -> None:
    administrator, hanna, _ = await _historians(accounts)
    login = accounts.companion_login
    assert login is not None

    signed_in = await _signed_in(accounts, hanna)
    engine.client_id = "not-registered"
    assert await login.complete_login("login-1", signed_in) == "rejected:login-1"
    engine.client_id = CLIENT_ID
    disabled = await accounts.users.disable(principal_of(administrator), hanna.id)
    # The session from before the disable, with the account as it is now: disabled.
    held_before = AuthenticatedSession(session=signed_in.session, user=disabled)
    assert await login.complete_login("login-2", held_before) == "rejected:login-2"
    link = await accounts.companion_identity.link_for_login(RESEARCHSPACE, hanna)  # made before
    engine.subject = link.app_subject  # an engine login accepted before the account was disabled
    assert await login.complete_consent("consent-2") == "rejected:consent-2"
    assert engine.rejected == ["unknown_client", "account_not_active", "account_not_active"]


async def test_resolving_an_actor_needs_the_exact_issuer_and_an_active_account(
    accounts: AccountsModule,
) -> None:
    administrator, hanna, _ = await _historians(accounts)
    identity = accounts.companion_identity
    link = await identity.link_for_login(RESEARCHSPACE, hanna)

    resolved = await identity.resolve_actor(RESEARCHSPACE, issuer=ISSUER, subject=link.app_subject)
    assert resolved.user.id == hanna.id
    for issuer, subject, app in (
        ("https://wrong.example.invalid", link.app_subject, RESEARCHSPACE),
        (ISSUER, "unknown-subject", RESEARCHSPACE),
        (ISSUER, link.app_subject, OTHER_APP),
    ):
        with pytest.raises(DmwError) as refused:
            await identity.resolve_actor(app, issuer=issuer, subject=subject)
        assert refused.value.code is ErrorCode.PERMISSION_DENIED

    await accounts.users.disable(principal_of(administrator), hanna.id)
    with pytest.raises(DmwError) as disabled:
        await identity.resolve_actor(RESEARCHSPACE, issuer=ISSUER, subject=link.app_subject)
    assert disabled.value.code is ErrorCode.PERMISSION_DENIED
    historical = await identity.historical_actor(RESEARCHSPACE, actor_key=link.app_subject)
    assert historical is not None
    assert historical.user_id == hanna.id


async def test_a_tombstone_ends_the_link_but_history_still_resolves(
    accounts: AccountsModule,
) -> None:
    administrator, hanna, hugo = await _historians(accounts)
    identity = accounts.companion_identity
    old = await identity.link_for_login(RESEARCHSPACE, hanna)

    with pytest.raises(DmwError) as refused:
        await identity.tombstone(principal_of(hugo), RESEARCHSPACE, hanna.id, reason="test")
    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    ended = await identity.tombstone(
        principal_of(administrator), RESEARCHSPACE, hanna.id, reason="Left the project."
    )
    assert ended.state is CompanionLinkState.TOMBSTONED
    with pytest.raises(DmwError):
        await identity.resolve_actor(RESEARCHSPACE, issuer=ISSUER, subject=old.app_subject)
    assert (await identity.historical_actor(RESEARCHSPACE, actor_key=old.app_subject)) == ended

    renewed = await identity.link_for_login(RESEARCHSPACE, hanna)
    assert renewed.app_subject != old.app_subject
    assert renewed.state is CompanionLinkState.LINKED


async def test_an_alias_links_an_older_actor_key_and_never_steals_one(
    accounts: AccountsModule,
) -> None:
    administrator, hanna, hugo = await _historians(accounts)
    identity = accounts.companion_identity
    await identity.link_for_login(RESEARCHSPACE, hanna)
    await identity.link_for_login(RESEARCHSPACE, hugo)
    admin = principal_of(administrator)

    linked = await identity.record_alias(
        admin, RESEARCHSPACE, hanna.id, actor_key="older-user-name", reason="Proved both logins."
    )
    assert linked.names_actor_key("older-user-name")
    found = await identity.historical_actor(RESEARCHSPACE, actor_key="older-user-name")
    assert found is not None
    assert found.user_id == hanna.id
    with pytest.raises(DmwError) as duplicate:
        await identity.record_alias(
            admin, RESEARCHSPACE, hugo.id, actor_key="older-user-name", reason="Same name."
        )
    assert duplicate.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS


async def test_disabling_revokes_engine_sessions_and_a_failure_is_retried(
    accounts: AccountsModule, engine: FakeEngine
) -> None:
    administrator, hanna, hugo = await _historians(accounts)
    login = accounts.companion_login
    assert login is not None

    hanna_link = await accounts.companion_identity.link_for_login(RESEARCHSPACE, hanna)
    hugo_link = await accounts.companion_identity.link_for_login(RESEARCHSPACE, hugo)
    engine.revocation_fails = True
    await accounts.users.disable(principal_of(administrator), hanna.id)
    assert engine.revoked == []
    assert await login.retry_due_revocations() == 0

    engine.revocation_fails = False
    assert await login.retry_due_revocations() == 1
    assert engine.revoked == [hanna_link.app_subject]
    assert await login.retry_due_revocations() == 0

    await accounts.users.disable(principal_of(administrator), hugo.id)
    assert engine.revoked == [hanna_link.app_subject, hugo_link.app_subject]


async def test_only_the_configured_service_token_authenticates_an_app(
    accounts: AccountsModule,
) -> None:
    identity = accounts.companion_identity

    assert (
        identity.authenticate_app(RESEARCHSPACE, "fictional-service-token").app_id == RESEARCHSPACE
    )
    for app_id, token in (
        (RESEARCHSPACE, "wrong-token"),
        (OTHER_APP, ""),  # configured without a token: it cannot submit
        (CompanionAppId("unknown_app"), "fictional-service-token"),
    ):
        with pytest.raises(DmwError) as refused:
            identity.authenticate_app(app_id, token)
        assert refused.value.code is ErrorCode.AUTHENTICATION_REQUIRED
