"""Request and response bodies of connector pairing and connector management."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import (
    ConnectorDeviceState,
    DeviceAuthorizationState,
    DevicePollStatus,
    PairingTicketState,
    ToolApprovalMode,
)
from dmw.api.client_keys import ClientKey
from dmw.api.server_keys_ports import SERVER_HOST_PLATFORM
from dmw.threads import (
    AccountOperationState,
    AgentAccountAction,
    AgentAccountFailure,
    AgentSetupKind,
    AgentSignInStart,
    CapabilityReport,
    ConnectorStatus,
    PageOpening,
    PageSection,
    PcRequestUnanswered,
    RouteUnavailability,
    UpdateRequested,
    agent_unavailability,
    api_route_unavailability,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts import (
        ConnectorDevice,
        DeviceAuthorization,
        DeviceDescription,
        DevicePollResult,
        PairingTicket,
        UserCode,
    )
    from dmw.threads import AccountOperation


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PlatformBody(_Body):
    os: str = Field(description="As Node names it, such as win32, darwin or linux.")
    arch: str = Field(description="As Node names it, such as x64 or arm64.")


class DeviceAuthorizationRequestBody(_Body):
    public_key: str = Field(description="The device's Ed25519 public key: 32 bytes, base64url.")
    label: str = Field(description="What the user calls this PC; 1 to 80 characters.")
    platform: PlatformBody
    connector_version: str
    pairing_ticket: str | None = Field(
        default=None,
        description=(
            'dmwp_…, from the account\'s "Connect this PC" link, after the person confirmed '
            "the server and this account on the PC: the authorization starts approved (F122)."
        ),
    )


class PairingTicketIssuedBody(_Body):
    ticket: str = Field(description="dmwp_…, once: for the connector app's link only.")
    ticket_id: str = Field(description="Asks later which PC it paired.")
    expires_in: int = Field(description="Seconds until it expires.")


class PairingTicketLookUpRequestBody(_Body):
    ticket: str


class PairingTicketHolderBody(_Body):
    """The account the ticket pairs with, for the connector app to show before connecting:
    its email, which no other account can have, unlike a name."""

    email: str
    expires_in: int = Field(description="Seconds until the ticket expires.")


class PairingTicketBody(_Body):
    state: PairingTicketState
    connector_id: str | None = Field(description="Set once a connector paired with it.")

    @classmethod
    def of(cls, ticket: PairingTicket, now: datetime) -> Self:
        return cls(
            state=ticket.observed_state(now),
            connector_id=str(ticket.connector_id) if ticket.connector_id is not None else None,
        )


class DeviceAuthorizationStartedBody(_Body):
    """RFC 8628 §3.2, with DMW's token forms."""

    device_code: str = Field(description="The connector's secret for polling: dmwd_…")
    user_code: str = Field(description="What the user approves in the browser: XXXX-XXXX.")
    verification_uri: str
    verification_uri_complete: str
    expires_in: int = Field(description="Seconds until the codes expire.")
    interval: int = Field(description="Seconds to wait between polls.")


class DevicePollRequestBody(_Body):
    device_code: str


class DevicePollBody(_Body):
    status: DevicePollStatus
    connector_id: str | None = Field(description="Set once approved.")
    interval: int = Field(description="Seconds to wait before the next poll.")

    @classmethod
    def of(cls, result: DevicePollResult) -> Self:
        return cls(
            status=result.status,
            connector_id=str(result.connector_id) if result.connector_id is not None else None,
            interval=int(result.poll_interval.total_seconds()),
        )


class DeviceBody(_Body):
    """What a device says about itself; shown before approval against remote phishing."""

    label: str
    platform: PlatformBody
    connector_version: str
    key_fingerprint: str = Field(
        description="First 16 bytes of the key's SHA-256, hexadecimal in groups of four."
    )

    @classmethod
    def of(cls, device: DeviceDescription) -> Self:
        return cls(
            label=device.label,
            platform=PlatformBody(os=device.platform_os, arch=device.platform_arch),
            connector_version=device.connector_version,
            key_fingerprint=device.public_key.fingerprint,
        )


