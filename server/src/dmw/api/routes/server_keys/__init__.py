"""Server keys and key-use grants, for account administrators (ADR-0023, built
provisionally, awaiting acceptance).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import uuid
from typing import Annotated, Final

from fastapi import APIRouter, Depends, Request

from dmw.accounts import AccountState, Action, InstallationResource, Principal
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.server_keys.bodies import (
    GrantBody,
    GrantRequestBody,
    GrantTermsBody,
    ServerKeyBody,
    ServerKeyFlagsBody,
    ServerKeyRequestBody,
    ServerKeysOverviewBody,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.threads import GrantEvent, ServerKeyGrant, ServerKeys

server_keys_router = APIRouter(prefix="/server-keys", tags=["server keys"])

_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such key, grant or user."),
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


async def _grant_body(grant: ServerKeyGrant, keys: ServerKeys, accounts: Accounts) -> GrantBody:
    user = UserId(grant.user_id) if grant.user_id is not None else None
    names = await accounts.users.display_names([user]) if user is not None else {}
    return GrantBody.of(
        grant,
        user_name=names.get(user) if user is not None else None,
        online=keys.host_online(grant.grant_id),
    )


@server_keys_router.get(
    "", summary="Server keys and grants, with usage", responses=AUTHENTICATED_ROUTE_RESPONSES
)
async def read_server_keys(
    _administrator: Administrator, keys: Keys, accounts: Accounts
) -> ServerKeysOverviewBody:
    await keys.ensure_storage_ready()
    return ServerKeysOverviewBody(
        available=keys.available,
        off_reason=keys.off_reason,
        keys=[ServerKeyBody.of(key) for key in await keys.list_keys()],
        grants=[await _grant_body(grant, keys, accounts) for grant in await keys.list_grants()],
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
        trial_allowed=body.trial_allowed,
        host_pays_allowed=body.host_pays_allowed,
        api_key=body.api_key,
    )
    return ServerKeyBody.of(key)


@server_keys_router.put(
    "/keys/{key_id}",
    summary="Whether trials may use a key, and whether a Thread's host may pay for others on it",
    responses=_WRITE_RESPONSES,
)
async def change_server_key(
    key_id: uuid.UUID, body: ServerKeyFlagsBody, _administrator: Administrator, keys: Keys
) -> ServerKeyBody:
    changed = await keys.change_key(
        key_id, trial_allowed=body.trial_allowed, host_pays_allowed=body.host_pays_allowed
    )
    return ServerKeyBody.of(changed)


@server_keys_router.post(
    "/keys/{key_id}/revoke",
    summary="Revoke a key: its ciphertext is deleted. Revoke it at the provider too.",
    responses=_WRITE_RESPONSES,
)
async def revoke_server_key(
    key_id: uuid.UUID, _administrator: Administrator, keys: Keys
) -> ServerKeyBody:
    return ServerKeyBody.of(await keys.revoke_key(key_id))


@server_keys_router.post(
    "/grants",
    summary="Grant a user key use and pair their 'DMW server'; or open the pool",
    status_code=201,
    responses=_WRITE_RESPONSES,
)
async def issue_grant(
    body: GrantRequestBody, administrator: Administrator, keys: Keys, accounts: Accounts
) -> GrantBody:
    await keys.ensure_storage_ready()
    user_id = UserId.parse(body.user_id) if body.user_id is not None else None
    if user_id is not None:
        users = {user.id: user for user in await accounts.users.list_users(administrator)}
        user = users.get(user_id)
        if user is None or user.state is not AccountState.ACTIVE:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No active account has this ID.",
                details={"resource_kind": "user"},
            )
    grant = await keys.issue_grant(
        issued_by=administrator.user_id, user_id=user_id, kind=body.kind, terms=body.terms()
    )
    return await _grant_body(grant, keys, accounts)


@server_keys_router.put(
    "/grants/{grant_id}",
    summary="Change a grant's routes, budget and expiry",
    responses=_WRITE_RESPONSES,
)
async def change_grant(
    grant_id: uuid.UUID,
    body: GrantTermsBody,
    _administrator: Administrator,
    keys: Keys,
    accounts: Accounts,
) -> GrantBody:
    return await _grant_body(await keys.change_grant(grant_id, body.terms()), keys, accounts)


@server_keys_router.post(
    "/grants/{grant_id}/{event}",
    summary="Suspend, resume or revoke a grant; revoking also revokes the user's server host",
    responses=_WRITE_RESPONSES,
)
async def move_grant(
    grant_id: uuid.UUID,
    event: GrantEvent,
    administrator: Administrator,
    keys: Keys,
    accounts: Accounts,
) -> GrantBody:
    moved = await keys.move_grant(grant_id, event, actor=administrator.user_id)
    return await _grant_body(moved, keys, accounts)


SERVER_KEYS_ROUTERS: Final = (server_keys_router,)
