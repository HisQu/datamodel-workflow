"""Server keys and key-use grants, and one server host per active grant (ADR-0023).

Built provisionally, awaiting acceptance of ADR-0023: it decides who may run model turns
on the installation's keys. The API layer checks that the actor is an account
administrator (`Action.MANAGE_SERVER_KEYS`) before calling the writes here.

Without a readable key-encryption key or a GTA command, server keys are off: listing
works, writes raise `DEPENDENCY_UNAVAILABLE`, and the rest of the server runs.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
import tempfile
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, generate_uuid7
from dmw.kernel.persistence.documents import InsertOutcome
from dmw.kernel.structured_logging import log_fields
from dmw.threads.connector_hub.protocol.capabilities import ApiKind
from dmw.threads.server_host.device_keys import DeviceKey
from dmw.threads.server_host.grants import (
    Budget,
    GrantEvent,
    GrantKind,
    GrantState,
    KeyState,
    budget_period,
    offered_routes,
)
from dmw.threads.server_host.gta_client import GtaCallError, GtaGateway, GtaRoute
from dmw.threads.server_host.host import ServerHost
from dmw.threads.server_host.records import (
    GrantRecords,
    ServerKeyRecords,
    StoredGrant,
    StoredSealed,
    StoredServerKey,
    StoredUsage,
)
from dmw.threads.server_host.report import (
    GTA_PROVIDERS,
    capability_report,
    listed_models_and_facts,
)
from dmw.threads.server_host.turns import ServerTurnRunner, TurnPolicy
from dmw.threads.server_host.vault import (
    KeyVault,
    device_key_associated_data,
    server_key_associated_data,
)

if TYPE_CHECKING:
    import uuid
    from collections.abc import Callable
    from datetime import datetime

    from pydantic import SecretStr

    from dmw.kernel.config import ServerKeysSettings
    from dmw.kernel.ids import UserId
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.connector_hub.hub import ConnectorHub
    from dmw.threads.connector_hub.protocol.capabilities import CapabilityReport
    from dmw.threads.server_host.ports import ServerHostAccounts

_logger: Final = logging.getLogger(__name__)
SERVER_HOST_LABEL: Final = "DMW server"
SYNC_INTERVAL_SECONDS: Final = 30.0
"""How often hosts are matched to grants, so an expired grant's host goes offline."""


@dataclass(frozen=True, slots=True, kw_only=True)
class GrantTermsRequest:
    """What an administrator sets on a grant; `None` routes: every route."""

    routes: list[str] | None
    budget: Budget
    expires_at: datetime | None


def _not_found(*, kind: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND, f"No {kind} has this ID.", details={"resource_kind": kind}
    )


def _conflict() -> DmwError:
    return DmwError(
        ErrorCode.ILLEGAL_STATE_TRANSITION, "The record changed meanwhile; load it again."
    )


def key_fingerprint(api_key: str) -> str:
    """Names a key for GTA's capability cache without revealing it: one-way, 128 bits."""
    digest = hashlib.sha256(f"dmw-server/gta-key\0{api_key}".encode()).hexdigest()[:32]
    return f"sha256:{digest}"