class DeviceAuthorizationBody(_Body):
    user_code: str
    state: DeviceAuthorizationState
    device: DeviceBody
    created_at: datetime
    expires_at: datetime

    @classmethod
    def of(cls, authorization: DeviceAuthorization, user_code: UserCode, now: datetime) -> Self:
        return cls(
            user_code=user_code.display,
            state=authorization.observed_state(now),
            device=DeviceBody.of(authorization.device),
            created_at=authorization.created_at,
            expires_at=authorization.expires_at,
        )


class ConnectorBody(_Body):
    connector_id: str
    user_id: str
    state: ConnectorDeviceState
    name: str = Field(
        description="The PC's name every view shows: the one its owner gave, else the "
        "computer's own (`device.label`)."
    )
    given_name: str | None = Field(description="The name its owner gave it; `null` until renamed.")
    tool_approval: ToolApprovalMode = Field(
        description="Whether new tool and SDK versions run on it without asking (`automatic`) "
        "or are asked in the web app's Run (`ask_in_app`)."
    )
    device: DeviceBody
    paired_at: datetime
    revoked_at: datetime | None

    @classmethod
    def of(cls, connector: ConnectorDevice) -> Self:
        return cls(
            connector_id=str(connector.id),
            user_id=str(connector.user_id),
            state=connector.state,
            name=connector.display_name,
            given_name=connector.given_name,
            tool_approval=connector.tool_approval,
            device=DeviceBody.of(connector.device),
            paired_at=connector.paired_at,
            revoked_at=connector.revoked_at,
        )


class RouteAvailabilityBody(_Body):
    """Whether one of the connector's agents or API-key routes can run turns now (CP-11)."""

    route_kind: Literal["agent", "api_key"]
    route_id: str
    unavailable_because: RouteUnavailability | None = Field(
        description="Why it can't, as dispatch decides it; `null` when it can."
    )


class AgentAccountOperationBody(_Body):
    """One agent account operation the server follows on a PC (`agent_account/1`; C1-I1)."""

    operation_id: str
    agent_id: str
    setup: AgentSetupKind
    action: AgentAccountAction
    state: AccountOperationState = Field(
        description="The connector's state of it (`starting`, `awaiting_person`: a person "
        "acts on that PC, `checking`; ends `succeeded`, `failed`, `cancelled`, `expired`) or "
        "why none started (`busy`, `not_available`, `unsupported`); the server's own: "
        "`requested` while the PC's answer is not in, `update_needed` for a connector without "
        "`agent_account/1`, which is sent nothing, `no_answer` when no answer or no end came."
    )
    failure: AgentAccountFailure | None = Field(
        description="Why it `failed`; `null` in every other state."
    )

    @classmethod
    def of(cls, operation: AccountOperation) -> Self:
        return cls(
            operation_id=operation.operation_id,
            agent_id=operation.request.agent_id,
            setup=operation.request.setup,
            action=operation.request.action,
            state=operation.state,
            failure=operation.failure,
        )


class AgentAccountRequestBody(_Body):
    """What the person asks of one agent's own account on their PC."""

    client_request_id: ClientKey = Field(
        description="A new key per action; a retry of that request repeats it, gets the same "
        "operation and sends nothing again."
    )
    setup: AgentSetupKind = Field(
        description="Which of the agent's sign-ins: `extend`, the person's own setup; "
        "`dmw_only`, DMW's own folder for it."
    )
    action: AgentAccountAction


