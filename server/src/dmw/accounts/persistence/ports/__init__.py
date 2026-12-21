"""Ports for the app records of accounts and projects: named operations with A's domain
records in and out. How a store encodes them is its adapter's business (`../*.py` over
MongoDB). A uniqueness the store keeps (an email, a first administrator, one group member)
comes back as a named outcome, never as the store's own result."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports.access_requests import AccessRequestRecords
    from dmw.accounts.persistence.ports.devices import (
        CompanionLinkRecords,
        CompanionRevocationRecords,
        ConnectorDeviceRecords,
        DeviceAuthorizationRecords,
        PairingTicketRecords,
    )
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
    from dmw.accounts.persistence.ports.history import PermissionEventRecords
    from dmw.accounts.persistence.ports.identity import (
        AvatarRecords,
        EmailTokenRecords,
        InvitationRecords,
        JoinLinkRecords,
        OwnAccountRecords,
        ScopedTokenRecords,
        SessionRecords,
        UserRecords,
    )
    from dmw.accounts.persistence.ports.permission_groups import (
        GroupInclusionRecords,
        GroupOrderRecords,
        GroupPermissionsRecords,
        PermissionMigrationRecordsPort,
    )
    from dmw.accounts.persistence.ports.projects import (
        CuratorAssignmentRecords,
        GroupCurationRecords,
        GroupGrantRecords,
        GroupMemberRecords,
        GroupRecords,
        MembershipRecords,
        ProjectRecords,
    )


class AccountRecords(Protocol):
    """All record stores of accounts and projects, and their one-time setup."""

    @property
    def users(self) -> UserRecords: ...

    @property
    def own_accounts(self) -> OwnAccountRecords: ...

    @property
    def sessions(self) -> SessionRecords: ...

    @property
    def invitations(self) -> InvitationRecords: ...

    @property
    def join_links(self) -> JoinLinkRecords: ...

    @property
    def email_tokens(self) -> EmailTokenRecords: ...

    @property
    def scoped_tokens(self) -> ScopedTokenRecords: ...

    @property
    def avatars(self) -> AvatarRecords: ...

    @property
    def projects(self) -> ProjectRecords: ...

    @property
    def memberships(self) -> MembershipRecords: ...

    @property
    def curator_assignments(self) -> CuratorAssignmentRecords: ...

    @property
    def groups(self) -> GroupRecords: ...

    @property
    def group_members(self) -> GroupMemberRecords: ...

    @property
    def group_grants(self) -> GroupGrantRecords: ...

    @property
    def group_curations(self) -> GroupCurationRecords: ...

    @property
    def group_permissions(self) -> GroupPermissionsRecords: ...

    @property
    def group_inclusions(self) -> GroupInclusionRecords: ...

    @property
    def group_orders(self) -> GroupOrderRecords: ...

    @property
    def permission_migrations(self) -> PermissionMigrationRecordsPort: ...

    @property
    def device_authorizations(self) -> DeviceAuthorizationRecords: ...

    @property
    def pairing_tickets(self) -> PairingTicketRecords: ...

    @property
    def connector_devices(self) -> ConnectorDeviceRecords: ...

    @property
    def companion_links(self) -> CompanionLinkRecords: ...

    @property
    def companion_revocations(self) -> CompanionRevocationRecords: ...

    @property
    def permission_events(self) -> PermissionEventRecords: ...

    @property
    def external_connections(self) -> ExternalConnectionRecords: ...

    @property
    def access_requests(self) -> AccessRequestRecords: ...

    async def ensure_ready(self) -> None:
        """Prepare storage once, before anything reads or writes: its indexes carry
        invariants. Raises the database's `DmwError` while it is down; cheap once done."""
        ...
