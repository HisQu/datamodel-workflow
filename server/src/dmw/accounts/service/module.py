"""`AccountsModule`: the module's use cases, wired together. Built without I/O."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from dmw.accounts.adapters.argon2_password_hasher import Argon2PasswordHasher
from dmw.accounts.adapters.ed25519_signatures import Ed25519SignatureVerifier
from dmw.accounts.domain.credentials import PasswordPolicy
from dmw.accounts.persistence.storage import AccountsStorage
from dmw.accounts.service.access_control import AccessControl
from dmw.accounts.service.connector_authentication import ConnectorAuthenticationService
from dmw.accounts.service.connector_pairing import ConnectorPairingService, ConnectorPolicy
from dmw.accounts.service.curators import CuratorService
from dmw.accounts.service.first_administrator import FirstAdministratorService
from dmw.accounts.service.invitations import InvitationService
from dmw.accounts.service.members import MemberService
from dmw.accounts.service.projects import ProjectService
from dmw.accounts.service.scoped_tokens import ScopedTokenService
from dmw.accounts.service.sessions import PasswordIdentityProvider, SessionService
from dmw.accounts.service.users import UserAdministrationService

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.accounts.ports import Clock
    from dmw.kernel.config import AccountsSettings, ConnectorHubSettings
    from dmw.kernel.events import EventBus
    from dmw.kernel.persistence.ports import DatabaseConnection


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountsModule:
    """Everything other code may ask of accounts and projects.

    Call `ensure_storage_ready` before the first use; it creates the indexes once and
    raises `DEPENDENCY_UNAVAILABLE` while the database is down.
    """

    settings: AccountsSettings
    clock: Clock
    """The clock the module decides expiry by. Use it to show observed states."""
    ensure_storage_ready: Callable[[], Awaitable[None]]
    access: AccessControl
    sessions: SessionService
    first_administrator: FirstAdministratorService
    invitations: InvitationService
    users: UserAdministrationService
    projects: ProjectService
    members: MemberService
    curators: CuratorService
    connector_pairing: ConnectorPairingService
    connector_authentication: ConnectorAuthenticationService
    scoped_tokens: ScopedTokenService
    connector_policy: ConnectorPolicy


def build_accounts_module(
    connection: DatabaseConnection,
    settings: AccountsSettings,
    *,
    connector_hub: ConnectorHubSettings,
    clock: Clock,
    events: EventBus,
) -> AccountsModule:
    """The module over MongoDB. `connector_hub` holds the pairing and connector
    authentication settings (`[threads.connector_hub]`), which module A enforces. Revoked
    connectors are announced on `events`."""
    storage = AccountsStorage(connection)
    signatures = Ed25519SignatureVerifier()
    connector_policy = ConnectorPolicy(
        server_origin=connector_hub.public_origin,
        authorization_lifetime=timedelta(
            seconds=connector_hub.device_authorization_lifetime_seconds
        ),
        poll_interval=timedelta(seconds=connector_hub.device_authorization_poll_interval_seconds),
        maximum_connectors_per_user=connector_hub.maximum_connectors_per_user,
        challenge_lifetime=timedelta(seconds=connector_hub.authentication_timeout_seconds),
    )
    hasher = Argon2PasswordHasher(settings.password_hashing)
    policy = PasswordPolicy.from_settings(settings)
    access = AccessControl(storage.memberships, storage.curator_assignments)
    sessions = SessionService(
        sessions=storage.sessions,
        users=storage.users,
        password_provider=PasswordIdentityProvider(storage.users, hasher),
        clock=clock,
        lifetime=timedelta(minutes=settings.session_lifetime_minutes),
    )
    return AccountsModule(
        settings=settings,
        clock=clock,
        ensure_storage_ready=storage.ensure_ready,
        access=access,
        sessions=sessions,
        first_administrator=FirstAdministratorService(
            users=storage.users,
            hasher=hasher,
            policy=policy,
            clock=clock,
            configured_setup_token=settings.first_administrator_setup_token,
        ),
        invitations=InvitationService(
            storage=storage,
            access=access,
            hasher=hasher,
            policy=policy,
            clock=clock,
            lifetime=timedelta(hours=settings.invitation_lifetime_hours),
        ),
        users=UserAdministrationService(users=storage.users, sessions=sessions, access=access),
        projects=ProjectService(storage=storage, access=access, clock=clock),
        members=MemberService(storage=storage, access=access, clock=clock),
        curators=CuratorService(storage=storage, access=access, clock=clock),
        connector_pairing=ConnectorPairingService(
            storage=storage,
            signatures=signatures,
            clock=clock,
            policy=connector_policy,
            events=events,
        ),
        connector_authentication=ConnectorAuthenticationService(
            storage=storage, signatures=signatures, clock=clock, policy=connector_policy
        ),
        scoped_tokens=ScopedTokenService(storage=storage, clock=clock),
        connector_policy=connector_policy,
    )
