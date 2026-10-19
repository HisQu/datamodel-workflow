"""Accounts and projects (module A). Spec: docs/components/accounts.md.

Owns users, sessions, invitations, projects, members, roles and curator assignments.
Answers who someone is and what they may do: sign up by invitation, log in, and check a
permission (`can(principal, action, resource)`).

Imports only the kernel. Other code uses only what this package exports: build the
module with `build_accounts_module`, then call its services. Other modules never import
it; the API checks permissions before calling them.
"""

from dmw.accounts.adapters.system_clock import SystemClock
from dmw.accounts.domain.credentials import (
    Password,
    SecretToken,
    csrf_token_for,
    csrf_token_matches,
)
from dmw.accounts.domain.identifiers import CuratorAssignmentId, InvitationId, SessionId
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
from dmw.accounts.domain.sessions import Session, SessionState, SessionTransport
from dmw.accounts.domain.users import AccountRole, AccountState, User
from dmw.accounts.domain.values import DisplayName, EmailAddress, ItemKindName, ProjectName
from dmw.accounts.ports import Clock
from dmw.accounts.service.invitations import AcceptedInvitation, IssuedInvitation
from dmw.accounts.service.module import AccountsModule, build_accounts_module
from dmw.accounts.service.projects import ProjectOverview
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
    "AuthenticatedSession",
    "Clock",
    "CurationScope",
    "CuratorAssignment",
    "CuratorAssignmentId",
    "DisplayName",
    "EmailAddress",
    "InstallationResource",
    "Invitation",
    "InvitationId",
    "InvitationState",
    "InvitationTerms",
    "InvitedMembership",
    "IssuedInvitation",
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
    "SecretToken",
    "Session",
    "SessionId",
    "SessionState",
    "SessionTransport",
    "StartedSession",
    "SystemClock",
    "User",
    "build_accounts_module",
    "can",
    "csrf_token_for",
    "csrf_token_matches",
]
