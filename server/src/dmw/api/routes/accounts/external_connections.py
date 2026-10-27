"""A signed-in person's own connections to outside services such as GitHub (ADR-0035,
built provisionally, awaiting acceptance). No response carries a token, a code or a
`state`'s stored form; the authorization URL is the provider's own page.

The provider sends the browser back to the web app (`/connections/<provider>/callback`),
not to the API: the session cookie is `SameSite=Strict`, so it does not come along on that
cross-site redirect. The page then posts the `state` and `code` here, signed in.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime

from fastapi import APIRouter
from pydantic import Field

from dmw.accounts import (
    ExternalConnection,
    ExternalConnectionId,
    ExternalConnectionState,
    ProviderOff,
    ProviderStatus,
    RemoteRevocation,
    RepositoryCheck,
    RepositoryCheckOutcome,
    provider_display_name,
)
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody

external_connections_router = APIRouter(
    prefix="/accounts/users/me/external-connections", tags=["external connections"]
)


class ExternalConnectionBody(ResponseBody):
    id: str
    account_login: str = Field(description="The provider's name for the connected account.")
    state: ExternalConnectionState
    connected_at: datetime
    remote_revocation: RemoteRevocation | None = Field(
        description="What the provider answered to the last disconnect; null before one."
    )

    @classmethod
    def of(cls, connection: ExternalConnection) -> "ExternalConnectionBody":
        return cls(
            id=str(connection.id),
            account_login=connection.account.login,
            state=connection.state,
            connected_at=connection.connected_at,
            remote_revocation=connection.remote_revocation,
        )


class ProviderStatusBody(ResponseBody):
    provider: str
    display_name: str
    off: ProviderOff | None = Field(description="Why connecting is not possible; null if it is.")
    connection: ExternalConnectionBody | None
    installation_url: str | None = Field(
        description="Where to install DMW's App on repositories; null if not needed or unknown."
    )

    @classmethod
    def of(cls, status: ProviderStatus) -> "ProviderStatusBody":
        return cls(
            provider=status.kind,
            display_name=provider_display_name(status.kind),
            off=status.off,
            connection=None
            if status.connection is None
            else ExternalConnectionBody.of(status.connection),
            installation_url=status.installation_url,
        )


class ConnectBody(RequestBody):
    return_to: str = Field(
        min_length=1,
        max_length=500,
        description="The web app path to come back to once the provider has answered.",
    )


class AuthorizationBody(ResponseBody):
    authorization_url: str = Field(description="Send the browser here.")


class CompletionBody(RequestBody):
    state: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=1, max_length=500)


class CompletedBody(ResponseBody):
    return_to: str


class DisconnectedBody(ResponseBody):
    remote_revocation: RemoteRevocation = Field(
        description="Stopped here in any case; whether the provider also withdrew it."
    )


class RepositoryCheckRequestBody(RequestBody):
    remote: str = Field(min_length=1, max_length=2000)


class RepositoryCheckBody(ResponseBody):
    outcome: RepositoryCheckOutcome
    provider: str | None
    provider_name: str | None = Field(description="The provider as people know it (`GitHub`).")
    connection_id: str | None = Field(
        description="The connection to import with, when the outcome is `ready`."
    )
    repository: str | None = Field(description="`owner/name` on the provider.")
    installation_url: str | None

    @classmethod
    def of(cls, check: RepositoryCheck) -> "RepositoryCheckBody":
        return cls(
            outcome=check.outcome,
            provider=check.provider_kind,
            provider_name=None
            if check.provider_kind is None
            else provider_display_name(check.provider_kind),
            connection_id=None if check.connection_id is None else str(check.connection_id),
            repository=check.repository,
            installation_url=check.installation_url,
        )


@external_connections_router.get(
    "", summary="Your connections to outside services", responses=AUTHENTICATED_ROUTE_RESPONSES
)
async def list_external_connections(
    principal: CurrentPrincipal, accounts: Accounts
) -> list[ProviderStatusBody]:
    statuses = await accounts.external_connections.service.overview(principal)
    return [ProviderStatusBody.of(status) for status in statuses]


@external_connections_router.post(
    "/{provider}/authorization",
    summary="Start connecting: where to send the browser",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def begin_connect(
    provider: str, body: ConnectBody, principal: CurrentPrincipal, accounts: Accounts
) -> AuthorizationBody:
    url = await accounts.external_connections.service.begin_connect(
        principal, provider, return_to=body.return_to
    )
    return AuthorizationBody(authorization_url=url)


@external_connections_router.post(
    "/{provider}/completion",
    summary="Finish connecting with what the provider sent back",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def complete_connect(
    provider: str, body: CompletionBody, principal: CurrentPrincipal, accounts: Accounts
) -> CompletedBody:
    return_to = await accounts.external_connections.service.complete_connect(
        principal, provider, state=body.state, code=body.code
    )
    return CompletedBody(return_to=return_to)


@external_connections_router.delete(
    "/{connection_id}",
    summary="Disconnect: stop here at once, then withdraw it at the provider",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def disconnect(
    connection_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> DisconnectedBody:
    outcome = await accounts.external_connections.service.disconnect(
        principal, ExternalConnectionId.parse(connection_id)
    )
    return DisconnectedBody(remote_revocation=outcome)


@external_connections_router.post(
    "/repository-checks",
    summary="What a Cloud import of this repository needs from you",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def check_repository(
    body: RepositoryCheckRequestBody, principal: CurrentPrincipal, accounts: Accounts
) -> RepositoryCheckBody:
    check = await accounts.external_connections.service.check_repository(principal, body.remote)
    return RepositoryCheckBody.of(check)
