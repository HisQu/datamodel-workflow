"""Pairing connectors by device authorization, and the user's connectors
(connector-protocol.md, Pairing; ADR-0009).

Starting and polling are the connector's and need no session: the device code is the
poller's proof. Looking up, approving and denying need the browser session (and its CSRF
token); listing and revoking too. A pairing ticket (F122) is made with the session; looking
one up is the connector app's, the ticket its proof. No `from __future__ import annotations`:
FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import APIRouter, Depends, Path, Query, Request

from dmw.accounts import (
    DeviceDescription,
    DevicePublicKey,
    PairingTicketId,
    SecretToken,
    UserCode,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
    CurrentSession,
    client_address,
)
from dmw.api.routes.connectors.bodies import (
    CapabilitiesRefreshRequestBody,
    ConnectorAgentSignInBody,
    ConnectorAgentSignOutBody,
    ConnectorAgentSignOutRequestBody,
    ConnectorBody,
    ConnectorListItemBody,
    ConnectorPageOpenBody,
    ConnectorPageOpenRequestBody,
    ConnectorServerAddressBody,
    ConnectorTestedProgramBody,
    ConnectorUpdateBody,
    ConnectorUpdateRequestBody,
    DeviceAuthorizationBody,
    DeviceAuthorizationRequestBody,
    DeviceAuthorizationStartedBody,
    DevicePollBody,
    DevicePollRequestBody,
    PairingTicketBody,
    PairingTicketHolderBody,
    PairingTicketIssuedBody,
    PairingTicketLookUpRequestBody,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId
from dmw.threads import AgentSignOutRequest, LocalName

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
        404: problem_response_documentation(
            "`resource_not_found`: the pairing ticket is used, superseded or expired; nothing "
            "was started."
        ),
        409: problem_response_documentation(
            "`connector_limit_reached`: the ticket's account has its most connectors."
        ),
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
        ),
        None if body.pairing_ticket is None else SecretToken(body.pairing_ticket),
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
    user_code: str, accounts: Accounts, session: CurrentSession
) -> ConnectorBody:
    signed_in = session.authenticated
    connector = await accounts.connector_pairing.approve(
        signed_in.principal, UserCode.parse(user_code), session=signed_in.session.id
    )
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


@connectors_router.post(
    "/pairing-tickets",
    summary='Make a pairing ticket for this browser\'s "Connect this PC" link',
    description=(
        "The connector app on the PC that opens the link shows the server and this account; "
        "once the person connects there, the connector's authorization starts approved "
        "(F122). One use, as long as a device authorization lives and this session counts; a "
        "newer one ends it."
    ),
    status_code=HTTPStatus.CREATED,
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        500: problem_response_documentation(
            "`configuration_invalid`: threads.connector_hub.public_origin is not set."
        ),
    },
)
async def issue_pairing_ticket(
    accounts: Accounts, session: CurrentSession
) -> PairingTicketIssuedBody:
    issued = await accounts.connector_pairing.issue_ticket(session.authenticated)
    ticket = issued.ticket
    return PairingTicketIssuedBody(
        ticket=issued.secret.value,
        ticket_id=str(ticket.id),
        expires_in=int((ticket.expires_at - ticket.issued_at).total_seconds()),
    )


@connectors_router.post(
    "/pairing-tickets/look-up",
    dependencies=[Depends(admit_device_pairing)],
    summary="The account a pairing ticket pairs with, to show on the PC before connecting",
    responses={
        404: problem_response_documentation(
            "`resource_not_found`: used, superseded, expired, or never made."
        )
    },
)
async def look_up_pairing_ticket(
    body: PairingTicketLookUpRequestBody, accounts: Accounts
) -> PairingTicketHolderBody:
    holder = await accounts.connector_pairing.look_up_ticket(SecretToken(body.ticket))
    return PairingTicketHolderBody(
        email=holder.user.email.normalised,
        expires_in=max(0, int((holder.expires_at - accounts.clock.now()).total_seconds())),
    )


@connectors_router.get(
    "/pairing-tickets/{ticket_id}",
    summary="Your pairing ticket: whether a PC paired with it, and which",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no ticket of yours."),
    },
)
async def read_pairing_ticket(
    ticket_id: str, accounts: Accounts, principal: CurrentPrincipal
) -> PairingTicketBody:
    ticket = await accounts.connector_pairing.own_ticket(
        principal, PairingTicketId.parse(ticket_id)
    )
    return PairingTicketBody.of(ticket, accounts.clock.now())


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


@connectors_router.post(
    "/{connector_id}/update",
    summary="Ask your connected connector's tray to install the newer connector release",
    description=(
        "The connector passes it to its tray (F159), which asks this server's release channel, "
        "checks the newer release's signature against the key it was built with, and installs "
        "it once the connector's turns ended. The server chooses neither the release nor the "
        "moment. A connector without a tray answers `update_needed`: its installer is the way."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no connector of yours."),
        409: problem_response_documentation("`connector_offline`: it is not connected now."),
    },
)
async def install_connector_update(
    connector_id: str, request: Request, accounts: Accounts, principal: CurrentPrincipal
) -> ConnectorUpdateBody:
    connector = await accounts.connector_pairing.owned(principal, ConnectorId.parse(connector_id))
    hub = application_resources(request).threads.connector_hub
    return ConnectorUpdateBody(outcome=await hub.ask_to_install_update(connector.id))


@connectors_router.post(
    "/{connector_id}/agents/{agent_id}/sign-in",
    summary="Ask your connected connector to start an agent's own sign-in on its PC",
    description=(
        "The connector starts the agent's own login, which opens in its PC's browser, and "
        "answers whether it started (F122). Only the person there completes it; no "
        "credential reaches the server."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no connector of yours."),
        409: problem_response_documentation("`connector_offline`: it is not connected now."),
        422: problem_response_documentation("`invalid_value`: not an agent ID."),
    },
)
async def start_connector_agent_sign_in(
    connector_id: str,
    agent_id: Annotated[LocalName, Path(description="The agent, as the connector names it.")],
    request: Request,
    accounts: Accounts,
    principal: CurrentPrincipal,
) -> ConnectorAgentSignInBody:
    connector = await accounts.connector_pairing.owned(principal, ConnectorId.parse(connector_id))
    hub = application_resources(request).threads.connector_hub
    return ConnectorAgentSignInBody(outcome=await hub.start_agent_sign_in(connector.id, agent_id))


@connectors_router.post(
    "/{connector_id}/agents/{agent_id}/sign-out",
    summary="Ask your connected connector to sign an agent out on its PC, or change its account",
    description=(
        "The agent signs itself out of the login its DMW turns use on that PC; for "
        "`change_account`, its own login then opens in that PC's browser, as a sign-in does. "
        "The answer says whether it started. No credential or account reaches the server."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no connector of yours."),
        409: problem_response_documentation("`connector_offline`: it is not connected now."),
        422: problem_response_documentation("`invalid_value`: not an agent ID."),
    },
)
async def start_connector_agent_sign_out(  # noqa: PLR0913, PLR0917 - path, body and dependencies
    connector_id: str,
    agent_id: Annotated[LocalName, Path(description="The agent, as the connector names it.")],
    body: ConnectorAgentSignOutRequestBody,
    request: Request,
    accounts: Accounts,
    principal: CurrentPrincipal,
) -> ConnectorAgentSignOutBody:
    connector = await accounts.connector_pairing.owned(principal, ConnectorId.parse(connector_id))
    hub = application_resources(request).threads.connector_hub
    sign_out = AgentSignOutRequest(agent_id=agent_id, action=body.action, own_login=body.own_login)
    return ConnectorAgentSignOutBody(outcome=await hub.start_agent_sign_out(connector.id, sign_out))


@connectors_router.post(
    "/{connector_id}/agents/{agent_id}/tested-program",
    summary="Ask your connected connector that an agent run its release's tested program",
    description=(
        "The connector switches the agent to the program its own release pins, as its page "
        "does, and fetches it if it isn't on the PC (ADR-0046 D-5). The request names only "
        "the agent; the person's own install is never changed."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no connector of yours."),
        409: problem_response_documentation("`connector_offline`: it is not connected now."),
        422: problem_response_documentation("`invalid_value`: not an agent ID."),
    },
)
async def use_connector_tested_program(
    connector_id: str,
    agent_id: Annotated[LocalName, Path(description="The agent, as the connector names it.")],
    request: Request,
    accounts: Accounts,
    principal: CurrentPrincipal,
) -> ConnectorTestedProgramBody:
    connector = await accounts.connector_pairing.owned(principal, ConnectorId.parse(connector_id))
    hub = application_resources(request).threads.connector_hub
    return ConnectorTestedProgramBody(outcome=await hub.use_tested_program(connector.id, agent_id))


@connectors_router.patch(
    "/{connector_id}",
    summary="Rename one of your PCs (F78; a null name goes back to the computer's own) or set "
    "its tool approval or the tools switched off on it",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: not one of your PCs."),
        409: problem_response_documentation("`illegal_state_transition`: the PC is revoked."),
        422: problem_response_documentation("`invalid_value`: not one line of printable text."),
    },
)
async def update_connector(
    connector_id: str,
    body: ConnectorUpdateRequestBody,
    accounts: Accounts,
    principal: CurrentPrincipal,
) -> ConnectorBody:
    pairing = accounts.connector_pairing
    target = ConnectorId.parse(connector_id)
    connector = await pairing.owned(principal, target)
    if "name" in body.model_fields_set:
        connector = await pairing.rename(principal, target, body.name)
    if body.tool_approval is not None:
        connector = await pairing.set_tool_approval(principal, target, body.tool_approval)
    if body.switched_off_tools is not None:
        tools = [tool.tool() for tool in body.switched_off_tools]
        connector = await pairing.set_switched_off_tools(principal, target, tools)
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
