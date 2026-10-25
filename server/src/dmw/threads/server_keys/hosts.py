"""The state server keys share, and one server host per active grant, kept in step (ADR-0023)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, ThreadId
from dmw.kernel.structured_logging import log_fields
from dmw.threads.protocol.capabilities import ApiKind
from dmw.threads.server_keys.device_keys import DeviceKey
from dmw.threads.server_keys.grants import GrantState, KeyState, offered_routes
from dmw.threads.server_keys.gta_client import GtaGateway, GtaRoute
from dmw.threads.server_keys.parties import turn_parties
from dmw.threads.server_keys.records import (
    GrantRecords,
    ServerKeyRecords,
    StoredGrant,
    StoredServerKey,
)
from dmw.threads.server_keys.report import GTA_PROVIDERS, capability_report
from dmw.threads.server_keys.server_host import ServerHost
from dmw.threads.server_keys.turns import ServerTurnRunner, TurnPolicy
from dmw.threads.server_keys.vault import KeyVault, device_key_associated_data

if TYPE_CHECKING:
    import uuid
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.config import ServerKeysSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.module import ThreadsModule
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.protocol.turns import TurnStart
    from dmw.threads.server_keys.grants import TurnParties
    from dmw.threads.server_keys.ports import ServerHostAccounts

_logger: Final = logging.getLogger(__name__)
SYNC_INTERVAL_SECONDS: Final = 30.0
"""How often hosts are matched to grants, so an expired grant's host goes offline."""


class ServerKeyHosts:
    __slots__ = (
        "_accounts",
        "_active_keys",
        "_candidates",
        "_gateway",
        "_grants",
        "_hosts",
        "_keys",
        "_now",
        "_off_reason",
        "_open_grants",
        "_runner",
        "_settings",
        "_threads",
        "_vault",
        "_version",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        connection: DatabaseConnection,
        settings: ServerKeysSettings,
        *,
        threads: ThreadsModule,
        accounts: ServerHostAccounts,
        server_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._settings = settings
        self._threads = threads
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
            gta_command(settings),
            cache_directory=Path(cache),
            routes=self._gta_routes,
            idle_stop_seconds=settings.idle_stop_seconds,
            start_timeout_seconds=settings.start_timeout_seconds,
        )
        self._runner = (
            ServerTurnRunner(
                gateway=self._gateway,
                vault=self._vault,
                keys=self._keys,
                grants=self._grants,
                parties=self._turn_parties,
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
            if grant.connector_id is None:
                continue  # the pool hosts nothing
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
        # Every grant of a user has a host; the pool, which has none, is skipped above.
        assert grant.connector_id is not None  # noqa: S101
        assert grant.device_key is not None  # noqa: S101
        assert grant.device_public_key is not None  # noqa: S101
        connector_id = ConnectorId(grant.connector_id)
        private = vault.open(
            grant.device_key.sealed(), device_key_associated_data(str(connector_id))
        )
        return ServerHost(
            connector_id=connector_id,
            device_key=DeviceKey(private=private, public=grant.device_public_key),
            hub=self._threads.connector_hub,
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

    async def _turn_parties(self, turn: TurnStart) -> TurnParties:
        return await turn_parties(
            self._threads.storage.entries,
            self,
            ThreadId.parse(turn.thread_id),
            turn.request_entry_number,
        )

    async def host_and_opt_in(self, thread_id: ThreadId) -> tuple[str, bool]:
        view = (await self._threads.runner.load(thread_id)).view
        return view.host, view.settings.host_pays_server_keys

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


def gta_command(settings: ServerKeysSettings) -> tuple[str, ...]:
    """The configured command, or the pinned GTA through `uv tool run`, which installs it
    once into uv's cache, as the connector installs its pin (ADR-0020)."""
    if settings.gta_command:
        return settings.gta_command
    return (
        "uv",
        "tool",
        "run",
        "--exclude-newer",
        settings.gta_exclude_newer,
        "--from",
        settings.gta_requirement,
        "gta",
    )


def _open_vault(settings: ServerKeysSettings) -> tuple[KeyVault | None, str | None]:
    if not settings.key_encryption_key_file:
        return None, "no key-encryption key file is configured"
    try:
        vault = KeyVault.from_files(
            Path(settings.key_encryption_key_file),
            [Path(path) for path in settings.previous_key_encryption_key_files],
        )
    except DmwError:
        _logger.warning("Server keys are off: the key-encryption key file cannot be read")
        return None, "the key-encryption key file cannot be read"
    return vault, None