@final
class ServerKeys:
    __slots__ = (
        "_accounts",
        "_active_keys",
        "_candidates",
        "_gateway",
        "_grants",
        "_hosts",
        "_hub",
        "_keys",
        "_now",
        "_off_reason",
        "_open_grants",
        "_runner",
        "_settings",
        "_vault",
        "_version",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        connection: DatabaseConnection,
        settings: ServerKeysSettings,
        *,
        hub: ConnectorHub,
        accounts: ServerHostAccounts,
        server_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._settings = settings
        self._hub = hub
        self._accounts = accounts
        self._version = server_version
        self._now = now
        self._keys = ServerKeyRecords(connection)
        self._grants = GrantRecords(connection)
        self._active_keys: dict[str, StoredServerKey] = {}
        self._open_grants: dict[uuid.UUID, StoredGrant] = {}
        self._candidates: dict[str, GtaRoute] = {}
        self._hosts: dict[uuid.UUID, ServerHost] = {}
        self._vault, self._off_reason = _open_vault(settings)
        cache = settings.gta_cache_directory or str(Path(tempfile.gettempdir()) / "dmw-server-gta")
        self._gateway = GtaGateway(
            settings.gta_command,
            cache_directory=Path(cache),
            routes=self._gta_routes,
            idle_stop_seconds=settings.idle_stop_seconds,
        )
        self._runner = (
            ServerTurnRunner(
                gateway=self._gateway,
                vault=self._vault,
                keys=self._keys,
                grants=self._grants,
                policy=TurnPolicy(
                    mcp_url=settings.mcp_url or None,
                    unknown_usage_tokens_per_call=settings.unknown_usage_tokens_per_call,
                ),
                now=now,
            )
            if self._vault is not None
            else None
        )

    @property
    def available(self) -> bool:
        return self._vault is not None

    @property
    def off_reason(self) -> str | None:
        return self._off_reason

    @property
    def gta_process_id(self) -> int | None:
        """The running GTA sidecar, for diagnostics and memory measurement."""
        return self._gateway.process_id

    def host_online(self, grant_id: uuid.UUID) -> bool:
        host = self._hosts.get(grant_id)
        return host is not None and host.online

    async def ensure_storage_ready(self) -> None:
        await self._keys.ensure_indexes()
        await self._grants.ensure_indexes()

    # ------------------------------------------------------------ hosts

    async def run(self, stop: asyncio.Event) -> None:
        """Keep one host online per active grant until `stop` is set."""
        while not stop.is_set():
            try:
                await self.sync_hosts()
            except DmwError as error:
                _logger.warning(
                    "Server hosts could not be matched to grants; trying again",
                    extra=log_fields(error_code=error.code.identifier),
                )
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=SYNC_INTERVAL_SECONDS)

    async def sync_hosts(self) -> None:
        """Start a host for every active, unexpired grant; stop the others; report again."""
        if self._runner is None:
            return
        self._active_keys = {
            key.route_id: key for key in await self._keys.list_all() if key.state is KeyState.ACTIVE
        }
        now = self._now()
        self._open_grants = {
            grant.grant_id: grant
            for grant in await self._grants.list_open()
            if grant.state is GrantState.ACTIVE
            and (grant.expires_at is None or grant.expires_at > now)
        }
        for grant_id in [grant_id for grant_id in self._hosts if grant_id not in self._open_grants]:
            await self._hosts.pop(grant_id).stop()
        for grant in self._open_grants.values():
            host = self._hosts.get(grant.grant_id)
            if host is not None and host.online:
                await host.report_changed()
                continue
            if host is not None:
                await host.stop()
            host = self._new_host(grant)
            self._hosts[grant.grant_id] = host
            host.start()

    async def close(self) -> None:
        for host in self._hosts.values():
            await host.stop()
        self._hosts.clear()
        await self._gateway.close()

    def _new_host(self, grant: StoredGrant) -> ServerHost:
        vault, runner = self._require()
        connector_id = ConnectorId(grant.connector_id)
        private = vault.open(
            grant.device_key.sealed(), device_key_associated_data(str(connector_id))
        )
        return ServerHost(
            grant_id=grant.grant_id,
            connector_id=connector_id,
            device_key=DeviceKey(private=private, public=grant.device_public_key),
            hub=self._hub,
            runner=runner,
            report=lambda: self._report(grant.grant_id),
            authentication_message=self._accounts.authentication_message,
            version=self._version,
            now=self._now,
        )

    def _report(self, grant_id: uuid.UUID) -> CapabilityReport:
        grant = self._open_grants.get(grant_id)
        keys = list(self._active_keys.values())
        covered = (
            set(offered_routes(grant.terms(), [key.terms() for key in keys]))
            if grant is not None
            else set()
        )
        return capability_report(
            [key for key in keys if key.route_id in covered],
            server_version=self._version,
            maximum_concurrent_turns=self._settings.maximum_concurrent_turns,
        )

    def _gta_routes(self) -> list[GtaRoute]:
        routes = {
            key.route_id: GtaRoute(
                route_id=key.route_id,
                provider=GTA_PROVIDERS[ApiKind(key.api)],
                base_url=key.base_url,
                key_fingerprint=key.key_fingerprint,
            )
            for key in self._active_keys.values()
        }
        return sorted({**routes, **self._candidates}.values(), key=lambda route: route.route_id)

    def _require(self) -> tuple[KeyVault, ServerTurnRunner]:
        if self._vault is None or self._runner is None:
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                f"Server keys are off: {self._off_reason}.",
                details={"setting": "threads.server_keys"},
            )
        return self._vault, self._runner

    # ------------------------------------------------------------ keys

    async def list_keys(self) -> list[StoredServerKey]:
        return await self._keys.list_all()

    async def add_key(  # noqa: PLR0913 - the fields of one key
        self,
        *,
        added_by: UserId,
        route_id: str,
        api: ApiKind,
        base_url: str | None,
        trial_allowed: bool,
        api_key: SecretStr,
    ) -> StoredServerKey:
        """Store a key once GTA's model listing with it succeeded (PR-2)."""
        vault, _ = self._require()
        if await self._keys.active_by_route(route_id) is not None:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "An active server key has this route name; revoke it first.",
                details={"route_id": route_id},
            )
        if (api is ApiKind.OPENAI_COMPATIBLE) != (base_url is not None):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "An OpenAI-compatible key needs a base URL; the others take none.",
                details={"field": "base_url"},
            )
        secret = api_key.get_secret_value()
        fingerprint = key_fingerprint(secret)
        self._candidates[route_id] = GtaRoute(
            route_id=route_id,
            provider=GTA_PROVIDERS[api],
            base_url=base_url,
            key_fingerprint=fingerprint,
        )
        try:
            discovered = await self._gateway.call(
                "capabilities.discover",
                {"route_id": route_id, "force": True, "credentials": {"api_key": secret}},
                timeout_seconds=self._settings.request_timeout_seconds,
            )
        except GtaCallError as error:
            raise DmwError(
                ErrorCode.PROVIDER_AUTHENTICATION_FAILED
                if error.gta_code == "authentication"
                else ErrorCode.PROVIDER_REQUEST_FAILED,
                f"The provider did not list models with this key ({error.gta_code}).",
                details={"gta_code": error.gta_code},
            ) from None
        finally:
            self._candidates.pop(route_id, None)
        key_id, now = generate_uuid7(), self._now()
        models, facts = listed_models_and_facts(route_id, discovered, now)
        stored = StoredServerKey(
            key_id=key_id,
            route_id=route_id,
            api=api.value,
            base_url=base_url,
            trial_allowed=trial_allowed,
            models=models,
            facts=facts,
            hint=secret[-4:],
            key_fingerprint=fingerprint,
            sealed=StoredSealed.of(vault.seal(secret, server_key_associated_data(str(key_id)))),
            state=KeyState.ACTIVE,
            added_by=added_by.value,
            added_at=now,
            revoked_at=None,
        )
        del secret
        if await self._keys.insert(stored) is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "An active server key has this route name.",
                details={"route_id": route_id},
            )
        await self.sync_hosts()
        return stored

    async def revoke_key(self, key_id: uuid.UUID) -> StoredServerKey:
        key = await self._keys.find(key_id)
        if key is None:
            raise _not_found(kind="server_key")
        if not await self._keys.revoke(key, self._now()):
            raise _conflict()
        await self.sync_hosts()
        revoked = await self._keys.find(key_id)
        if revoked is None:
            raise _not_found(kind="server_key")
        return revoked

    # ------------------------------------------------------------ grants

    async def list_grants(self) -> list[StoredGrant]:
        return await self._grants.list_all()

    async def issue_grant(
        self, *, issued_by: UserId, user_id: UserId, kind: GrantKind, terms: GrantTermsRequest
    ) -> StoredGrant:
        """Grant a user key use and pair their server host."""
        vault, _ = self._require()
        terms = self._with_trial_defaults(kind, terms)
        device_key = DeviceKey.generate()
        connector_id = await self._accounts.pair_server_host(
            user_id, public_key=device_key.public, label=SERVER_HOST_LABEL, version=self._version
        )
        now = self._now()
        grant = StoredGrant(
            grant_id=generate_uuid7(),
            user_id=user_id.value,
            kind=kind,
            state=GrantState.ACTIVE,
            routes=terms.routes,
            budget_calls=terms.budget.calls,
            budget_tokens=terms.budget.tokens,
            expires_at=terms.expires_at,
            connector_id=connector_id.value,
            device_key=StoredSealed.of(
                vault.seal(device_key.private, device_key_associated_data(str(connector_id)))
            ),
            device_public_key=device_key.public,
            usage=StoredUsage(
                period=budget_period(kind, now), used_calls=0, used_tokens=0, reserved_calls=0
            ),
            issued_by=issued_by.value,
            issued_at=now,
            updated_at=now,
            revision=1,
        )
        if await self._grants.insert(grant) is InsertOutcome.DUPLICATE_KEY:
            await self._accounts.revoke_server_host(connector_id, revoked_by=issued_by)
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "This user has a grant already; change it instead.",
                details={"user_id": str(user_id)},
            )
        await self.sync_hosts()
        return grant

    async def change_grant(self, grant_id: uuid.UUID, terms: GrantTermsRequest) -> StoredGrant:
        grant = await self._open_grant(grant_id)
        terms = self._with_trial_defaults(grant.kind, terms)
        changed = await self._grants.change_terms(
            grant,
            routes=terms.routes,
            budget=terms.budget,
            expires_at=terms.expires_at,
            now=self._now(),
        )
        if changed is None:
            raise _conflict()
        await self.sync_hosts()
        return changed

    async def move_grant(
        self, grant_id: uuid.UUID, event: GrantEvent, *, actor: UserId
    ) -> StoredGrant:
        """Suspend, resume or revoke; revoking also revokes the user's server host."""
        grant = await self._open_grant(grant_id)
        moved = await self._grants.transition(grant, event, self._now())
        if moved is None:
            raise _conflict()
        if moved.state is GrantState.REVOKED:
            await self._accounts.revoke_server_host(
                ConnectorId(moved.connector_id), revoked_by=actor
            )
        await self.sync_hosts()
        return moved

    async def _open_grant(self, grant_id: uuid.UUID) -> StoredGrant:
        grant = await self._grants.find(grant_id)
        if grant is None:
            raise _not_found(kind="server_key_grant")
        return grant

    def _with_trial_defaults(self, kind: GrantKind, terms: GrantTermsRequest) -> GrantTermsRequest:
        """A trial needs an expiry and a budget: the configured ones where none is given."""
        if kind is GrantKind.STANDARD:
            return terms
        trial = self._settings.trial
        return GrantTermsRequest(
            routes=terms.routes,
            budget=Budget(
                calls=terms.budget.calls if terms.budget.calls is not None else trial.calls,
                tokens=terms.budget.tokens if terms.budget.tokens is not None else trial.tokens,
            ),
            expires_at=terms.expires_at or self._now() + timedelta(days=trial.days),
        )


def _open_vault(settings: ServerKeysSettings) -> tuple[KeyVault | None, str | None]:
    if not settings.key_encryption_key_file:
        return None, "no key-encryption key file is configured"
    if not settings.gta_command:
        return None, "no GTA command is configured"
    try:
        vault = KeyVault.from_files(
            Path(settings.key_encryption_key_file),
            [Path(path) for path in settings.previous_key_encryption_key_files],
        )
    except DmwError:
        _logger.warning("Server keys are off: the key-encryption key file cannot be read")
        return None, "the key-encryption key file cannot be read"
    return vault, None
