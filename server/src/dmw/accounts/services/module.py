"""`AccountsModule`: the module's use cases, wired together. Built without I/O."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from dmw.accounts.adapters.argon2_password_hasher import Argon2PasswordHasher
from dmw.accounts.adapters.ed25519_signatures import Ed25519SignatureVerifier
from dmw.accounts.adapters.hydra_engine import HydraEngine
from dmw.accounts.adapters.recording_email_sender import RecordingEmailSender
from dmw.accounts.adapters.resend_email_sender import ResendEmailSender
from dmw.accounts.domain.companion_links import CompanionAppId
from dmw.accounts.domain.credentials import PasswordPolicy
from dmw.accounts.domain.installation_settings import InstallationSettings
from dmw.accounts.email.outbox import EmailOutbox
from dmw.accounts.external_connections import ExternalConnections, build_external_connections
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.accounts.services.access_control import AccessControl
from dmw.accounts.services.access_lists import AccessListService
from dmw.accounts.services.avatars import AvatarService
from dmw.accounts.services.companion_identity import CompanionApp, CompanionIdentityService
from dmw.accounts.services.companion_login import CompanionLoginService
from dmw.accounts.services.connector_authentication import ConnectorAuthenticationService
from dmw.accounts.services.connector_pairing import ConnectorPairingService, ConnectorPolicy
from dmw.accounts.services.connector_setup_guide import ConnectorSetupGuideService
from dmw.accounts.services.curators import CuratorService
from dmw.accounts.services.email_links import EmailTokenIssuer, WebAppLinks
from dmw.accounts.services.first_administrator import FirstAdministratorService
from dmw.accounts.services.installation import InstallationService
from dmw.accounts.services.installation_settings import (
    InstallationSettingsService,
    InstalledSettings,
)
from dmw.accounts.services.invitations import InvitationService
from dmw.accounts.services.legacy.access_control import LegacyAccessControl
from dmw.accounts.services.legacy.group_access import GroupAccess
from dmw.accounts.services.login_throttle import LoginBackoff, LoginThrottle
from dmw.accounts.services.members import MemberService
from dmw.accounts.services.onboarding import AccountOnboarding
from dmw.accounts.services.password_resets import PasswordResetService
from dmw.accounts.services.permission_groups.groups import PermissionGroupService
from dmw.accounts.services.permission_groups.lists import GroupListService
from dmw.accounts.services.permission_groups.members import GroupMemberService
from dmw.accounts.services.permission_groups.starter import StarterGroups
from dmw.accounts.services.permission_history import PermissionHistoryService
from dmw.accounts.services.permission_migration import PermissionMigration
from dmw.accounts.services.permission_reader import PermissionReader
from dmw.accounts.services.project_lifecycle import ProjectLifecycle
from dmw.accounts.services.project_settings import ProjectSettingsService
from dmw.accounts.services.projects import ProjectService
from dmw.accounts.services.registration import RegistrationService
from dmw.accounts.services.request_throttle import RequestThrottle
from dmw.accounts.services.rules_in_force import RulesInForce
from dmw.accounts.services.scoped_tokens import ScopedTokenService
from dmw.accounts.services.seed_accounts import SeedAccountService
from dmw.accounts.services.server_key_users import ServerKeyUsers
from dmw.accounts.services.sessions import PasswordIdentityProvider, SessionService
from dmw.accounts.services.user_preferences import UserPreferencesService
from dmw.accounts.services.users import UserAdministrationService
from dmw.accounts.services.v1_accounts_import import V1AccountsImport
from dmw.kernel.config import EmailSenderKind

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, EmailSender, OidcEngine
    from dmw.kernel.config import (
        AccountsSettings,
        ConnectorHubSettings,
        EmailSettings,
        LoginThrottlingSettings,
        MemberSuggestionSettings,
    )
    from dmw.kernel.events import EventBus
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.kernel.secret_vault import KeyVault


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
    seed_accounts: SeedAccountService
    v1_accounts: V1AccountsImport
    """Brings DMW v1's user accounts in, once (dmw.import_v1_accounts)."""
    preferences: UserPreferencesService
    """Each user's own view settings."""
    connector_setup_guide: ConnectorSetupGuideService
    """Each user's own guided connector setup state (onboarding.md OB-2)."""
    avatars: AvatarService
    """People's pictures (F14)."""
    projects: ProjectService
    project_lifecycle: ProjectLifecycle
    """Deleting, restoring and purging projects (F121, built provisionally)."""
    installation: InstallationService
    """The installation's own account and its project "DMW" (ADR-0037 D1, D5)."""
    members: MemberService
    curators: CuratorService
    access_lists: AccessListService
    """What the access screens read: each scope's list and a person's panel (revision 3)."""
    groups: PermissionGroupService
    """Groups as permission sets: make, change, remove them and set what each allows."""
    group_members: GroupMemberService
    group_lists: GroupListService
    """Each scope's order, and the installation groups projects include."""
    permission_history: PermissionHistoryService
    project_settings: ProjectSettingsService
    """The project's rules, with history and a reason per change (ST-1)."""
    permission_migration: PermissionMigration
    """From roles to groups as permission sets (permissions revision 3): the dry run and its
    proof. `can` still decides until the switch."""
    installation_settings: InstallationSettingsService
    """The installation's settings, with history and a reason per change (ST-1)."""
    server_key_users: ServerKeyUsers
    """Who may run agent turns on the server's paid API keys (MA-C4, built provisionally)."""
    registration: RegistrationService
    onboarding: AccountOnboarding
    """A new account's way to `active`: what it waits for, and its groups once there (F133)."""
    password_resets: PasswordResetService
    email_sender: EmailSender
    """The configured adapter; `RecordingEmailSender` keeps what it would have sent."""
    email_outbox: EmailOutbox
    """Sends in the background; wait for it at shutdown."""
    pairing_throttle: LoginThrottle
    """Per-client pairing attempts, isolated from login counts, with login backoff settings."""
    connector_pairing: ConnectorPairingService
    connector_authentication: ConnectorAuthenticationService
    scoped_tokens: ScopedTokenService
    connector_policy: ConnectorPolicy
    companion_identity: CompanionIdentityService
    """Which account each companion app's subject is (ADR-0024). Needs no engine."""
    companion_login: CompanionLoginService | None
    """The sign-in bridge's login and consent; None while no engine is configured."""
    external_connections: ExternalConnections
    """People's connections to outside services such as GitHub (ADR-0035, provisional)."""