class ConnectorStatusBody(_Body):
    """Presence and the latest capability report (connector-protocol.md, Pairing)."""

    online: bool
    last_seen_at: datetime | None = Field(
        description="While online, its last message; else when its last connection ended."
    )
    report_received_at: datetime | None
    report: CapabilityReport | None
    route_availability: list[RouteAvailabilityBody] = Field(
        description="Each reported agent's and API-key route's availability, the one answer "
        "setup, the provider cards, the LLM picker and dispatch use (CP-11). A blocked route "
        "has a refused key or no credit left (Q-93): a turn skips it."
    )
    account_operations: list[AgentAccountOperationBody] = Field(
        description="Your agent account operations on this PC the server follows, newest "
        "first: running ones, and ended ones for ten minutes. A page that refreshes the list "
        "while it follows a PC sees their states here."
    )

    @classmethod
    def of(cls, status: ConnectorStatus, operations: Sequence[AccountOperation]) -> Self:
        report = status.report
        return cls(
            online=status.online,
            last_seen_at=status.last_seen_at,
            report_received_at=status.report_received_at,
            report=report,
            account_operations=[
                AgentAccountOperationBody.of(operation) for operation in operations
            ],
            route_availability=[]
            if report is None
            else [
                *(
                    RouteAvailabilityBody(
                        route_kind="agent",
                        route_id=agent.agent_id,
                        unavailable_because=agent_unavailability(agent),
                    )
                    for agent in report.agents
                ),
                *(
                    RouteAvailabilityBody(
                        route_kind="api_key",
                        route_id=route.route_id,
                        unavailable_because=api_route_unavailability(route),
                    )
                    for route in report.api_routes
                ),
            ],
        )


class ConnectorListItemBody(ConnectorBody):
    status: ConnectorStatusBody
    hosted_by_server: bool = Field(
        description=(
            "A person's 'DMW server' host (ADR-0023, PR-1), not a PC: paired once a project's "
            "settings let them use the server's keys; its turns run only on those keys."
        )
    )

    @classmethod
    def listed(
        cls,
        connector: ConnectorDevice,
        status: ConnectorStatus,
        operations: Sequence[AccountOperation],
    ) -> Self:
        return cls(
            **ConnectorBody.of(connector).model_dump(),
            status=ConnectorStatusBody.of(status, operations),
            hosted_by_server=(
                (connector.device.platform_os, connector.device.platform_arch)
                == SERVER_HOST_PLATFORM
            ),
        )


class ConnectorUpdateRequestBody(_Body):
    """What changes on one of your PCs: only the fields the body names."""

    name: str | None = Field(
        default=None,
        max_length=80,
        description="The PC's new name, 1 to 80 characters; `null` or empty for the "
        "computer's own. Left out: unchanged.",
    )
    tool_approval: ToolApprovalMode | None = Field(
        default=None,
        description="Its tool approval setting (built provisionally, awaiting acceptance). "
        "Left out: unchanged.",
    )


class CapabilitiesRefreshRequestBody(_Body):
    agent_id: str | None = Field(
        default=None,
        max_length=64,
        description="One agent of the connector's configuration; `null` for every agent.",
    )


class ConnectorPageOpenRequestBody(_Body):
    section: PageSection = Field(description="Where the connector's page opens.")


class ConnectorPageOpenBody(_Body):
    """What came of asking a connector to open its page on its PC (F85)."""

    outcome: PageOpening | PcRequestUnanswered = Field(
        description=(
            "The connector's answer; `no_answer` when it gave none in time, "
            "`update_needed` when its version cannot be asked."
        )
    )


class ConnectorUpdateBody(_Body):
    """What came of asking a connector's tray to install the newer release (F159)."""

    outcome: UpdateRequested | PcRequestUnanswered = Field(
        description=(
            "`sent`: the connector passes it to its tray, which installs the newer signed "
            "release once the turns end; `no_answer` when its connection closed meanwhile; "
            "`update_needed` when it runs without a tray or predates `updates/1`, so its "
            "installer is the way to the new version."
        )
    )


class ConnectorAgentSignInBody(_Body):
    """What came of asking a connector to start an agent's sign-in on its PC (F122)."""

    outcome: AgentSignInStart | PcRequestUnanswered = Field(
        description=(
            "The connector's answer; `no_answer` when it gave none in time, "
            "`update_needed` when its version cannot be asked, so its page is the way."
        )
    )


class ConnectorServerAddressBody(_Body):
    """The address connectors pair with and connect to (Q-65)."""

    origin: str | None = Field(
        description=(
            "`threads.connector_hub.public_origin`, for `dmw-connector pair <origin>`; "
            "`null` while it is not configured, and then connectors cannot pair."
        )
    )
