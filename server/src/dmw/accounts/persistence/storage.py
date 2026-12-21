"""All collections of accounts and projects, their repositories and their indexes.

Indexes carry invariants (unique emails, one pending invitation per email, one first
administrator), so nothing reads or writes before they exist. `ensure_ready` creates them
once and applies the PK-10 preference reset. The API calls it before accounts requests;
it does nothing once done.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.preferences import PersonalMemoryPolicy
from dmw.accounts.persistence.access_requests import (
    ACCESS_REQUEST_INDEXES,
    ACCESS_REQUESTS_COLLECTION_NAME,
    AccessRequestRepository,
)
from dmw.accounts.persistence.avatars import (
    AVATAR_INDEXES,
    AVATARS_COLLECTION_NAME,
    AvatarRepository,
)
from dmw.accounts.persistence.companion_links import (
    COMPANION_LINK_INDEXES,
    COMPANION_LINKS_COLLECTION_NAME,
    COMPANION_REVOCATION_INDEXES,
    COMPANION_REVOCATIONS_COLLECTION_NAME,
    CompanionLinkRepository,
    CompanionRevocationRepository,
)
from dmw.accounts.persistence.connectors import (
    CONNECTOR_DEVICE_INDEXES,
    CONNECTOR_DEVICES_COLLECTION_NAME,
    DEVICE_AUTHORIZATION_INDEXES,
    DEVICE_AUTHORIZATIONS_COLLECTION_NAME,
    PAIRING_TICKET_INDEXES,
    PAIRING_TICKETS_COLLECTION_NAME,
    ConnectorDeviceRepository,
    DeviceAuthorizationRepository,
    PairingTicketRepository,
)
from dmw.accounts.persistence.curators import (
    CURATOR_ASSIGNMENT_INDEXES,
    CURATOR_ASSIGNMENTS_COLLECTION_NAME,
    CuratorAssignmentRepository,
)
from dmw.accounts.persistence.email_tokens import (
    EMAIL_TOKEN_INDEXES,
    EMAIL_TOKENS_COLLECTION_NAME,
    EmailTokenRepository,
)
from dmw.accounts.persistence.external_connections import (
    EXTERNAL_BINDING_INDEXES,
    EXTERNAL_BINDINGS_COLLECTION_NAME,
    EXTERNAL_CONNECT_ATTEMPT_INDEXES,
    EXTERNAL_CONNECT_ATTEMPTS_COLLECTION_NAME,
    EXTERNAL_CONNECTION_INDEXES,
    EXTERNAL_CONNECTIONS_COLLECTION_NAME,
    MongoExternalConnectionRecords,
)
from dmw.accounts.persistence.groups import (
    GROUP_CURATION_INDEXES,
    GROUP_CURATIONS_COLLECTION_NAME,
    GROUP_GRANT_INDEXES,
    GROUP_GRANTS_COLLECTION_NAME,
    GROUP_INDEXES,
    GROUP_MEMBER_INDEXES,
    GROUP_MEMBERS_COLLECTION_NAME,
    GROUPS_COLLECTION_NAME,
    GroupCurationRepository,
    GroupGrantRepository,
    GroupMemberRepository,
    GroupRepository,
)
from dmw.accounts.persistence.invitations import (
    INVITATION_INDEXES,
    INVITATIONS_COLLECTION_NAME,
    InvitationRepository,
)
from dmw.accounts.persistence.join_links import (
    JOIN_LINK_INDEXES,
    JOIN_LINKS_COLLECTION_NAME,
    JoinLinkRepository,
)
from dmw.accounts.persistence.own_account import OwnAccountRepository
from dmw.accounts.persistence.permission_events import (
    PERMISSION_EVENT_INDEXES,
    PERMISSION_EVENTS_COLLECTION_NAME,
    PermissionEventRepository,
)
from dmw.accounts.persistence.permission_groups import (
    GROUP_INCLUSION_INDEXES,
    GROUP_INCLUSIONS_COLLECTION_NAME,
    GROUP_ORDER_INDEXES,
    GROUP_ORDERS_COLLECTION_NAME,
    GROUP_PERMISSIONS_COLLECTION_NAME,
    GROUP_PERMISSIONS_INDEXES,
    PERMISSION_MIGRATION_INDEXES,
    PERMISSION_MIGRATIONS_COLLECTION_NAME,
    GroupInclusionRepository,
    GroupOrderRepository,
    GroupPermissionsRepository,
    PermissionMigrationRecords,
)
from dmw.accounts.persistence.projects import (
    MEMBERSHIP_INDEXES,
    MEMBERSHIPS_COLLECTION_NAME,
    PROJECT_INDEXES,
    PROJECTS_COLLECTION_NAME,
    MembershipRepository,
    ProjectRepository,
)
from dmw.accounts.persistence.scoped_tokens import (
    SCOPED_TOKEN_INDEXES,
    SCOPED_TOKENS_COLLECTION_NAME,
    ScopedTokenRepository,
)
from dmw.accounts.persistence.sessions import (
    SESSION_INDEXES,
    SESSIONS_COLLECTION_NAME,
    SessionRepository,
)
from dmw.accounts.persistence.users import USER_INDEXES, USERS_COLLECTION_NAME, UserRepository

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection, IndexDefinition
    from dmw.kernel.persistence.ports import DatabaseConnection

_COLLECTION_INDEXES: Final[tuple[tuple[str, tuple[IndexDefinition, ...]], ...]] = (
    (USERS_COLLECTION_NAME, USER_INDEXES),
    (SESSIONS_COLLECTION_NAME, SESSION_INDEXES),
    (INVITATIONS_COLLECTION_NAME, INVITATION_INDEXES),
    (JOIN_LINKS_COLLECTION_NAME, JOIN_LINK_INDEXES),
    (PROJECTS_COLLECTION_NAME, PROJECT_INDEXES),
    (MEMBERSHIPS_COLLECTION_NAME, MEMBERSHIP_INDEXES),
    (CURATOR_ASSIGNMENTS_COLLECTION_NAME, CURATOR_ASSIGNMENT_INDEXES),
    (DEVICE_AUTHORIZATIONS_COLLECTION_NAME, DEVICE_AUTHORIZATION_INDEXES),
    (PAIRING_TICKETS_COLLECTION_NAME, PAIRING_TICKET_INDEXES),
    (CONNECTOR_DEVICES_COLLECTION_NAME, CONNECTOR_DEVICE_INDEXES),
    (SCOPED_TOKENS_COLLECTION_NAME, SCOPED_TOKEN_INDEXES),
    (EMAIL_TOKENS_COLLECTION_NAME, EMAIL_TOKEN_INDEXES),
    (PERMISSION_EVENTS_COLLECTION_NAME, PERMISSION_EVENT_INDEXES),
    (COMPANION_LINKS_COLLECTION_NAME, COMPANION_LINK_INDEXES),
    (COMPANION_REVOCATIONS_COLLECTION_NAME, COMPANION_REVOCATION_INDEXES),
    (AVATARS_COLLECTION_NAME, AVATAR_INDEXES),
    (GROUPS_COLLECTION_NAME, GROUP_INDEXES),
    (GROUP_MEMBERS_COLLECTION_NAME, GROUP_MEMBER_INDEXES),
    (GROUP_GRANTS_COLLECTION_NAME, GROUP_GRANT_INDEXES),
    (GROUP_CURATIONS_COLLECTION_NAME, GROUP_CURATION_INDEXES),
    (GROUP_PERMISSIONS_COLLECTION_NAME, GROUP_PERMISSIONS_INDEXES),
    (GROUP_INCLUSIONS_COLLECTION_NAME, GROUP_INCLUSION_INDEXES),
    (GROUP_ORDERS_COLLECTION_NAME, GROUP_ORDER_INDEXES),
    (PERMISSION_MIGRATIONS_COLLECTION_NAME, PERMISSION_MIGRATION_INDEXES),
    (EXTERNAL_CONNECTIONS_COLLECTION_NAME, EXTERNAL_CONNECTION_INDEXES),
    (EXTERNAL_BINDINGS_COLLECTION_NAME, EXTERNAL_BINDING_INDEXES),
    (EXTERNAL_CONNECT_ATTEMPTS_COLLECTION_NAME, EXTERNAL_CONNECT_ATTEMPT_INDEXES),
    (ACCESS_REQUESTS_COLLECTION_NAME, ACCESS_REQUEST_INDEXES),
)

ACCOUNTS_COLLECTION_NAMES: Final = tuple(name for name, _ in _COLLECTION_INDEXES)
_logger: Final = logging.getLogger(__name__)


@final
class MongoAccountRecords:
    """The repositories, built without I/O, and their index and upgrade readiness."""

    __slots__ = (
        "_collections",
        "_ready",
        "_ready_lock",
        "access_requests",
        "avatars",
        "companion_links",
        "companion_revocations",
        "connector_devices",
        "curator_assignments",
        "device_authorizations",
        "email_tokens",
        "external_connections",
        "group_curations",
        "group_grants",
        "group_inclusions",
        "group_members",
        "group_orders",
        "group_permissions",
        "groups",
        "invitations",
        "join_links",
        "memberships",
        "own_accounts",
        "pairing_tickets",
        "permission_events",
        "permission_migrations",
        "projects",
        "scoped_tokens",
        "sessions",
        "users",
    )

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collections: Final[dict[str, DocumentCollection]] = {
            name: connection.document_collection(name) for name in ACCOUNTS_COLLECTION_NAMES
        }
        self.users: Final = UserRepository(self._collections[USERS_COLLECTION_NAME])
        self.own_accounts: Final = OwnAccountRepository(self._collections[USERS_COLLECTION_NAME])
        self.sessions: Final = SessionRepository(self._collections[SESSIONS_COLLECTION_NAME])
        self.invitations: Final = InvitationRepository(
            self._collections[INVITATIONS_COLLECTION_NAME]
        )
        self.join_links: Final = JoinLinkRepository(self._collections[JOIN_LINKS_COLLECTION_NAME])
        self.projects: Final = ProjectRepository(self._collections[PROJECTS_COLLECTION_NAME])
        self.memberships: Final = MembershipRepository(
            self._collections[MEMBERSHIPS_COLLECTION_NAME]
        )
        self.curator_assignments: Final = CuratorAssignmentRepository(
            self._collections[CURATOR_ASSIGNMENTS_COLLECTION_NAME]
        )
        self.device_authorizations: Final = DeviceAuthorizationRepository(
            self._collections[DEVICE_AUTHORIZATIONS_COLLECTION_NAME]
        )
        self.pairing_tickets: Final = PairingTicketRepository(
            self._collections[PAIRING_TICKETS_COLLECTION_NAME]
        )
        self.connector_devices: Final = ConnectorDeviceRepository(
            self._collections[CONNECTOR_DEVICES_COLLECTION_NAME]
        )
        self.scoped_tokens: Final = ScopedTokenRepository(
            self._collections[SCOPED_TOKENS_COLLECTION_NAME]
        )
        self.email_tokens: Final = EmailTokenRepository(
            self._collections[EMAIL_TOKENS_COLLECTION_NAME]
        )
        self.permission_events: Final = PermissionEventRepository(
            self._collections[PERMISSION_EVENTS_COLLECTION_NAME]
        )
        self.companion_links: Final = CompanionLinkRepository(
            self._collections[COMPANION_LINKS_COLLECTION_NAME]
        )
        self.companion_revocations: Final = CompanionRevocationRepository(
            self._collections[COMPANION_REVOCATIONS_COLLECTION_NAME]
        )
        self.avatars: Final = AvatarRepository(self._collections[AVATARS_COLLECTION_NAME])
        self.groups: Final = GroupRepository(self._collections[GROUPS_COLLECTION_NAME])
        self.group_members: Final = GroupMemberRepository(
            self._collections[GROUP_MEMBERS_COLLECTION_NAME]
        )
        self.group_grants: Final = GroupGrantRepository(
            self._collections[GROUP_GRANTS_COLLECTION_NAME]
        )
        self.group_curations: Final = GroupCurationRepository(
            self._collections[GROUP_CURATIONS_COLLECTION_NAME]
        )
        self.group_permissions: Final = GroupPermissionsRepository(
            self._collections[GROUP_PERMISSIONS_COLLECTION_NAME]
        )
        self.group_inclusions: Final = GroupInclusionRepository(
            self._collections[GROUP_INCLUSIONS_COLLECTION_NAME]
        )
        self.group_orders: Final = GroupOrderRepository(
            self._collections[GROUP_ORDERS_COLLECTION_NAME]
        )
        self.permission_migrations: Final = PermissionMigrationRecords(
            self._collections[PERMISSION_MIGRATIONS_COLLECTION_NAME]
        )
        self.external_connections: Final = MongoExternalConnectionRecords(
            self._collections[EXTERNAL_CONNECTIONS_COLLECTION_NAME],
            self._collections[EXTERNAL_BINDINGS_COLLECTION_NAME],
            self._collections[EXTERNAL_CONNECT_ATTEMPTS_COLLECTION_NAME],
        )
        self.access_requests: Final = AccessRequestRepository(
            self._collections[ACCESS_REQUESTS_COLLECTION_NAME]
        )
        self._ready = False
        self._ready_lock: Final = asyncio.Lock()

    @property
    def is_ready(self) -> bool:
        return self._ready

    async def ensure_ready(self) -> None:
        """Create indexes and apply the preference reset once; raise `DmwError` if down."""
        # An uncontended lock costs next to nothing; it keeps concurrent first requests
        # from creating the indexes twice.
        async with self._ready_lock:
            if self._ready:
                return
            for name, indexes in _COLLECTION_INDEXES:
                await self._collections[name].ensure_indexes(indexes)
            # PK10-R option A, accepted 30 Oct: one atomic update per
            # matching account; a later explicit KEEP carries the marker and stays KEEP.
            reset = await self._collections[USERS_COLLECTION_NAME].update_many(
                {
                    "preferences.personal_memory_policy": PersonalMemoryPolicy.KEEP.value,
                    "personal_memory_policy_reset": {"$exists": False},
                },
                {
                    "$set": {
                        "preferences.personal_memory_policy": PersonalMemoryPolicy.OFF.value,
                        "personal_memory_policy_reset": True,
                    }
                },
            )
            _logger.info(
                "Personal memory preference reset: %s stored keep values set to off", reset
            )
            self._ready = True
