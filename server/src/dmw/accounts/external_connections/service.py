"""`ExternalConnectionService`: a person's own connections to outside services (ADR-0035).

Connect (authorization code flow with PKCE and a one-time `state` bound to the person),
disconnect (local stop first, then the provider), the check a Cloud import makes before it
asks for a connection, and binding one repository to one project's source. Every use case
takes the acting `Principal`; a person sees and changes only their own connections.
Project-owned grants are a seam: refused until Johannes decides (ADR-0035 D3).
"""

from __future__ import annotations

import asyncio
import hashlib
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.external_connections import oauth
from dmw.accounts.external_connections.credentials import (
    provider_display_name,
    repository_not_granted,
)
from dmw.accounts.external_connections.leases import publicly_visible
from dmw.accounts.external_connections.model import (
    BindingState,
    ConnectAttempt,
    ConnectionOwnerKind,
    ExternalConnection,
    ExternalConnectionId,
    ExternalConnectionState,
    RemoteRevocation,
    RepositoryBinding,
    RepositoryBindingId,
)
from dmw.accounts.external_connections.provider_port import GrantRefusedError
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from datetime import timedelta

    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.external_connections.credentials import ConnectionCredentials
    from dmw.accounts.external_connections.model import (
        AuthorizedAccount,
        ProviderOff,
        RepositoryFacts,
        RepositoryLocator,
        StoredConnection,
        TokenSet,
    )
    from dmw.accounts.external_connections.provider_port import ExternalProvider
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.kernel.ids import ProjectId

_RETURN_PATH: Final = re.compile(r"^/(?![/\\])[^\s\\]{0,500}$")

REPOSITORY_CHECK_SECONDS: Final = 60.0
"""How long the check of a Cloud import's address may take: well under the 120 s the web
container waits on /api/ (frontend/nginx.conf), so the person gets the check's own answer, not
the proxy's (live, 30 Nov). A provider call it waits on is bounded by its own timeout."""


@dataclass(frozen=True, slots=True)
class ProviderSlot:
    """A provider the installation knows: its adapter, or why it is off. `locate` works
    either way, so a Cloud import can say "not configured" for a provider's address."""

    kind: str
    locate: Callable[[str], RepositoryLocator | None]
    provider: ExternalProvider | None
    off: ProviderOff | None


@dataclass(frozen=True, slots=True)
class ProviderStatus:
    kind: str
    off: ProviderOff | None
    connection: ExternalConnection | None
    installation_url: str | None


class RepositoryCheckOutcome(StrEnum):
    PUBLIC = "public"
    """Fetched without credentials, as before; also every address of another host."""
    READY = "ready"
    """Private, and the person's connection can read it: import with the connection."""
    CONNECT = "connect"
    """Not visible without credentials, and the person has no connection yet."""
    RECONNECT = "reconnect"
    """The person's connection needs to be made again."""
    NOT_VISIBLE = "not_visible"
    """Connected, but DMW's App cannot see it: install the App there, or check the address."""
    NOT_CONFIGURED = "not_configured"
    """A provider's address, but its connection is off; only a public repository works."""


@dataclass(frozen=True, slots=True)
class RepositoryCheck:
    outcome: RepositoryCheckOutcome
    provider_kind: str | None
    connection_id: ExternalConnectionId | None
    repository: str | None
    installation_url: str | None


