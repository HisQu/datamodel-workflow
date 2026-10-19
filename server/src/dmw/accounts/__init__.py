"""Accounts and projects (module A). Spec: docs/components/accounts.md.

Owns users, sessions, invitations, projects, members, roles and curator assignments.
Answers who someone is and what they may do: sign up by invitation, log in, and check a
permission (`can(principal, action, resource)`).

Imports only the kernel. Other code uses only what this package exports: build the
module with `build_accounts_module`, then call its services. Other modules never import
it; the API checks permissions before calling them.
"""

from dmw.accounts.adapters.system_clock import SystemClock
from dmw.accounts.domain.connectors import (
    ConnectorDevice,
    ConnectorDeviceState,
    DeviceAuthorization,
    DeviceAuthorizationState,
    DeviceDescription,
    DevicePollStatus,
    DevicePublicKey,
    UserCode,
)
from dmw.accounts.domain.credentials import (
    Password,
    SecretToken,
    csrf_token_for,
    csrf_token_matches,
)
from dmw.accounts.domain.identifiers import (
    CuratorAssignmentId,
    DeviceAuthorizationId,
    InvitationId,
    ScopedTokenId,
    SessionId,
)
from dmw.accounts.domain.invitations import (
    Invitation,
    InvitationState,
    InvitationTerms,
    InvitedMembership,
)
from dmw.accounts.domain.permissions import (
    Action,
    InstallationResource,
    ItemResource,
    Principal,
    ProjectAccess,
    ProjectResource,
    Resource,
    can,
)
from dmw.accounts.domain.projects import (
    CurationScope,
    CuratorAssignment,
    Project,
    ProjectMember,
    ProjectRole,
)
from dmw.accounts.domain.scoped_tokens import (
    ScopedToken,
    ScopedTokenState,
    TokenScope,
    TokenScopeFilter,
)
from dmw.accounts.domain.sessions import Session, SessionState, SessionTransport
from dmw.accounts.domain.users import AccountRole, AccountState, User
from dmw.accounts.domain.values import DisplayName, EmailAddress, ItemKindName, ProjectName
from dmw.accounts.ports import Clock
from dmw.accounts.service.connector_authentication import (
    AuthenticatedConnector,
    ConnectorAuthenticationService,
    ConnectorChallenge,
)
from dmw.accounts.service.connector_pairing import (
    ConnectorPairingService,
    ConnectorPolicy,
    DevicePollResult,
    StartedDeviceAuthorization,
)
from dmw.accounts.service.invitations import AcceptedInvitation, IssuedInvitation
from dmw.accounts.service.module import AccountsModule, build_accounts_module
from dmw.accounts.service.projects import ProjectOverview
from dmw.accounts.service.scoped_tokens import (
    IssuedScopedToken,
    ScopedTokenGrant,
    ScopedTokenService,
)
from dmw.accounts.service.sessions import (
    AuthenticatedSession,
    PasswordCredentials,
    StartedSession,
)

__all__ = [
    "AcceptedInvitation",
    "AccountRole",
    "AccountState",
    "AccountsModule",
    "Action",
    "AuthenticatedConnector",
    "AuthenticatedSession",
    "Clock",
    "ConnectorAuthenticationService",
    "ConnectorChallenge",
    "ConnectorDevice",
    "ConnectorDeviceState",
    "ConnectorPairingService",
    "ConnectorPolicy",
    "CurationScope",
    "CuratorAssignment",
    "CuratorAssignmentId",
    "DeviceAuthorization",
    "DeviceAuthorizationId",
    "DeviceAuthorizationState",
    "DeviceDescription",
    "DevicePollResult",
    "DevicePollStatus",
    "DevicePublicKey",
    "DisplayName",
    "EmailAddress",
    "InstallationResource",
    "Invitation",
    "InvitationId",
    "InvitationState",
    "InvitationTerms",
    "InvitedMembership",
    "IssuedInvitation",
    "IssuedScopedToken",
    "ItemKindName",
    "ItemResource",
    "Password",
    "PasswordCredentials",
    "Principal",
    "Project",
    "ProjectAccess",
    "ProjectMember",
    "ProjectName",
    "ProjectOverview",
    "ProjectResource",
    "ProjectRole",
    "Resource",
    "ScopedToken",
    "ScopedTokenGrant",
    "ScopedTokenId",
    "ScopedTokenService",
    "ScopedTokenState",
    "SecretToken",
    "Session",
    "SessionId",
    "SessionState",
    "SessionTransport",
    "StartedDeviceAuthorization",
    "StartedSession",
    "SystemClock",
    "TokenScope",
    "TokenScopeFilter",
    "User",
    "UserCode",
    "build_accounts_module",
    "can",
    "csrf_token_for",
    "csrf_token_matches",
]
