"""Thread-scoped MCP tokens (ADR-0009, mcp-endpoint.md, Tokens): a token grants its scope
until it expires or its scope is revoked, and nothing else authenticates as one."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.accounts import SecretToken, TokenScope, TokenScopeFilter
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, ThreadId
from tests.accounts.support import set_up_administrator

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from tests.accounts.support import ControlledClock

LIFETIME: Final = timedelta(minutes=720)
SCOPE_KIND: Final = "thread_agent_session"

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _scope(thread_id: ThreadId) -> TokenScope:
    return TokenScope(
        kind=SCOPE_KIND,
        attributes={"thread_id": str(thread_id), "session_key": str(ThreadId.generate())},
    )


async def _rejected(accounts: AccountsModule, token: SecretToken) -> ErrorCode:
    with pytest.raises(DmwError) as refused:
        await accounts.scoped_tokens.authenticate(token)
    return refused.value.code


async def test_token_grants_its_user_project_and_scope_until_it_expires(
    connector_accounts: AccountsModule, clock: ControlledClock
) -> None:
    host = await set_up_administrator(connector_accounts)
    project_id = ProjectId.generate()
    scope = _scope(ThreadId.generate())

    issued = await connector_accounts.scoped_tokens.issue(
        user_id=host.id, project_id=project_id, scope=scope, lifetime=LIFETIME
    )
    grant = await connector_accounts.scoped_tokens.authenticate(issued.token)
    clock.advance(LIFETIME)

    assert issued.token.value.startswith("dmwm_")
    assert (grant.principal.user_id, grant.project_id, grant.scope) == (host.id, project_id, scope)
    assert await _rejected(connector_accounts, issued.token) is ErrorCode.AUTHENTICATION_REQUIRED


async def test_revoking_a_scope_ends_only_its_tokens(connector_accounts: AccountsModule) -> None:
    host = await set_up_administrator(connector_accounts)
    tokens = connector_accounts.scoped_tokens
    closed_thread, open_thread = ThreadId.generate(), ThreadId.generate()
    closing = await tokens.issue(
        user_id=host.id,
        project_id=ProjectId.generate(),
        scope=_scope(closed_thread),
        lifetime=LIFETIME,
    )
    staying = await tokens.issue(
        user_id=host.id,
        project_id=ProjectId.generate(),
        scope=_scope(open_thread),
        lifetime=LIFETIME,
    )

    revoked = await tokens.revoke(
        TokenScopeFilter(kind=SCOPE_KIND, attributes={"thread_id": str(closed_thread)})
    )

    assert revoked == 1
    assert await _rejected(connector_accounts, closing.token) is ErrorCode.AUTHENTICATION_REQUIRED
    assert (await tokens.authenticate(staying.token)).scope.attributes["thread_id"] == str(
        open_thread
    )


async def test_other_secrets_never_authenticate_as_a_scoped_token(
    connector_accounts: AccountsModule,
) -> None:
    host = await set_up_administrator(connector_accounts)
    issued = await connector_accounts.scoped_tokens.issue(
        user_id=host.id,
        project_id=ProjectId.generate(),
        scope=_scope(ThreadId.generate()),
        lifetime=LIFETIME,
    )
    same_secret_as_a_session = SecretToken("dmws_" + issued.token.value.removeprefix("dmwm_"))

    assert (
        await _rejected(connector_accounts, same_secret_as_a_session)
        is ErrorCode.AUTHENTICATION_REQUIRED
    )
    assert (
        await _rejected(connector_accounts, SecretToken("dmwm_fictional-unknown-token"))
        is ErrorCode.AUTHENTICATION_REQUIRED
    )
