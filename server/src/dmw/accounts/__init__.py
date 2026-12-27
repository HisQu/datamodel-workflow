"""Accounts and projects (module A). Spec: docs/components/accounts.md.

Owns users, sessions, invitations, email tokens, projects, members, roles, curator
assignments and their history. Answers who someone is and what they may do: sign up by
invitation or by registration with email verification and approval, reset a password, log
in, check a permission (`can(principal, action, resource)`), and tell which permissions
existed when.

Imports only the kernel. Other code uses only what this package exports: build the
module with `build_accounts_module`, then call its services. Other modules never import
it; the API checks permissions before calling them.
"""

from dmw.accounts.adapters.recording_email_sender import RecordingEmailSender
from dmw.accounts.adapters.system_clock import SystemClock
from dmw.accounts.domain.access_remedies import AccessAction, Offer
from dmw.accounts.domain.access_requests import AccessRequest, AccessRequestState, RequestReason
from dmw.accounts.domain.access_views import ListedGroup, OfferedAccess
from dmw.accounts.domain.assessment import AccessDecision, AccessRefusal, AllowedBy, Block
from dmw.accounts.domain.avatars import AvatarPicture
from dmw.accounts.domain.companion_links import (
    CompanionActorAlias,
    CompanionActorLink,
    CompanionAppId,
    CompanionLinkState,
)
from dmw.accounts.domain.connector_setup_guide import (
    ConnectorSetupGuide,
    ConnectorSetupGuideEvent,
    ConnectorSetupGuideState,
)
from dmw.accounts.domain.connectors import (
    ConnectorDevice,
    ConnectorDeviceState,
    DeviceAuthorization,
    DeviceAuthorizationState,
    DeviceDescription,
    DevicePollStatus,
    DevicePublicKey,
    PairingTicket,
    PairingTicketState,
    SwitchedOffTool,
    ToolApprovalMode,
    UserCode,
    connector_signing_input,
)
from dmw.accounts.domain.credentials import (
    Password,
    SecretToken,
    csrf_token_for,
    csrf_token_matches,
    session_tag_for,
)
from dmw.accounts.domain.group_management import KeptMember
from dmw.accounts.domain.groups import Group, GroupName
from dmw.accounts.domain.identifiers import (
    AccessRequestId,
    CuratorAssignmentId,
    DeviceAuthorizationId,
    GroupId,
    InvitationId,
    JoinLinkId,
    PairingTicketId,
    PermissionEventId,
    ScopedTokenId,
    SessionId,
)
from dmw.accounts.domain.installation_settings import (
    DELETED_PROJECT_RESTORE_DAYS_RANGE,
    InstallationSettingName,
    InstallationSettings,
    InstallationSettingsRecord,
)
from dmw.accounts.domain.invitations import (
    Invitation,
    InvitationOffer,
    InvitationPreview,
    InvitationState,
    InvitationTerms,
    InvitedMembership,
    ListedInvitation,
)
from dmw.accounts.domain.join_links import (
    MAXIMUM_JOIN_LINK_USES,
    JoinLink,
    JoinLinkOffer,
    JoinLinkState,
    JoinLinkTerms,
    ListedJoinLink,
)
from dmw.accounts.domain.member_suggestions import AccountSuggestion
from dmw.accounts.domain.permission_history import (
    AccountStateChange,
    CurationGrant,
    HeldCuration,
    MembershipGrant,
    PermissionChange,
    PermissionEvent,
    ProjectPermissions,
)
from dmw.accounts.domain.permission_sets import Grant, Override, Permission, SystemGroup
from dmw.accounts.domain.permissions import (
    Action,
    InstallationResource,
    ItemResource,
    Principal,
    ProjectResource,
    Resource,
)
from dmw.accounts.domain.preferences import (
    AGENT_ID_PATTERN,
    AutoSettleAfter,
    FavouriteWorkflowChange,
    PersonalMemoryPolicy,
    PreferredReasoningLevel,
    ReadingWidth,
    ReasoningLevelChange,
    RunsOrder,
    SettleWaiting,
    StarredLlm,
    StarredLlmChange,
    StarredRouteKind,
    UserPreferences,
    UserPreferencesChange,
    WorkflowGraphDensity,
    WorkflowGraphLayout,
)
from dmw.accounts.domain.project_lifecycle import ProjectDeletion, ProjectState
from dmw.accounts.domain.project_settings import (
    LARGE_BATCH_PILOT_ABOVE_WHEN_ON,
    MergeRule,
    ProjectRuleName,
    ProjectSettings,
)
from dmw.accounts.domain.projects import (
    CurationScope,
    CuratorAssignment,
    Project,
    ProjectRole,
)
from dmw.accounts.domain.rule_history import PageRuleFacts, RuleRecordChange
from dmw.accounts.domain.scoped_tokens import (
    ScopedToken,
    ScopedTokenState,
    TokenScope,
    TokenScopeFilter,
)
from dmw.accounts.domain.sessions import Session, SessionState, SessionTransport
from dmw.accounts.domain.users import AccountRole, AccountState, AccountWait, MessageLocale, User
from dmw.accounts.domain.values import (
    REASON_MAXIMUM_LENGTH,
    DisplayName,
    EmailAddress,
    ItemKindName,
    ProjectName,
)
from dmw.accounts.email.messages import EmailTemplate, RenderedEmail
from dmw.accounts.external_connections import ExternalConnections
from dmw.accounts.external_connections.credentials import provider_display_name
from dmw.accounts.external_connections.github.repository_writes import (
    FileToWrite,
    GitHubRepositoryWriter,
    PullRequestDraft,
)
from dmw.accounts.external_connections.model import (
    ExternalConnection,
    ExternalConnectionId,
    ExternalConnectionState,
    ProviderOff,
    RemoteRevocation,
    RepositoryBindingId,
    RepositoryLease,
)
from dmw.accounts.external_connections.service import (
    ProviderStatus,
    RepositoryCheck,
    RepositoryCheckOutcome,
)
from dmw.accounts.persistence.users import installation_account_id
from dmw.accounts.ports import Clock, EmailSender, OidcEngine, ProjectDataPurger
from dmw.accounts.services.access_lists import (
    AccessListView,
    PersonPanelView,
    StarterGroupView,
)
from dmw.accounts.services.access_requests.requests import DecidableRequest, WaitingScope
from dmw.accounts.services.account_capacity import InstallationCapacity, RegistrationClosure
from dmw.accounts.services.companion_identity import (
    CompanionApp,
    CompanionIdentityService,
    ResolvedCompanionActor,
)
from dmw.accounts.services.companion_login import CompanionLoginService
from dmw.accounts.services.connector_authentication import (
    AuthenticatedConnector,
    ConnectorAuthenticationService,
    ConnectorChallenge,
)
from dmw.accounts.services.connector_pairing import ConnectorPairingService
from dmw.accounts.services.connector_policy import ConnectorPolicy
from dmw.accounts.services.email_links import SIGN_IN_PAGE
from dmw.accounts.services.invitations import AcceptedInvitation, IssuedInvitation
from dmw.accounts.services.join_links import IssuedJoinLink
from dmw.accounts.services.module import AccountsModule, build_accounts_module
from dmw.accounts.services.pairing_answers import (
    DevicePollResult,
    IssuedPairingTicket,
    PairingTicketHolder,
    StartedDeviceAuthorization,
)
from dmw.accounts.services.project_settings import ProjectRules, RuleChange
from dmw.accounts.services.projects import ProjectOverview
from dmw.accounts.services.registration import Registration, RegistrationStatus
from dmw.accounts.services.request_throttle import ClientAddress
from dmw.accounts.services.scoped_tokens import (
    IssuedScopedToken,
    ScopedTokenGrant,
    ScopedTokenService,
)
from dmw.accounts.services.sessions import (
    AuthenticatedSession,
    PasswordCredentials,
    SessionLapse,
    StartedSession,
    lapsed_while_granting,
)
from dmw.accounts.services.v1_accounts_import import V1ImportCounts

