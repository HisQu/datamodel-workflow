"""Server keys, their budgets and use, and who has a server host, for account
administrators (ADR-0023, MA-C4, built provisionally, awaiting acceptance). Who may use the
keys is each project's rule `server_key_groups`, set in its settings.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import uuid
from typing import Annotated, Final

from fastapi import APIRouter, Depends, Request

from dmw.accounts import Action, InstallationResource, Principal
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.server_keys.bodies import (
    KeyBudgetBody,
    ProviderSpendBody,
    ProviderSpendOverviewBody,
    ServerHostBody,
    ServerKeyBody,
    ServerKeyRequestBody,
    ServerKeysOverviewBody,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.threads import ServerKeys

server_keys_router = APIRouter(prefix="/server-keys", tags=["server keys"])

_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such key."),
    409: problem_response_documentation("`resource_already_exists` or `illegal_state_transition`."),
    502: problem_response_documentation(
        "`provider_authentication_failed` or `provider_request_failed`: the key was not stored."
    ),
    503: problem_response_documentation("`dependency_unavailable`: server keys are off."),
}


def _server_keys(request: Request) -> ServerKeys:
    server_keys = application_resources(request).server_keys
    if server_keys is None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Server keys are not set up.")
    return server_keys


Keys = Annotated[ServerKeys, Depends(_server_keys)]


async def _administrator(principal: CurrentPrincipal, accounts: Accounts) -> Principal:
    await accounts.access.require(principal, Action.MANAGE_SERVER_KEYS, InstallationResource())
    return principal


Administrator = Annotated[Principal, Depends(_administrator)]


@server_keys_router.get(
    "",
    summary="Server keys with their budgets and DMW's count of their use, and the server hosts",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_server_keys(
    _administrator: Administrator, keys: Keys, accounts: Accounts
) -> ServerKeysOverviewBody:
    await keys.ensure_storage_ready()
    hosts = await keys.list_hosts()
    names = await accounts.users.display_names([UserId(host.user_id) for host in hosts])
    return ServerKeysOverviewBody(
        available=keys.available,
        off_reason=keys.off_reason,
        keys=[ServerKeyBody.of(key) for key in await keys.list_keys()],
        hosts=[
            ServerHostBody(
                user_id=str(host.user_id),
                user_name=names.get(UserId(host.user_id)),
                connector_id=str(host.connector_id),
                online=keys.host_online(host.user_id),
                paired_at=host.paired_at,
            )
            for host in hosts
        ],
    )


@server_keys_router.post(
    "/keys",
    summary="Add a key; stored only if the provider lists models with it",
    status_code=201,
    responses=_WRITE_RESPONSES,
)
async def add_server_key(
    body: ServerKeyRequestBody, administrator: Administrator, keys: Keys
) -> ServerKeyBody:
    await keys.ensure_storage_ready()
    key = await keys.add_key(
        added_by=administrator.user_id,
        route_id=body.route_id,
        api=body.api,
        base_url=body.base_url,
        budget=body.budget(),
        api_key=body.api_key,
    )
    return ServerKeyBody.of(key)


@server_keys_router.put(
    "/keys/{key_id}/budget",
    summary="A key's calls and tokens per month",
    responses=_WRITE_RESPONSES,
)
async def change_server_key_budget(
    key_id: uuid.UUID, body: KeyBudgetBody, _administrator: Administrator, keys: Keys
) -> ServerKeyBody:
    return ServerKeyBody.of(await keys.change_budget(key_id, body.budget()))


@server_keys_router.post(
    "/keys/{key_id}/revoke",
    summary="Revoke a key: its ciphertext is deleted. Revoke it at the provider too.",
    responses=_WRITE_RESPONSES,
)
async def revoke_server_key(
    key_id: uuid.UUID, _administrator: Administrator, keys: Keys
) -> ServerKeyBody:
    return ServerKeyBody.of(await keys.revoke_key(key_id))


@server_keys_router.get(
    "/provider-spend",
    summary="The providers' own spend this month, read with the configured admin keys",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_provider_spend(
    _administrator: Administrator, keys: Keys
) -> ProviderSpendOverviewBody:
    """Monitoring only (PR-10): a provider without an admin key file is not read; a reading
    that fails says why and is never shown as zero."""
    spend = keys.provider_spend
    return ProviderSpendOverviewBody(
        configured=sorted(spend.configured),
        providers=[ProviderSpendBody.of(reading) for reading in await spend.read()],
    )


SERVER_KEYS_ROUTERS: Final = (server_keys_router,)
