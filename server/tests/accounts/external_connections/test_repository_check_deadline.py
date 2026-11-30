"""The check of a Cloud import's address answers in time, with its own cause."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts.external_connections.model import RepositoryLocator
from dmw.accounts.external_connections.service import ExternalConnectionService, ProviderSlot
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.external_connections.credentials import ConnectionCredentials
    from dmw.accounts.external_connections.provider_port import ExternalProvider
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl

pytestmark = pytest.mark.asyncio

REPOSITORY = RepositoryLocator(host_url="https://github.example", owner="team", name="letters")


class _UnansweringProvider:
    """A provider that never answers, as GitHub did not for two minutes on 30 Nov."""

    kind = "github"
    instance = "https://github.example"

    async def inspect(self, _repository: RepositoryLocator, _token: object) -> None:
        await asyncio.Event().wait()


class _NoConnections:
    async def connection_of(self, _instance: str, _user: object) -> None:
        return None


async def test_a_repository_check_that_takes_too_long_answers_with_its_cause() -> None:
    # Spec (live, 30 Nov): the check answers before the web container's proxy stops waiting
    # (120 s, frontend/nginx.conf), with a refusal that says it took too long and what to do,
    # not a proxy's page the app can only read as "the server does not answer".
    provider = cast("ExternalProvider", _UnansweringProvider())
    service = ExternalConnectionService(
        slots={"github": ProviderSlot("github", lambda _remote: REPOSITORY, provider, None)},
        records=cast("ExternalConnectionRecords", _NoConnections()),
        credentials=cast("ConnectionCredentials", object()),
        access=cast("AccessControl", object()),
        clock=cast("Clock", object()),
        callback_url=lambda kind: f"https://dmw.example/{kind}",
        attempt_lifetime=timedelta(minutes=10),
        repository_check_seconds=0.05,
    )

    with pytest.raises(DmwError) as raised:
        await asyncio.wait_for(
            service.check_repository(
                cast("Principal", SimpleNamespace(user_id=UserId.generate())),
                "https://github.example/team/letters",
            ),
            timeout=5,
        )

    assert raised.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    assert raised.value.details["reason"] == "timeout"
    assert raised.value.details["provider"] == "github"