__all__ = [
    "AGENT_ID_PATTERN",
    "DELETED_PROJECT_RESTORE_DAYS_RANGE",
    "LARGE_BATCH_PILOT_ABOVE_WHEN_ON",
    "MAXIMUM_JOIN_LINK_USES",
    "REASON_MAXIMUM_LENGTH",
    "SIGN_IN_PAGE",
    "AcceptedInvitation",
    "AccessAction",
    "AccessDecision",
    "AccessListView",
    "AccessRefusal",
    "AccessRequest",
    "AccessRequestId",
    "AccessRequestState",
    "AccountRole",
    "AccountState",
    "AccountStateChange",
    "AccountSuggestion",
    "AccountWait",
    "AccountsModule",
    "Action",
    "AllowedBy",
    "AuthenticatedConnector",
    "AuthenticatedSession",
    "AutoSettleAfter",
    "AvatarPicture",
    "Block",
    "ClientAddress",
    "Clock",
    "CompanionActorAlias",
    "CompanionActorLink",
    "CompanionApp",
    "CompanionAppId",
    "CompanionIdentityService",
    "CompanionLinkState",
    "CompanionLoginService",
    "ConnectorAuthenticationService",
    "ConnectorChallenge",
    "ConnectorDevice",
    "ConnectorDeviceState",
    "ConnectorPairingService",
    "ConnectorPolicy",
    "ConnectorSetupGuide",
    "ConnectorSetupGuideEvent",
    "ConnectorSetupGuideState",
    "CurationGrant",
    "CurationScope",
    "CuratorAssignment",
    "CuratorAssignmentId",
    "DecidableRequest",
    "DeviceAuthorization",
    "DeviceAuthorizationId",
    "DeviceAuthorizationState",
    "DeviceDescription",
    "DevicePollResult",
    "DevicePollStatus",
    "DevicePublicKey",
    "DisplayName",
    "EmailAddress",
    "EmailSender",
    "EmailTemplate",
    "ExternalConnection",
    "ExternalConnectionId",
    "ExternalConnectionState",
    "ExternalConnections",
    "FavouriteWorkflowChange",
    "FileToWrite",
    "GitHubRepositoryWriter",
    "Grant",
    "Group",
    "GroupId",
    "GroupName",
    "HeldCuration",
    "InstallationCapacity",
    "InstallationResource",
    "InstallationSettingName",
    "InstallationSettings",
    "InstallationSettingsRecord",
    "Invitation",
    "InvitationId",
    "InvitationOffer",
    "InvitationPreview",
    "InvitationState",
    "InvitationTerms",
    "InvitedMembership",
    "IssuedInvitation",
    "IssuedJoinLink",
    "IssuedPairingTicket",
    "IssuedScopedToken",
    "ItemKindName",
    "ItemResource",
    "JoinLink",
    "JoinLinkId",
    "JoinLinkOffer",
    "JoinLinkState",
    "JoinLinkTerms",
    "KeptMember",
    "ListedGroup",
    "ListedInvitation",
    "ListedJoinLink",
    "MembershipGrant",
    "MergeRule",
    "MessageLocale",
    "Offer",
    "OfferedAccess",
    "OidcEngine",
    "Override",
    "PageRuleFacts",
    "PairingTicket",
    "PairingTicketHolder",
    "PairingTicketId",
    "PairingTicketState",
    "Password",
    "PasswordCredentials",
    "Permission",
    "PermissionChange",
    "PermissionEvent",
    "PermissionEventId",
    "PersonPanelView",
    "PersonalMemoryPolicy",
    "PreferredReasoningLevel",
    "Principal",
    "Project",
    "ProjectDataPurger",
    "ProjectDeletion",
    "ProjectName",
    "ProjectOverview",
    "ProjectPermissions",
    "ProjectResource",
    "ProjectRole",
    "ProjectRuleName",
    "ProjectRules",
    "ProjectSettings",
    "ProjectState",
    "ProviderOff",
    "ProviderStatus",
    "PullRequestDraft",
    "ReadingWidth",
    "ReasoningLevelChange",
    "RecordingEmailSender",
    "Registration",
    "RegistrationClosure",
    "RegistrationStatus",
    "RemoteRevocation",
    "RenderedEmail",
    "RepositoryBindingId",
    "RepositoryCheck",
    "RepositoryCheckOutcome",
    "RepositoryLease",
    "RequestReason",
    "ResolvedCompanionActor",
    "Resource",
    "RuleChange",
    "RuleRecordChange",
    "RunsOrder",
    "ScopedToken",
    "ScopedTokenGrant",
    "ScopedTokenId",
    "ScopedTokenService",
    "ScopedTokenState",
    "SecretToken",
    "Session",
    "SessionId",
    "SessionLapse",
    "SessionState",
    "SessionTransport",
    "SettleWaiting",
    "StarredLlm",
    "StarredLlmChange",
    "StarredRouteKind",
    "StartedDeviceAuthorization",
    "StartedSession",
    "StarterGroupView",
    "SwitchedOffTool",
    "SystemClock",
    "SystemGroup",
    "TokenScope",
    "TokenScopeFilter",
    "ToolApprovalMode",
    "User",
    "UserCode",
    "UserPreferences",
    "UserPreferencesChange",
    "V1ImportCounts",
    "WaitingScope",
    "WorkflowGraphDensity",
    "WorkflowGraphLayout",
    "build_accounts_module",
    "connector_signing_input",
    "csrf_token_for",
    "csrf_token_matches",
    "installation_account_id",
    "lapsed_while_granting",
    "provider_display_name",
    "session_tag_for",
]
