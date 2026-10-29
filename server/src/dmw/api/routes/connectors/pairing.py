"""Pairing connectors by device authorization, and the user's connectors
(connector-protocol.md, Pairing; ADR-0009).

Starting and polling are the connector's and need no session: the device code is the
poller's proof. Looking up, approving and denying need the browser session (and its CSRF
token); listing and revoking too. No `from __future__ import annotations`: FastAPI reads
route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Depends, Query, Request

from dmw.accounts import (
    DeviceDescription,
    DevicePublicKey,
    SecretToken,
    UserCode,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
    client_address,
)
from dmw.api.routes.connectors.bodies import (
    CapabilitiesRefreshRequestBody,
    ConnectorBody,
    ConnectorListItemBody,
    ConnectorPageOpenBody,
    ConnectorPageOpenRequestBody,
    ConnectorRenameRequestBody,
    ConnectorServerAddressBody,
    DeviceAuthorizationBody,
    DeviceAuthorizationRequestBody,
    DeviceAuthorizationStartedBody,
    DevicePollBody,
    DevicePollRequestBody,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId

VERIFICATION_PATH: Final = "/connectors/pair"
"""The web app's page where a user approves a code, under the server's public origin."""

connectors_router = APIRouter(prefix="/connectors", tags=["connectors"])

_DECISION_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no pairing has this code."),
    409: problem_response_documentation(
        "`illegal_state_transition`: decided or expired already; `connector_limit_reached`."
    ),
}


async def admit_device_pairing(request: Request) -> None:
    """Bound pairing attempts on the event loop, atomically before database work (L-3)."""
    application_resources(request).accounts.pairing_throttle.admit_address(client_address(request))


@connectors_router.post(
    "/device-authorizations",
    dependencies=[Depends(admit_device_pairing)],
    summary="Start pairing a connector: get a device code to poll with and a user code",
    status_code=HTTPStatus.CREATED,
    responses={
        422: problem_response_documentation("`invalid_value`: key, label or platform."),
        500: problem_response_documentation(
            "`configuration_invalid`: threads.connector_hub.public_origin is not set."
        ),
    },
)
async def start_device_authorization(
    body: DeviceAuthorizationRequestBody, accounts: Accounts
) -> DeviceAuthorizationStartedBody:
    started = await accounts.connector_pairing.start(
        DeviceDescription(
            public_key=DevicePublicKey.parse(body.public_key),
            label=body.label,
            platform_os=body.platform.os,
            platform_arch=body.platform.arch,
            connector_version=body.connector_version,
        )
    )
    verification_uri = f"{accounts.connector_policy.server_origin}{VERIFICATION_PATH}"
    authorization = started.authorization
    return DeviceAuthorizationStartedBody(
        device_code=started.device_code.value,
        user_code=started.user_code.display,
        verification_uri=verification_uri,
        verification_uri_complete=f"{verification_uri}?user_code={started.user_code.display}",
        expires_in=int((authorization.expires_at - authorization.created_at).total_seconds()),
        interval=int(started.poll_interval.total_seconds()),
    )


@connectors_router.post(
    "/device-authorizations/poll",
    dependencies=[Depends(admit_device_pairing)],
    summary="Poll a pairing with its device code: pending, slow_down, approved, denied, expired",
    responses={404: problem_response_documentation("`resource_not_found`: unknown device code.")},
)
async def poll_device_authorization(
    body: DevicePollRequestBody, accounts: Accounts
) -> DevicePollBody:
    return DevicePollBody.of(await accounts.connector_pairing.poll(SecretToken(body.device_code)))


@connectors_router.get(
    "/device-authorizations/lookup",
    dependencies=[Depends(admit_device_pairing)],
    summary="The device behind a user code, to show before approving it",
    responses=_DECISION_RESPONSES,
)
async def look_up_device_authorization(
    user_code: Annotated[str, Query(description="XXXX-XXXX, any case.")],
    accounts: Accounts,
    _principal: CurrentPrincipal,
) -> DeviceAuthorizationBody:
    code = UserCode.parse(user_code)
    authorization = await accounts.connector_pairing.look_up(code)
    return DeviceAuthorizationBody.of(authorization, code, accounts.clock.now())


@connectors_router.post(
    "/device-authorizations/{user_code}/approve",
    dependencies=[Depends(admit_device_pairing)],
    summary="Approve a pairing you started: the connector is paired with your account",
    status_code=HTTPStatus.CREATED,
    responses=_DECISION_RESPONSES,
)
async def approve_device_authorization(
    user_code: str, accounts: Accounts, principal: CurrentPrincipal
) -> ConnectorBody:
    connector = await accounts.connector_pairing.approve(principal, UserCode.parse(user_code))
    return ConnectorBody.of(connector)


@connectors_router.post(
    "/device-authorizations/{user_code}/deny",
    dependencies=[Depends(admit_device_pairing)],
    summary="Deny a pairing",
    responses=_DECISION_RESPONSES,
)
async def deny_device_authorization(
    user_code: str, accounts: Accounts, principal: CurrentPrincipal
) -> DeviceAuthorizationBody:
    code = UserCode.parse(user_code)
    authorization = await accounts.connector_pairing.deny(principal, code)
    return DeviceAuthorizationBody.of(authorization, code, accounts.clock.now())


@connectors_router.get(
    "/server-address",
    summary="The address a connector pairs with: dmw-connector pair <origin>",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_server_address(
    accounts: Accounts, _principal: CurrentPrincipal
) -> ConnectorServerAddressBody:
    origin = accounts.connector_policy.server_origin
    return ConnectorServerAddressBody(origin=origin or None)


@connectors_router.get(
    "",
    summary="Your connectors, newest pairing first, with presence and latest report",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_connectors(
    request: Request, accounts: Accounts, principal: CurrentPrincipal
) -> list[ConnectorListItemBody]:
    threads = application_resources(request).threads
    await threads.ensure_storage_ready()
    items: list[ConnectorListItemBody] = []
    for connector in await accounts.connector_pairing.list_connectors(principal):
        status = await threads.reads.connector_status(connector.id)
        items.append(ConnectorListItemBody.listed(connector, status))
    return items


@connectors_router.post(
    "/{connector_id}/capabilities/refresh",
    status_code=HTTPStatus.ACCEPTED,
    summary="Ask your connected connector to read its models and their facts again",
    description=(
        "The connector reads each agent's model catalogue, opens one probe session without "
        "a prompt and reads the API listings again (capabilities.md, D17); its next capability "
        "report carries what it found."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no connector of yours."),
        409: problem_response_documentation("`connector_offline`: it is not connected now."),
    },
)
async def refresh_connector_capabilities(
    connector_id: str,
    body: CapabilitiesRefreshRequestBody,
    request: Request,
    accounts: Accounts,
    principal: CurrentPrincipal,
) -> None:
    connector = await accounts.connector_pairing.owned(principal, ConnectorId.parse(connector_id))
    hub = application_resources(request).threads.connector_hub
    if not await hub.push_capabilities_refresh(connector.id, body.agent_id):
        raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The connector is not connected now.")


@connectors_router.post(
    "/{connector_id}/page/open",
    summary="Ask your connected connector to open its own page on its PC",
    description=(
        "The connector opens its page in its PC's browser at `section`, signed in with a "
        "one-time link it makes itself, and answers what came of it (F85). The server never "
        "sees the link. Opening the page approves nothing."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no connector of yours."),
        409: problem_response_documentation("`connector_offline`: it is not connected now."),
    },
)
async def open_connector_page(
    connector_id: str,
    body: ConnectorPageOpenRequestBody,
    request: Request,
    accounts: Accounts,
    principal: CurrentPrincipal,
) -> ConnectorPageOpenBody:
    connector = await accounts.connector_pairing.owned(principal, ConnectorId.parse(connector_id))
    hub = application_resources(request).threads.connector_hub
    return ConnectorPageOpenBody(outcome=await hub.open_page(connector.id, body.section))


@connectors_router.patch(
    "/{connector_id}",
    summary="Rename one of your PCs (F78); a null name goes back to the computer's own",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: not one of your PCs."),
        409: problem_response_documentation("`illegal_state_transition`: the PC is revoked."),
        422: problem_response_documentation("`invalid_value`: not one line of printable text."),
    },
)
async def rename_connector(
    connector_id: str,
    body: ConnectorRenameRequestBody,
    accounts: Accounts,
    principal: CurrentPrincipal,
) -> ConnectorBody:
    connector = await accounts.connector_pairing.rename(
        principal, ConnectorId.parse(connector_id), body.name
    )
    return ConnectorBody.of(connector)


@connectors_router.delete(
    "/{connector_id}",
    summary="Revoke a connector (yours, or any as an administrator)",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`."),
        409: problem_response_documentation("`illegal_state_transition`: revoked already."),
    },
)
async def revoke_connector(
    connector_id: str, accounts: Accounts, principal: CurrentPrincipal
) -> ConnectorBody:
    connector = await accounts.connector_pairing.revoke(principal, ConnectorId.parse(connector_id))
    return ConnectorBody.of(connector)
