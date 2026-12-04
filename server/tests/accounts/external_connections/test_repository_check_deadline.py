"""The check of a Cloud import's address answers in time, with its own cause."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts.external_connections.model import ExternalConnectionState, RepositoryLocator
from dmw.accounts.external_connections.service import ExternalConnectionService, ProviderSlot
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.kernel.provider_http import provider_timed_out

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.external_connections.credentials import ConnectionCredentials
    from dmw.accounts.external_connections.provider_port import ExternalProvider
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl

pytestmark = pytest.mark.asyncio

REPOSITORY = RepositoryLocator(host_url="https://github.example", owner="team", name="letters")


class _Provider:
    """A provider that answers only once `answered` is set."""

    kind = "github"
    instance = "https://github.example"

    def __init__(self, answered: asyncio.Event) -> None:
        self._answered = answered

    async def inspect(self, _repository: RepositoryLocator, _token: object) -> None:
        await self._answered.wait()


class _Records:
    def __init__(self, *, connected: bool) -> None:
        self._connected = connected

    async def connection_of(self, _instance: str, _user: object) -> object:
        if not self._connected:
            return None
        return SimpleNamespace(
            connection=SimpleNamespace(id="c", state=ExternalConnectionState.ACTIVE)
        )


class _BusyCredentials:
    """`use` as the real one runs it: to its end even if cancelled, under the connection's lock."""

    def __init__(self, released: asyncio.Event) -> None:
        self._released = released

    async def use(self, *_arguments: object) -> None:
        await finish_despite_cancellation(self._released.wait())


@pytest.mark.parametrize("case", ["provider_silent", "connection_busy"])
async def test_a_repository_check_that_takes_too_long_answers_with_its_cause(case: str) -> None:
    # Spec (live, 30 Nov): the check answers before the web container's proxy stops waiting
    # (120 s, frontend/nginx.conf), with a refusal that says it took too long and what to do,
    # not a proxy's page the app can only read as "the server does not answer". It answers at
    # its deadline even while the person's connection runs work that may not stop half-way.
    released = asyncio.Event()
    provider = cast("ExternalProvider", _Provider(released))
    service = ExternalConnectionService(
        slots={"github": ProviderSlot("github", lambda _remote: REPOSITORY, provider, None)},
        records=cast("ExternalConnectionRecords", _Records(connected=case == "connection_busy")),
        credentials=cast("ConnectionCredentials", _BusyCredentials(released)),
        access=cast("AccessControl", object()),
        clock=cast("Clock", object()),
        callback_url=lambda kind: f"https://dmw.example/{kind}",
        attempt_lifetime=timedelta(minutes=10),
        repository_check_seconds=0.05,
    )

    try:
        with pytest.raises(DmwError) as raised:
            await asyncio.wait_for(
                service.check_repository(
                    cast("Principal", SimpleNamespace(user_id=UserId.generate())),
                    "https://github.example/team/letters",
                ),
                timeout=1,
            )
    finally:
        released.set()
        await asyncio.sleep(0)

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details["reason"] == "timeout"
    assert raised.value.details["provider"] == "github"


class _TimingOutProvider:
    """GitHub's own per-call timeout, as the provider HTTP boundary names it."""

    kind = "github"
    instance = "https://github.example"
    display_name = "GitHub"

    async def inspect(self, _repository: RepositoryLocator, _token: object) -> None:
        raise provider_timed_out(self.display_name, 20)


async def test_a_providers_timeout_reaches_the_person_as_one_not_as_connect() -> None:
    # Spec (live, 30 Nov): when GitHub does not answer the view without credentials in time, the
    # check cannot tell whether the repository is public, so it says GitHub took too long; it
    # never asks the person to connect GitHub for a repository it could not see.
    provider = cast("ExternalProvider", _TimingOutProvider())
    service = ExternalConnectionService(
        slots={"github": ProviderSlot("github", lambda _remote: REPOSITORY, provider, None)},
        records=cast("ExternalConnectionRecords", _Records(connected=False)),
        credentials=cast("ConnectionCredentials", object()),
        access=cast("AccessControl", object()),
        clock=cast("Clock", object()),
        callback_url=lambda kind: f"https://dmw.example/{kind}",
        attempt_lifetime=timedelta(minutes=10),
    )

    with pytest.raises(DmwError) as raised:
        await service.check_repository(
            cast("Principal", SimpleNamespace(user_id=UserId.generate())),
            "https://github.example/team/letters",
        )

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details["reason"] == "timeout"
