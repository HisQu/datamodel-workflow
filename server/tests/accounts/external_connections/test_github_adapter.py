"""The GitHub App adapter against a fake GitHub (ADR-0035 D4): PKCE and one-time codes,
refresh that rotates, revocation, what anonymous and connected readers see, and
installation tokens minted for exactly one repository, read-only. No database."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest

from dmw.accounts.external_connections import oauth
from dmw.accounts.external_connections.github import GitHubAppProvider, build_github_provider
from dmw.accounts.external_connections.github.adapter import locate_repository
from dmw.accounts.external_connections.model import ProviderOff, RemoteRevocation
from dmw.accounts.external_connections.provider_port import GrantRefusedError
from dmw.kernel.config import GitHubAppSettings
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.remote_addresses import remote_identity
from tests.accounts.external_connections.fake_github import SECOND_INSTALLATION_ID, USER_LOGIN
from tests.accounts.external_connections.support import (
    APP_ID,
    CLIENT_ID,
    PRIVATE_REPOSITORY,
    PUBLIC_REPOSITORY,
    SECOND_INSTALLATION_REPOSITORY,
    UNINSTALLED_REPOSITORY,
    fake_github,
    write_secret_files,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from joserfc.jwk import RSAKey

    from dmw.accounts.external_connections.model import AuthorizedAccount
    from tests.accounts.external_connections.fake_github import FakeGitHub

REDIRECT = "https://dmw.example.invalid/connections/github/callback"


@pytest.fixture
def fake(tmp_path: Path, app_key: RSAKey, github_template: Path) -> Iterator[FakeGitHub]:
    yield from fake_github(tmp_path, app_key, github_template)


def _settings(fake: FakeGitHub, tmp_path: Path, app_key: RSAKey) -> GitHubAppSettings:
    private_key, client_secret = write_secret_files(tmp_path / "secrets", app_key)
    return GitHubAppSettings(
        app_id=APP_ID,
        client_id=CLIENT_ID,
        private_key_file=str(private_key),
        client_secret_file=str(client_secret),
        web_url=fake.web_url,
        api_url=fake.api_url,
        request_timeout_seconds=10,
    )


@pytest.fixture
def provider(fake: FakeGitHub, tmp_path: Path, app_key: RSAKey) -> GitHubAppProvider:
    built = build_github_provider(_settings(fake, tmp_path, app_key), now=lambda: datetime.now(UTC))
    assert isinstance(built, GitHubAppProvider)
    return built


async def _connect(provider: GitHubAppProvider, fake: FakeGitHub) -> AuthorizedAccount:
    verifier = oauth.new_code_verifier()
    url = provider.authorization_url(
        state="fictional-state", code_verifier=verifier, redirect_uri=REDIRECT
    )
    code, state = fake.authorize(url)
    assert state == "fictional-state"
    return await provider.complete_authorization(
        code=code, code_verifier=verifier, redirect_uri=REDIRECT
    )


@pytest.mark.asyncio
async def test_a_code_needs_its_pkce_verifier_and_works_once(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    verifier = oauth.new_code_verifier()
    url = provider.authorization_url(state="s", code_verifier=verifier, redirect_uri=REDIRECT)
    code, _ = fake.authorize(url)
    with pytest.raises(GrantRefusedError):
        await provider.complete_authorization(
            code=code, code_verifier=oauth.new_code_verifier(), redirect_uri=REDIRECT
        )
    code, _ = fake.authorize(url)
    authorized = await provider.complete_authorization(
        code=code, code_verifier=verifier, redirect_uri=REDIRECT
    )
    assert authorized.account.login == USER_LOGIN
    assert authorized.tokens.refresh_token is not None
    assert "ghu_" not in repr(authorized)
    with pytest.raises(GrantRefusedError):
        await provider.complete_authorization(
            code=code, code_verifier=verifier, redirect_uri=REDIRECT
        )


@pytest.mark.asyncio
async def test_a_refresh_rotates_both_tokens_and_the_old_pair_is_refused(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    tokens = (await _connect(provider, fake)).tokens
    refreshed = await provider.refresh(tokens)
    assert refreshed.access_token != tokens.access_token
    assert refreshed.refresh_token != tokens.refresh_token
    with pytest.raises(GrantRefusedError):
        await provider.refresh(tokens)


@pytest.mark.asyncio
async def test_a_connected_person_sees_installed_private_repositories_and_others_do_not(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    tokens = (await _connect(provider, fake)).tokens
    private = provider.locate(fake.remote(PRIVATE_REPOSITORY))
    public = provider.locate(fake.remote(PUBLIC_REPOSITORY))
    uninstalled = provider.locate(fake.remote(UNINSTALLED_REPOSITORY))
    assert private is not None
    assert public is not None
    assert uninstalled is not None

    assert await provider.inspect(private, None) is None
    seen = await provider.inspect(private, tokens.access_token)
    assert seen is not None
    assert seen.private
    assert (await provider.inspect(public, None)) is not None
    assert await provider.inspect(uninstalled, tokens.access_token) is None


@pytest.mark.asyncio
async def test_an_installation_token_reads_one_repository_and_is_released(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    tokens = (await _connect(provider, fake)).tokens
    private = provider.locate(fake.remote(PRIVATE_REPOSITORY))
    assert private is not None
    facts = await provider.inspect(private, tokens.access_token)
    assert facts is not None

    access = await provider.repository_access(private, facts.repository_id)
    assert access.username == "x-access-token"
    assert await provider.repository_access(private, facts.repository_id) == access  # cached
    minted = fake.installation_tokens()
    assert minted == [access.password.get_secret_value()]
    granted = fake._installation_tokens[minted[0]]  # noqa: SLF001 - the fake's own record
    assert granted.repository_ids == frozenset({int(facts.repository_id)})
    assert granted.permissions == {"contents": "read"}

    await provider.release_access(frozenset({facts.repository_id}))
    assert fake.revoked_installation_tokens == minted


@pytest.mark.asyncio
async def test_no_token_is_minted_where_the_app_is_not_installed(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    uninstalled = provider.locate(fake.remote(UNINSTALLED_REPOSITORY))
    assert uninstalled is not None
    with pytest.raises(DmwError) as refused:
        await provider.repository_access(uninstalled, "9002")
    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details == {
        "provider": "github",
        "name": UNINSTALLED_REPOSITORY,
        "reason": "repository_not_granted",
    }, "the one denial every import form gets (#227)"
    assert fake.installation_tokens() == []


@pytest.mark.asyncio
async def test_anonymously_a_renamed_repository_is_not_taken_for_a_hidden_one(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    # #227, Sol r1 1: Git follows the rename, so an anonymous read cannot tell; a connection
    # binds only the address the person entered.
    fake.renamed["hisqu-fictional/old-letters"] = PUBLIC_REPOSITORY
    old = provider.locate(fake.remote("hisqu-fictional/old-letters"))
    assert old is not None
    with pytest.raises(DmwError) as untold:
        await provider.inspect(old, None)
    assert untold.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    tokens = (await _connect(provider, fake)).tokens
    assert await provider.inspect(old, tokens.access_token) is None


@pytest.mark.asyncio
async def test_an_address_in_another_case_names_the_repository_github_returns(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    # The Sol re-check of d28bd24b8: GitHub's answer is compared by the one repository key
    # (`github_repository_key`), so case alone never makes it another repository.
    shouted = provider.locate(fake.remote(PUBLIC_REPOSITORY.upper()))
    assert shouted is not None

    facts = await provider.inspect(shouted, None)

    assert facts is not None
    assert facts.full_name == PUBLIC_REPOSITORY


@pytest.mark.asyncio
async def test_a_repository_of_another_organisation_is_read_through_its_own_installation(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    # #227: not only the organisation DMW's App was first installed in.
    tokens = (await _connect(provider, fake)).tokens
    elsewhere = provider.locate(fake.remote(SECOND_INSTALLATION_REPOSITORY))
    assert elsewhere is not None
    facts = await provider.inspect(elsewhere, tokens.access_token)
    assert facts is not None

    access = await provider.repository_access(elsewhere, facts.repository_id)
    assert fake.installation_tokens() == [access.password.get_secret_value()]
    assert any(
        request.path == f"/api/app/installations/{SECOND_INSTALLATION_ID}/access_tokens"
        for request in fake.requests
    )


@pytest.mark.asyncio
async def test_revoking_withdraws_the_whole_grant_at_github(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    tokens = (await _connect(provider, fake)).tokens
    assert await provider.revoke(tokens) is RemoteRevocation.REVOKED
    assert fake.revoked_grants == 1
    assert fake.user_tokens is None
    # Already gone at GitHub: what was asked for.
    assert await provider.revoke(tokens) is RemoteRevocation.REVOKED


@pytest.mark.asyncio
async def test_the_install_link_comes_from_github(
    provider: GitHubAppProvider, fake: FakeGitHub
) -> None:
    assert (
        await provider.installation_url() == f"{fake.web_url}/apps/dmw-fictional/installations/new"
    )


def test_only_plain_repository_addresses_on_the_configured_host_are_located() -> None:
    web = "https://github.com"
    located = locate_repository(web, "https://github.com/HisQu/RG_data.git")
    assert located is not None
    assert located.full_name == "HisQu/RG_data"
    assert locate_repository(web, "https://github.com/HisQu/RG_data") == located
    for other in (
        "https://user:secret@github.com/HisQu/RG_data.git",
        "https://gitlab.com/HisQu/RG_data.git",
        "http://github.com/HisQu/RG_data.git",
        "https://github.com/HisQu/RG_data/tree/main",
        "https://github.com/HisQu/RG_data.git?x=1",
        "https://github.com/HisQu",
        "https://github.com/../RG_data.git",
    ):
        assert locate_repository(web, other) is None, other


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        (
            "https://github.com/Fictional/Ontology",
            "https://github.com/fictional/ontology.git",
            True,
        ),
        (
            "https://github.com/fictional/ontology",
            "https://github.com/fictional/ontology-fork",
            False,
        ),
        ("https://github.com/fictional/ontology", "https://github.com/other/ontology", False),
    ],
)
def test_a_lease_and_a_pin_name_one_repository_by_the_same_rule(
    left: str, right: str, *, same: bool
) -> None:
    """Module A's lease and module B's pinned module agree on which GitHub repository an
    address names: a pin never follows one repository with another's credential."""
    web = "https://github.com"
    left_located, right_located = locate_repository(web, left), locate_repository(web, right)
    assert left_located is not None
    assert right_located is not None

    assert (left_located.key == right_located.key) is same
    assert (remote_identity(left) == remote_identity(right)) is same


def test_without_settings_or_readable_secrets_github_is_off(
    tmp_path: Path, app_key: RSAKey
) -> None:
    unconfigured = GitHubAppSettings(
        app_id="",
        client_id="",
        private_key_file="",
        client_secret_file="",
        web_url="https://github.com",
        api_url="https://api.github.com",
        request_timeout_seconds=10,
    )
    now = lambda: datetime.now(UTC)  # noqa: E731 - a clock for the factory
    assert build_github_provider(unconfigured, now=now) is ProviderOff.NOT_CONFIGURED
    private_key, client_secret = write_secret_files(tmp_path, app_key)
    missing = unconfigured.model_copy(
        update={
            "app_id": APP_ID,
            "client_id": CLIENT_ID,
            "private_key_file": str(tmp_path / "missing.pem"),
            "client_secret_file": str(client_secret),
        }
    )
    assert build_github_provider(missing, now=now) is ProviderOff.SECRET_UNREADABLE
    public_only = missing.model_copy(
        update={"private_key_file": str(private_key.with_name("public.pem"))}
    )
    private_key.with_name("public.pem").write_bytes(app_key.as_pem(private=False))
    assert build_github_provider(public_only, now=now) is ProviderOff.SECRET_UNREADABLE
