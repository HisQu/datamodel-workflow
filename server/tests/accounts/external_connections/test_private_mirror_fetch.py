"""A mirror fetches a private repository through libgit2's credentials callback, with an
installation token for that repository only (ADR-0035 D5, D6). Against the fake GitHub's
real Git smart HTTP; no database."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pygit2
import pytest

from dmw.accounts.external_connections import oauth
from dmw.accounts.external_connections.github import GitHubAppProvider, build_github_provider
from dmw.content.git_host.mirror import MIRROR_TRACKING_PREFIX, fetch_tracking_refs
from dmw.content.public.git_host import UpstreamLease
from dmw.kernel.config import GitHubAppSettings
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.external_connections.support import (
    APP_ID,
    CLIENT_ID,
    OTHER_PRIVATE_REPOSITORY,
    PRIVATE_REPOSITORY,
    fake_github,
    write_secret_files,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from joserfc.jwk import RSAKey

    from tests.accounts.external_connections.fake_github import FakeGitHub

TRACKED_MAIN = f"{MIRROR_TRACKING_PREFIX}main"


@pytest.fixture
def fake(tmp_path: Path, app_key: RSAKey, github_template: Path) -> Iterator[FakeGitHub]:
    yield from fake_github(tmp_path, app_key, github_template)


async def _lease_for(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey, *, minted_for: str, remote: str
) -> UpstreamLease:
    private_key, client_secret = write_secret_files(tmp_path / "secrets", app_key)
    provider = build_github_provider(
        GitHubAppSettings(
            app_id=APP_ID,
            client_id=CLIENT_ID,
            private_key_file=str(private_key),
            client_secret_file=str(client_secret),
            web_url=fake.web_url,
            api_url=fake.api_url,
            request_timeout_seconds=10,
        ),
        now=lambda: datetime.now(UTC),
    )
    assert isinstance(provider, GitHubAppProvider)
    verifier = oauth.new_code_verifier()
    redirect = "https://dmw.example.invalid/connections/github/callback"
    code, _ = fake.authorize(
        provider.authorization_url(state="s", code_verifier=verifier, redirect_uri=redirect)
    )
    tokens = (
        await provider.complete_authorization(
            code=code, code_verifier=verifier, redirect_uri=redirect
        )
    ).tokens
    repository = provider.locate(fake.remote(minted_for))
    assert repository is not None
    facts = await provider.inspect(repository, tokens.access_token)
    assert facts is not None
    access = await provider.repository_access(repository, facts.repository_id)
    return UpstreamLease(remote, access.username, access.password, grant=None)


@pytest.mark.asyncio
async def test_a_private_upstream_is_fetched_with_its_lease_and_never_without(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey
) -> None:
    mirror = pygit2.init_repository(str(tmp_path / "dmw-source.git"), bare=True)
    remote = fake.remote(PRIVATE_REPOSITORY)

    with pytest.raises(DmwError) as anonymous:
        fetch_tracking_refs(tmp_path / "dmw-source.git", remote, ("main",))
    assert anonymous.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert TRACKED_MAIN not in mirror.references

    lease = await _lease_for(tmp_path, fake, app_key, minted_for=PRIVATE_REPOSITORY, remote=remote)
    fetch_tracking_refs(tmp_path / "dmw-source.git", remote, ("main",), lease)
    assert TRACKED_MAIN in mirror.references

    token = lease.password.get_secret_value()
    # The token went to the repository's Git address only, and stayed out of the remote,
    # the repository's configuration and every recorded URL.
    carriers = fake.requests_with(token)
    assert carriers
    assert all(request.path.startswith(f"/{PRIVATE_REPOSITORY}.git/") for request in carriers)
    assert all(token not in request.path for request in fake.requests)
    assert token not in (tmp_path / "dmw-source.git" / "config").read_text(encoding="utf-8")
    assert token not in repr(lease)


@pytest.mark.asyncio
async def test_a_token_minted_for_another_repository_reads_nothing_here(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey
) -> None:
    pygit2.init_repository(str(tmp_path / "dmw-source.git"), bare=True)
    remote = fake.remote(PRIVATE_REPOSITORY)
    lease = await _lease_for(
        tmp_path, fake, app_key, minted_for=OTHER_PRIVATE_REPOSITORY, remote=remote
    )

    with pytest.raises(DmwError) as refused:
        fetch_tracking_refs(tmp_path / "dmw-source.git", remote, ("main",), lease)
    assert refused.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE


@pytest.mark.asyncio
async def test_a_lease_is_offered_for_its_own_remote_only(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey
) -> None:
    pygit2.init_repository(str(tmp_path / "dmw-source.git"), bare=True)
    lease = await _lease_for(
        tmp_path,
        fake,
        app_key,
        minted_for=PRIVATE_REPOSITORY,
        remote=fake.remote(PRIVATE_REPOSITORY),
    )
    with pytest.raises(DmwError) as refused:
        fetch_tracking_refs(
            tmp_path / "dmw-source.git", fake.remote(OTHER_PRIVATE_REPOSITORY), ("main",), lease
        )
    assert refused.value.code is ErrorCode.INTERNAL_ERROR
    assert fake.requests_with(lease.password.get_secret_value()) == []