def build_accounts_module(  # noqa: PLR0913 - collaborators by keyword
    connection: DatabaseConnection,
    settings: AccountsSettings,
    *,
    connector_hub: ConnectorHubSettings,
    clock: Clock,
    events: EventBus,
    email_sender: EmailSender | None = None,
    oidc_engine: OidcEngine | None = None,
    curatable_item_kinds: frozenset[ItemKindName],
    vault: KeyVault | None = None,
) -> AccountsModule:
    """The module over MongoDB. `connector_hub` holds the pairing and connector
    authentication settings (`[threads.connector_hub]`), which module A enforces; its
    public origin is also where mailed links point. Revoked connectors are announced on
    `events`. `email_sender` replaces the configured adapter (tests).
    `oidc_engine` replaces the configured Hydra adapter (tests). `curatable_item_kinds` are
    the kinds module B's items have (A never interprets them); a project's creator curates
    them where the installation's `creator_curates` is set. `vault` is the server's one
    secret vault; without it external connections are off."""
    storage = MongoAccountRecords(connection)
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
    installed = InstalledSettings(
        storage.permission_events, clock, InstallationSettings.from_configuration(settings)
    )
    rules = RulesInForce(storage.permission_events, clock, installed)
    group_access = GroupAccess(
        storage.groups, storage.group_members, storage.group_grants, storage.group_curations
    )
    reader = PermissionReader(storage)
    access = AccessControl(
        reader,
        projects=storage.projects,
        users=storage.users,
        curator_assignments=storage.curator_assignments,
    )
    legacy_access = LegacyAccessControl(
        storage.memberships,
        storage.curator_assignments,
        installed,
        rules,
        group_access,
        projects=storage.projects,
        users=storage.users,
    )
    history = PermissionHistoryService(storage=storage, access=access, clock=clock)
    curators = CuratorService(storage=storage, access=access, clock=clock, history=history)
    project_settings = ProjectSettingsService(
        storage=storage,
        access=access,
        history=history,
        installed=installed,
        rules=rules,
        reader=reader,
        curatable_kinds=curatable_item_kinds,
        events=events,
    )
    sender = email_sender if email_sender is not None else _configured_sender(settings.email)
    outbox = EmailOutbox(
        sender,
        installation_name=settings.email.installation_name,
        link_lifetime_minutes=settings.email_token_lifetime_minutes,
    )
    links = WebAppLinks(connector_hub.public_origin)
    issuer = EmailTokenIssuer(
        tokens=storage.email_tokens,
        clock=clock,
        lifetime=timedelta(minutes=settings.email_token_lifetime_minutes),
        links=links,
    )
    throttling = settings.request_throttling
    throttle = RequestThrottle(
        clock=clock,
        window=timedelta(minutes=throttling.window_minutes),
        per_subject=throttling.requests_per_email,
        per_address=throttling.requests_per_client_address,
    )
    onboarding = AccountOnboarding(
        storage=storage,
        installed=installed,
        clock=clock,
        approval=settings.sign_up.approval,
        outbox=outbox,
    )
    sessions = SessionService(
        sessions=storage.sessions,
        users=storage.users,
        password_provider=PasswordIdentityProvider(storage.users, hasher, onboarding),
        login_throttle=_login_throttle(settings.login_throttling, clock),
        clock=clock,
        lifetime=timedelta(minutes=settings.session_lifetime_minutes),
    )
    registration = RegistrationService(
        onboarding=onboarding,
        users=storage.users,
        hasher=hasher,
        policy=policy,
        clock=clock,
        issuer=issuer,
        outbox=outbox,
        throttle=throttle,
        mode=settings.self_registration,
        settings=settings.sign_up,
        history=history,
    )

    companion_identity = CompanionIdentityService(
        storage=storage,
        access=access,
        clock=clock,
        issuer=settings.companion_identity.issuer,
        apps=tuple(
            CompanionApp(
                app_id=CompanionAppId(app.app_id),
                client_id=app.client_id,
                scopes=app.scopes,
                roles=app.roles,
                service_token_sha256=app.service_token_sha256,
            )
            for app in settings.companion_identity.apps
        ),
    )
    engine = oidc_engine or (
        HydraEngine(settings.companion_identity.engine_admin_url)
        if settings.companion_identity.engine_admin_url
        else None
    )
    companion_login = (
        CompanionLoginService(
            engine=engine, identity=companion_identity, storage=storage, clock=clock
        )
        if engine is not None
        else None
    )
    starter = StarterGroups(
        storage=storage, clock=clock, history=history, curatable_kinds=curatable_item_kinds
    )
    projects = ProjectService(
        storage=storage,
        access=access,
        clock=clock,
        installed=installed,
        rules=project_settings,
        starter=starter,
        reader=reader,
    )
    installation = InstallationService(
        storage=storage, sessions=sessions, projects=projects, starter=starter, clock=clock
    )
    permission_migration = PermissionMigration(
        storage=storage,
        access=legacy_access,
        reader=reader,
        installed=installed,
        rules=rules,
        project_settings=project_settings,
        curatable_kinds=curatable_item_kinds,
        clock=clock,
    )
    preparation = _OneTimePreparation(
        storage,
        history,
        installed,
        project_settings,
        installation=installation,
        permission_migration=permission_migration,
    )
    connector_pairing = ConnectorPairingService(
        storage=storage,
        signatures=signatures,
        clock=clock,
        policy=connector_policy,
        events=events,
    )

    return AccountsModule(
        seed_accounts=SeedAccountService(storage.users, access, clock, history),
        v1_accounts=V1AccountsImport(users=storage.users, hasher=hasher, history=history),
        settings=settings,
        clock=clock,
        ensure_storage_ready=preparation.run,
        access=access,
        sessions=sessions,
        first_administrator=FirstAdministratorService(
            users=storage.users,
            hasher=hasher,
            policy=policy,
            clock=clock,
            configured_setup_token=settings.first_administrator_setup_token,
            history=history,
        ),
        invitations=InvitationService(
            storage=storage,
            access=access,
            hasher=hasher,
            policy=policy,
            clock=clock,
            lifetime=timedelta(hours=settings.invitation_lifetime_hours),
            registration=registration,
            history=history,
            onboarding=onboarding,
        ),
        users=UserAdministrationService(
            onboarding=onboarding,
            users=storage.users,
            sessions=sessions,
            access=access,
            outbox=outbox,
            links=links,
            history=history,
            companion_revoker=companion_login.user_disabled if companion_login else None,
        ),
        preferences=UserPreferencesService(users=storage.users),
        connector_setup_guide=ConnectorSetupGuideService(users=storage.users, clock=clock),
        avatars=AvatarService(avatars=storage.avatars, clock=clock),
        projects=projects,
        project_lifecycle=ProjectLifecycle(
            storage=storage,
            access=access,
            clock=clock,
            history=history,
            installed=installed,
            events=events,
        ),
        installation=installation,
        members=MemberService(
            storage=storage,
            access=access,
            clock=clock,
            history=history,
            onboarding=onboarding,
            suggestion_throttle=_suggestion_throttle(settings.member_suggestions, clock),
        ),
        curators=curators,
        access_lists=AccessListService(
            storage=storage, reader=reader, access=access, curatable_kinds=curatable_item_kinds
        ),
        groups=PermissionGroupService(
            storage=storage, reader=reader, access=access, clock=clock, history=history
        ),
        group_members=GroupMemberService(
            storage=storage, reader=reader, access=access, clock=clock, history=history
        ),
        group_lists=GroupListService(
            storage=storage, reader=reader, access=access, clock=clock, history=history
        ),
        permission_history=history,
        project_settings=project_settings,
        permission_migration=permission_migration,
        installation_settings=InstallationSettingsService(
            installed=installed,
            events=storage.permission_events,
            access=access,
            groups=storage.groups,
        ),
        server_key_users=ServerKeyUsers(
            users=storage.users, projects=storage.projects, access=access, reader=reader
        ),
        registration=registration,
        onboarding=onboarding,
        password_resets=PasswordResetService(
            users=storage.users,
            hasher=hasher,
            policy=policy,
            issuer=issuer,
            throttle=throttle,
            sessions=sessions,
            registration=registration,
            connectors=connector_pairing,
        ),
        email_sender=sender,
        email_outbox=outbox,
        pairing_throttle=_login_throttle(settings.login_throttling, clock),
        connector_pairing=connector_pairing,
        connector_authentication=ConnectorAuthenticationService(
            storage=storage, signatures=signatures, clock=clock, policy=connector_policy
        ),
        scoped_tokens=ScopedTokenService(storage=storage, clock=clock),
        connector_policy=connector_policy,
        companion_identity=companion_identity,
        companion_login=companion_login,
        external_connections=build_external_connections(
            settings.external_connections,
            public_origin=connector_hub.public_origin,
            vault=vault,
            records=storage.external_connections,
            access=access,
            users=storage.users,
            clock=clock,
        ),
    )


