"""A mirror fetches a private repository with `git` as a child process, which gets an
installation token for that repository only, through its environment (ADR-0035 D5, D6).
Against the fake GitHub's real Git smart HTTP; no database."""

from __future__ import annotations

import logging
import traceback
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING

import pygit2
import pytest
from pydantic import SecretStr

from dmw.accounts.external_connections import oauth
from dmw.accounts.external_connections.github import GitHubAppProvider, build_github_provider
from dmw.content.git_host import git_processes, upstream_git
from dmw.content.git_host.git_processes import git_process_environment
from dmw.content.git_host.mirror import MIRROR_TRACKING_PREFIX
from dmw.content.git_host.mirror_jobs import failure_of
from dmw.content.git_host.quarantine import (
    admit_quarantine,
    discard_quarantine,
    new_quarantine,
    prepare_quarantine,
)
from dmw.content.git_host.upstream_git import fetch_environment
from dmw.content.public.git_host import FetchFailure, UpstreamLease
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
from tests.source_control.git_harness import TEST_FETCH_LIMITS
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    import asyncio
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path

    from joserfc.jwk import RSAKey

    from tests.accounts.external_connections.fake_github import FakeGitHub

pytestmark = pytest.mark.asyncio

TRACKED_MAIN = f"{MIRROR_TRACKING_PREFIX}main"
fetch_into = partial(upstream_git.fetch_into, volume=ROOMY_DATA_VOLUME)


@pytest.fixture
def fake(tmp_path: Path, app_key: RSAKey, github_template: Path) -> Iterator[FakeGitHub]:
    yield from fake_github(tmp_path, app_key, github_template)


@pytest.fixture
def elsewhere(tmp_path: Path, app_key: RSAKey, github_template: Path) -> Iterator[FakeGitHub]:
    """A second fake on another address, where a redirect may lead."""
    yield from fake_github(tmp_path / "elsewhere", app_key, github_template)