def _state_digest(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


def _attempt_associated_data(digest: str) -> str:
    return f"dmw-external-connect-attempt/1|{digest}"


@final
class ExternalConnectionService:
    __slots__ = (
        "_access",
        "_attempt_lifetime",
        "_callback_url",
        "_clock",
        "_credentials",
        "_records",
        "_repository_check_seconds",
        "_slots",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        slots: Mapping[str, ProviderSlot],
        records: ExternalConnectionRecords,
        credentials: ConnectionCredentials | None,
        access: AccessControl,
        clock: Clock,
        callback_url: Callable[[str], str],
        attempt_lifetime: timedelta,
        repository_check_seconds: float = REPOSITORY_CHECK_SECONDS,
    ) -> None:
        self._repository_check_seconds = repository_check_seconds
        self._slots = slots
        self._records = records
        self._credentials = credentials
        self._access = access
        self._clock = clock
        self._callback_url = callback_url
        self._attempt_lifetime = attempt_lifetime

    # ------------------------------------------------------------ a person's connections

    async def overview(self, principal: Principal) -> list[ProviderStatus]:
        statuses: list[ProviderStatus] = []
        for slot in self._slots.values():
            provider = slot.provider
            stored = (
                None
                if provider is None
                else await self._records.connection_of(provider.instance, principal.user_id)
            )
            statuses.append(
                ProviderStatus(
                    kind=slot.kind,
                    off=slot.off,
                    connection=None if stored is None else stored.connection,
                    installation_url=None
                    if provider is None
                    else await provider.installation_url(),
                )
            )
        return statuses

    async def begin_connect(self, principal: Principal, kind: str, *, return_to: str) -> str:
        """Where to send the person's browser. Their return path is kept for afterwards."""
        provider, credentials = self._available(kind)
        if not _RETURN_PATH.fullmatch(return_to):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The return address is a path of this web app.",
                details={"field": "return_to", "rule": "web_app_path"},
            )
        state = oauth.new_state()
        code_verifier = oauth.new_code_verifier()
        digest = _state_digest(state)
        await self._records.insert_attempt(
            ConnectAttempt(
                digest=digest,
                actor=principal.user_id,
                provider_kind=kind,
                code_verifier=credentials.vault.seal(
                    code_verifier, _attempt_associated_data(digest)
                ),
                return_to=return_to,
                expires_at=self._clock.now() + self._attempt_lifetime,
            )
        )
        return provider.authorization_url(
            state=state, code_verifier=code_verifier, redirect_uri=self._callback_url(kind)
        )

    async def complete_connect(
        self, principal: Principal, kind: str, *, state: str, code: str
    ) -> str:
        """Store the connection the provider granted; returns the path to go back to."""
        provider, credentials = self._available(kind)
        digest = _state_digest(state)
        attempt = await self._records.consume_attempt(digest)
        if (
            attempt is None
            or attempt.actor != principal.user_id
            or attempt.provider_kind != kind
            or attempt.expires_at <= self._clock.now()
        ):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "This connection attempt is unknown, used or expired; start it again.",
                details={"field": "state", "rule": "one_time"},
            )
        code_verifier = credentials.vault.open(
            attempt.code_verifier, _attempt_associated_data(digest)
        )
        try:
            authorized = await provider.complete_authorization(
                code=code, code_verifier=code_verifier, redirect_uri=self._callback_url(kind)
            )
        except GrantRefusedError:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"{provider_display_name(kind)} did not accept this authorization; connect again.",
                details={"field": "code", "rule": "accepted"},
            ) from None
        await self._store(principal, provider, credentials, authorized)
        return attempt.return_to

    async def disconnect(
        self, principal: Principal, connection_id: ExternalConnectionId
    ) -> RemoteRevocation:
        """Stop the connection here at once, then withdraw it at the provider. The
        provider's answer is recorded apart; a failure there does not undo the stop."""
        stored = await self._own(principal, connection_id)
        slot = self._slots.get(stored.connection.provider_kind)
        if self._credentials is None:
            raise _off(stored.connection.provider_kind, "vault_off")
        return await self._credentials.disconnect(
            stored.connection.id, None if slot is None else slot.provider
        )

    # ------------------------------------------------------------ Cloud import

    async def check_repository(self, principal: Principal, remote: str) -> RepositoryCheck:
        """What a Cloud import of `remote` needs from this person, asked before importing;
        `DEPENDENCY_UNAVAILABLE` (reason `timeout`) if that takes longer than the check may."""
        for slot in self._slots.values():
            repository = slot.locate(remote)
            if repository is None:
                continue
            provider = slot.provider
            if provider is None or self._credentials is None:
                return RepositoryCheck(
                    RepositoryCheckOutcome.NOT_CONFIGURED, slot.kind, None, None, None
                )
            # The answer does not wait for work the connection's lock runs to its end (`use`):
            # at the deadline the check stops waiting and is cancelled; such work finishes alone.
            check = asyncio.ensure_future(self._check(principal, provider, repository))
            try:
                async with asyncio.timeout(self._repository_check_seconds):
                    return await asyncio.shield(check)
            except TimeoutError:
                name = provider_display_name(slot.kind)
                raise DmwError(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    f"Checking this address took longer than "
                    f"{self._repository_check_seconds:.0f} seconds: {name} was slow to answer, "
                    f"or your connection to {name} was busy fetching. Try again in a minute.",
                    details={
                        "provider": slot.kind,
                        "reason": "timeout",
                        "limit_seconds": self._repository_check_seconds,
                    },
                ) from None
            finally:
                if not check.done():
                    check.cancel()
                    check.add_done_callback(_retrieved)
        return RepositoryCheck(RepositoryCheckOutcome.PUBLIC, None, None, None, None)

    async def bind_repository(
        self,
        principal: Principal,
        connection_id: ExternalConnectionId,
        *,
        project_id: ProjectId,
        remote: str,
    ) -> RepositoryBindingId:
        """Let the project's new source read `remote` through the person's connection. The
        person consents here to copying it for the project's members; they must manage
        the project's curators, as for any Cloud import (content.md D-18)."""
        await self._access.require(principal, Action.MANAGE_CURATORS, ProjectResource(project_id))
        stored = await self._own(principal, connection_id)
        connection = stored.connection
        provider, credentials = self._available(connection.provider_kind)
        repository = provider.locate(remote)
        if repository is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"This address is not a repository on {provider_display_name(provider.kind)}.",
                details={"field": "remote", "rule": "provider_repository"},
            )

        async def visible_and_installed(
            current: StoredConnection, tokens: TokenSet
        ) -> tuple[ExternalConnection, RepositoryFacts]:
            facts = await credentials.inspect(current, provider, repository, tokens)
            if facts is None:
                raise repository_not_granted(provider.kind, repository.full_name)
            # Fails now, not at the first fetch, if the App is not installed on it.
            await provider.repository_access(repository, facts.repository_id)
            return current.connection, facts

        seen, facts = await credentials.use(connection.id, provider, visible_and_installed)
        binding = RepositoryBinding(
            id=RepositoryBindingId.generate(),
            connection_id=connection.id,
            project_id=project_id,
            repository=repository,
            repository_id=facts.repository_id,
            consented_by=principal.user_id,
            consented_at=self._clock.now(),
            state=BindingState.ACTIVE,
        )
        # Stored only if no revocation or account switch came between the checks and now.
        await credentials.insert_binding(seen, binding)
        return binding.id

    async def release_binding(self, binding_id: RepositoryBindingId) -> None:
        """Stop a binding whose source was not created after all, or is gone."""
        binding = await self._records.binding(binding_id)
        if binding is None or binding.state is not BindingState.ACTIVE:
            return
        stored = await self._records.connection(binding.connection_id)
        slot = None if stored is None else self._slots.get(stored.connection.provider_kind)
        if self._credentials is not None:
            async with self._credentials.lock(binding.connection_id):
                await self._credentials.stop_bindings(
                    [binding], None if slot is None else slot.provider
                )

    # ------------------------------------------------------------ helpers

    async def _check(
        self, principal: Principal, provider: ExternalProvider, repository: RepositoryLocator
    ) -> RepositoryCheck:
        stored = await self._records.connection_of(provider.instance, principal.user_id)
        outcome, connection_id = await self._seen_through(stored, provider, repository)
        if outcome is None:
            outcome, connection_id = await self._seen_without(stored, provider, repository)
        needs_app = outcome in {RepositoryCheckOutcome.CONNECT, RepositoryCheckOutcome.NOT_VISIBLE}
        return RepositoryCheck(
            outcome,
            provider.kind,
            connection_id,
            repository.full_name,
            await provider.installation_url() if needs_app else None,
        )

    async def _seen_through(
        self,
        stored: StoredConnection | None,
        provider: ExternalProvider,
        repository: RepositoryLocator,
    ) -> tuple[RepositoryCheckOutcome | None, ExternalConnectionId | None]:
        """What the person's active connection sees; `None` if it sees nothing."""
        if stored is None or stored.connection.state is not ExternalConnectionState.ACTIVE:
            return None, None
        try:
            credentials = self._require_credentials(provider.kind)
            facts = await credentials.use(
                stored.connection.id,
                provider,
                lambda current, tokens: credentials.inspect(current, provider, repository, tokens),
            )
        except DmwError as error:
            if error.code is not ErrorCode.PERMISSION_DENIED:
                raise
            return RepositoryCheckOutcome.RECONNECT, stored.connection.id
        if facts is None:
            return None, None
        if not facts.private:
            return RepositoryCheckOutcome.PUBLIC, None
        return RepositoryCheckOutcome.READY, stored.connection.id

    async def _seen_without(
        self,
        stored: StoredConnection | None,
        provider: ExternalProvider,
        repository: RepositoryLocator,
    ) -> tuple[RepositoryCheckOutcome, ExternalConnectionId | None]:
        if await publicly_visible(provider, repository):
            return RepositoryCheckOutcome.PUBLIC, None
        current = None if stored is None else await self._records.connection(stored.connection.id)
        if current is None or current.connection.state is ExternalConnectionState.REVOKED:
            return RepositoryCheckOutcome.CONNECT, None
        if current.connection.state is ExternalConnectionState.NEEDS_RECONNECT:
            return RepositoryCheckOutcome.RECONNECT, current.connection.id
        return RepositoryCheckOutcome.NOT_VISIBLE, current.connection.id

    def _require_credentials(self, kind: str) -> ConnectionCredentials:
        if self._credentials is None:
            raise _off(kind, "vault_off")
        return self._credentials

    def _available(self, kind: str) -> tuple[ExternalProvider, ConnectionCredentials]:
        slot = self._slots.get(kind)
        if slot is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "There is no such external provider.",
                details={"resource_kind": "external_provider"},
            )
        if slot.provider is None or self._credentials is None:
            off = slot.off.value if slot.off is not None else "vault_off"
            raise _off(kind, off)
        return slot.provider, self._credentials

    async def _own(
        self, principal: Principal, connection_id: ExternalConnectionId
    ) -> StoredConnection:
        stored = await self._records.connection(connection_id)
        if (
            stored is None
            or stored.connection.owner_kind is not ConnectionOwnerKind.PERSON
            or stored.connection.owner_user_id != principal.user_id
        ):
            # Another person's connection, or a project's (ADR-0035 D3: not built), is
            # reported as missing, so its existence is not revealed.
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "There is no such connection of yours.",
                details={"resource_kind": "external_connection"},
            )
        return stored

    async def _store(
        self,
        principal: Principal,
        provider: ExternalProvider,
        credentials: ConnectionCredentials,
        authorized: AuthorizedAccount,
    ) -> None:
        now = self._clock.now()
        existing = await self._records.connection_of(provider.instance, principal.user_id)
        if existing is None:
            connection = ExternalConnection(
                id=ExternalConnectionId.generate(),
                provider_kind=provider.kind,
                provider_instance=provider.instance,
                owner_kind=ConnectionOwnerKind.PERSON,
                owner_user_id=principal.user_id,
                account=authorized.account,
                state=ExternalConnectionState.ACTIVE,
                revision=0,
                generation=0,
                connected_at=now,
                access_expires_at=None,
                refresh_expires_at=None,
                remote_revocation=None,
            )
            sealed = credentials.seal(connection.id, authorized.tokens)
            if await self._records.insert_connection(connection, sealed, now=now):
                return
            existing = await self._records.connection_of(provider.instance, principal.user_id)
            if existing is None:
                raise DmwError(ErrorCode.INTERNAL_ERROR, "A new connection could not be stored.")
        if not await credentials.reconnect(existing.connection, authorized, provider):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Your connection changed meanwhile; connect again.",
                details={"field": "state", "rule": "current"},
            )


def _retrieved(task: asyncio.Future[RepositoryCheck]) -> None:
    """Read the outcome of a check nobody waits for any more, so it is not reported unread."""
    if not task.cancelled():
        task.exception()


def _off(kind: str, reason: str) -> DmwError:
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        f"{provider_display_name(kind)} connection not configured.",
        details={"provider": kind, "reason": reason},
    )