def _login_throttle(settings: LoginThrottlingSettings, clock: Clock) -> LoginThrottle:
    def backoff(free_failures: int) -> LoginBackoff:
        return LoginBackoff(
            free_failures=free_failures,
            initial=timedelta(seconds=settings.initial_backoff_seconds),
            maximum=timedelta(seconds=settings.maximum_backoff_seconds),
        )

    return LoginThrottle(
        clock=clock,
        window=timedelta(minutes=settings.window_minutes),
        per_email=backoff(settings.free_failures_per_email),
        per_address=backoff(settings.free_failures_per_client_address),
    )


def _suggestion_throttle(settings: MemberSuggestionSettings, clock: Clock) -> RequestThrottle:
    return RequestThrottle(
        clock=clock,
        window=timedelta(minutes=settings.window_minutes),
        per_subject=settings.requests_per_account,
        per_address=settings.requests_per_client_address,
    )


def _configured_sender(settings: EmailSettings) -> EmailSender:
    if settings.sender is EmailSenderKind.RESEND:
        return ResendEmailSender(settings)
    return RecordingEmailSender()


class _OneTimePreparation:
    """Indexes first (invariant 9), then the permission history of older records, the email
    proof it records and the project lifecycle lines a failed write left out (F121), then the
    first start's installation settings and the rules of projects older than rules (ST-1), then
    the installation's account and the move to groups as permission sets (permissions revision
    3), which refuses to write if anyone's access would change; all once. A failure is tried
    again by the next request."""

    __slots__ = (
        "_done",
        "_history",
        "_installation",
        "_installed",
        "_lock",
        "_permission_migration",
        "_project_settings",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - the steps it runs, by service
        self,
        storage: AccountRecords,
        history: PermissionHistoryService,
        installed: InstalledSettings,
        project_settings: ProjectSettingsService,
        *,
        installation: InstallationService,
        permission_migration: PermissionMigration,
    ) -> None:
        self._storage = storage
        self._history = history
        self._installed = installed
        self._project_settings = project_settings
        self._installation = installation
        self._permission_migration = permission_migration
        self._lock = asyncio.Lock()
        self._done = False

    async def run(self) -> None:
        if self._done:
            return
        async with self._lock:
            # Another request may have finished it while this one waited for the lock.
            if not self._done:
                await self._storage.ensure_ready()
                await self._history.reconstruct_if_empty()
                await self._history.backfill_email_proof()
                await self._history.reconcile_project_lifecycles()
                await self._installed.record_first_start()
                await self._project_settings.record_older_projects()
                await self._installation.account()
                await self._permission_migration.apply()
                self._done = True