class _SpawnedGit:
    """Every `git` the fetch starts: its arguments and environment, then the real run."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls: list[tuple[tuple[str, ...], dict[str, str]]] = []
        real = git_processes.run_git

        async def recorded(
            git_executable: str,
            arguments: Sequence[str],
            *,
            environment: Mapping[str, str],
            given: bytes | None = None,
            stop: asyncio.Event | None = None,
        ) -> tuple[int, bytes]:
            self.calls.append(((git_executable, *arguments), dict(environment)))
            return await real(
                git_executable, arguments, environment=environment, given=given, stop=stop
            )

        monkeypatch.setattr(upstream_git, "run_git", recorded)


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


def _git_settings(environment: Mapping[str, str]) -> list[tuple[str, str]]:
    count = int(environment["GIT_CONFIG_COUNT"])
    return [
        (environment[f"GIT_CONFIG_KEY_{i}"], environment[f"GIT_CONFIG_VALUE_{i}"])
        for i in range(count)
    ]


async def test_a_private_upstream_is_fetched_with_its_lease_and_never_without(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    mirror = pygit2.init_repository(str(tmp_path / "dmw-source.git"), bare=True)
    remote = fake.remote(PRIVATE_REPOSITORY)
    spawned = _SpawnedGit(monkeypatch)

    with pytest.raises(DmwError) as anonymous:
        await fetch_into(tmp_path / "dmw-source.git", remote, ("main",), None, TEST_FETCH_LIMITS)
    assert anonymous.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert failure_of(anonymous.value) is FetchFailure.NOT_FOUND
    assert TRACKED_MAIN not in mirror.references

    lease = await _lease_for(tmp_path, fake, app_key, minted_for=PRIVATE_REPOSITORY, remote=remote)
    await fetch_into(tmp_path / "dmw-source.git", remote, ("main",), lease, TEST_FETCH_LIMITS)
    assert TRACKED_MAIN in mirror.references

    token = lease.password.get_secret_value()
    # The token went to the repository's Git address only, and stayed out of the remote,
    # the repository's configuration, every recorded URL and every argument of `git`.
    carriers = fake.requests_with(token)
    assert carriers
    assert all(request.path.startswith(f"/{PRIVATE_REPOSITORY}.git/") for request in carriers)
    assert all(token not in request.path for request in fake.requests)
    assert token not in (tmp_path / "dmw-source.git" / "config").read_text(encoding="utf-8")
    assert token not in repr(lease)
    (_, without), (command, environment) = spawned.calls
    assert all(token not in argument for argument in command)
    assert "DMW_LEASE_PASSWORD" not in without
    assert [name for name, value in environment.items() if token in value] == ["DMW_LEASE_PASSWORD"]


async def test_the_child_gets_the_clean_environment_and_one_scoped_helper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Spec: the helper list is cleared before the scoped helper; nothing prompts, traces or
    # asks another program; the child's environment is the clean one plus these entries.
    for name in ("GIT_TRACE", "GIT_TRACE_CURL", "GIT_CURL_VERBOSE", "GIT_ASKPASS", "HOME"):
        monkeypatch.setenv(name, "fictional")
    remote = "https://git.example.invalid/fictional/letters.git"
    lease = UpstreamLease(remote, "x-access-token", SecretStr("fictional-token"), grant=None)

    environment = fetch_environment(remote, lease, 30)

    settings = _git_settings(environment)
    helpers = [key for key, _ in settings if key.startswith("credential.") and "helper" in key]
    assert helpers == ["credential.helper", f"credential.{remote}.helper"]
    assert ("credential.helper", "") in settings
    assert ("credential.useHttpPath", "true") in settings
    assert {("gc.auto", "0"), ("maintenance.auto", "false")} <= set(settings)
    configuration = {"GIT_CONFIG_COUNT"} | {
        f"GIT_CONFIG_{part}_{i}" for i in range(len(settings)) for part in ("KEY", "VALUE")
    }
    assert set(environment) == set(git_process_environment()) | configuration | {
        "GIT_TERMINAL_PROMPT",
        "LC_ALL",
        "DMW_LEASE_USERNAME",
        "DMW_LEASE_PASSWORD",
    }
    assert environment["GIT_TERMINAL_PROMPT"] == "0"
    assert (environment["DMW_LEASE_USERNAME"], environment["DMW_LEASE_PASSWORD"]) == (
        "x-access-token",
        "fictional-token",
    )
    assert "fictional-token" not in str(settings)


@pytest.mark.parametrize("broken", ["line\nbreak", "carriage\rreturn", "nul\0byte"])
@pytest.mark.parametrize("field", ["username", "password"])
async def test_a_credential_with_a_line_break_or_nul_is_refused_before_git_starts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: str, field: str
) -> None:
    # Spec: such a value could add lines to the helper's answer; it is refused, unnamed.
    spawned = _SpawnedGit(monkeypatch)
    remote = "https://git.example.invalid/fictional/letters.git"
    username, password = (broken, "fictional") if field == "username" else ("fictional", broken)
    lease = UpstreamLease(remote, username, SecretStr(password), grant=None)

    with pytest.raises(DmwError) as refused:
        await fetch_into(tmp_path, remote, ("main",), lease, TEST_FETCH_LIMITS)

    assert spawned.calls == []
    assert refused.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert broken not in f"{refused.value} {refused.value.details}"


async def test_a_failed_private_fetch_logs_and_returns_neither_its_lease_nor_its_environment(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey, caplog: pytest.LogCaptureFixture
) -> None:
    pygit2.init_repository(str(tmp_path / "dmw-source.git"), bare=True)
    remote = fake.remote(PRIVATE_REPOSITORY)
    # A token for another repository: the upstream refuses the fetch.
    lease = await _lease_for(
        tmp_path, fake, app_key, minted_for=OTHER_PRIVATE_REPOSITORY, remote=remote
    )
    token = lease.password.get_secret_value()
    caplog.set_level(logging.DEBUG)

    with pytest.raises(DmwError) as failed:
        await fetch_into(tmp_path / "dmw-source.git", remote, ("main",), lease, TEST_FETCH_LIMITS)

    assert failure_of(failed.value) is FetchFailure.NOT_FOUND
    error = failed.value
    returned = "".join(traceback.format_exception(error)) + repr(error.details) + str(error)
    logged = "\n".join(
        f"{record.getMessage()} {record.__dict__!r} {record.exc_text or ''}"
        for record in caplog.records
    )
    for text in (returned, logged):
        assert token not in text
        assert "DMW_LEASE" not in text
        assert "GIT_CONFIG" not in text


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
        await fetch_into(
            tmp_path / "dmw-source.git",
            fake.remote(OTHER_PRIVATE_REPOSITORY),
            ("main",),
            lease,
            TEST_FETCH_LIMITS,
        )
    assert refused.value.code is ErrorCode.INTERNAL_ERROR
    assert fake.requests_with(lease.password.get_secret_value()) == []


async def test_a_redirect_to_another_host_is_offered_nothing(
    tmp_path: Path, fake: FakeGitHub, elsewhere: FakeGitHub, app_key: RSAKey
) -> None:
    mirror = pygit2.init_repository(str(tmp_path / "dmw-source.git"), bare=True)
    remote = fake.remote(PRIVATE_REPOSITORY)
    lease = await _lease_for(tmp_path, fake, app_key, minted_for=PRIVATE_REPOSITORY, remote=remote)
    fake.redirect_git_to = f"http://localhost:{elsewhere.port}"

    with pytest.raises(DmwError):
        await fetch_into(tmp_path / "dmw-source.git", remote, ("main",), lease, TEST_FETCH_LIMITS)

    assert any(
        request.path.startswith(f"/{PRIVATE_REPOSITORY}.git/") for request in elsewhere.requests
    )
    assert elsewhere.requests_with(lease.password.get_secret_value()) == []
    assert all(request.authorization is None for request in elsewhere.requests)
    assert TRACKED_MAIN not in mirror.references


async def test_a_quarantined_fetch_enters_the_source_only_when_admitted(
    tmp_path: Path, fake: FakeGitHub, app_key: RSAKey
) -> None:
    # ADR-0035 D5: objects of a private fetch stay apart until the grant holds at publication.
    source_directory = tmp_path / "dmw-source.git"
    source = pygit2.init_repository(str(source_directory), bare=True)
    remote = fake.remote(PRIVATE_REPOSITORY)
    lease = await _lease_for(tmp_path, fake, app_key, minted_for=PRIVATE_REPOSITORY, remote=remote)
    upstream = pygit2.Repository(str(fake.root / f"{PRIVATE_REPOSITORY}.git"))
    upstream_head = str(upstream.references["refs/heads/main"].target)

    refused = new_quarantine(source_directory)
    prepare_quarantine(source_directory, refused)
    await fetch_into(refused, remote, ("main",), lease, TEST_FETCH_LIMITS)
    discard_quarantine(refused)
    assert upstream_head not in source
    assert TRACKED_MAIN not in source.references

    admitted = new_quarantine(source_directory)
    prepare_quarantine(source_directory, admitted)
    await fetch_into(admitted, remote, ("main",), lease, TEST_FETCH_LIMITS)
    admit_quarantine(source_directory, admitted, ("main",))
    discard_quarantine(admitted)
    assert str(source.references[TRACKED_MAIN].target) == upstream_head
    assert upstream_head in source
    assert list(source_directory.glob("dmw-quarantine-*")) == []
