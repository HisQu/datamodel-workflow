"""The state server keys share, and one server host per person who may use the keys, kept in
step with the projects' rules (ADR-0023, MA-C4).

A person gets a server host, a connector of theirs paired once, the first time a project's
rule `server_key_groups` lets them use the keys. It is online while some project still does,
and offline, not revoked, while none does, so Threads attached to it wait and its connector
stays theirs. The host follows that rule, not its device: a device revoked with the person's
connectors (a password change or reset) or by hand is paired anew at the next sync (PRV-178)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, UserId
from dmw.kernel.structured_logging import log_fields
from dmw.threads.protocol.capabilities import ApiKind
from dmw.threads.server_keys.budgets import KeyState
from dmw.threads.server_keys.device_keys import DeviceKey
from dmw.threads.server_keys.gta_client import GtaGateway, GtaRoute
from dmw.threads.server_keys.installed_gta import installed_command
from dmw.threads.server_keys.model import (
    ServerHostRecord,
    ServerKey,
    device_key_associated_data,
)
from dmw.threads.server_keys.parties import turn_parties
from dmw.threads.server_keys.provider_spend import ProviderSpendReader
from dmw.threads.server_keys.report import GTA_PROVIDERS, capability_report
from dmw.threads.server_keys.server_host import ServerHost
from dmw.threads.server_keys.turns import ServerTurnRunner, TurnPolicy

if TYPE_CHECKING:
    import uuid
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.config import ServerKeysSettings
    from dmw.kernel.secret_vault import KeyVault, VaultOpening
    from dmw.threads.module import ThreadsModule
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.protocol.turns import TurnStart
    from dmw.threads.server_keys.parties import TurnParties
    from dmw.threads.server_keys.ports import (
        ServerHostAccounts,
        ServerHostRecords,
        ServerKeyRecords,
        ServerKeyUsers,
    )

_logger: Final = logging.getLogger(__name__)
SYNC_INTERVAL_SECONDS: Final = 30.0
"""How often hosts are matched to the projects' rules, so a host goes offline once no
project lets its person use the keys any more."""
SERVER_HOST_LABEL: Final = "DMW server"


class ServerKeyHosts:
    __slots__ = (
        "_accounts",
        "_active_keys",
        "_candidates",
        "_gateway",
        "_host_records",
        "_hosts",
        "_keys",
        "_now",
        "_off_reason",
        "_pairing_refusals",
        "_runner",
        "_settings",
        "_syncing",
        "_threads",
        "_users",
        "_vault",
        "_version",
        "provider_spend",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        keys: ServerKeyRecords,
        host_records: ServerHostRecords,
        settings: ServerKeysSettings,
        *,
        vault: VaultOpening,
        threads: ThreadsModule,
        accounts: ServerHostAccounts,
        users: ServerKeyUsers,
        server_version: str,
        now: Callable[[], datetime],
    ) -> None:
        self._settings = settings
        self._threads = threads
        self._accounts = accounts
        self._version = server_version
        self._now = now
        self._keys = keys
        self._host_records = host_records
        self._users = users
        self._active_keys: dict[str, ServerKey] = {}
        self._candidates: dict[str, GtaRoute] = {}
        self._hosts: dict[uuid.UUID, ServerHost] = {}
        self._syncing = asyncio.Lock()
        self._pairing_refusals: dict[uuid.UUID, str] = {}
        """Per person, the last reason a pairing was refused: each is logged once."""
        self._vault, self._off_reason = vault.vault, vault.off_reason
        self.provider_spend = ProviderSpendReader(settings.provider_spend, now=now)
        """The providers' own spend, for the admin console: monitoring only (PR-10)."""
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
                users=users,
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

    def host_online(self, user_id: uuid.UUID) -> bool:
        host = self._hosts.get(user_id)
        return host is not None and host.online

    async def ensure_storage_ready(self) -> None:
        await self._keys.ensure_indexes()
        await self._host_records.ensure_indexes()

    # ------------------------------------------------------------ hosts

    async def run(self, stop: asyncio.Event) -> None:
        """Keep one host online per person who may use the keys until `stop` is set. The
        stores are made ready first, so no host serves a turn on a key not yet ready. A round
        that fails, for any reason, is logged and the next one runs: if this loop ended, no
        host would be repaired until a restart. Cancellation still ends it."""
        ready = False
        while not stop.is_set():
            try:
                if not ready:
                    await self.ensure_storage_ready()
                    ready = True
                await self.sync_hosts()
            except DmwError as error:
                _logger.warning(
                    "Server hosts could not be matched to the projects' rules; trying again",
                    extra=log_fields(error_code=error.code.identifier),
                )
            except Exception:
                # The loop outlives any round; the cause is logged with its traceback.
                _logger.exception("A round of the server hosts failed; trying again")
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=SYNC_INTERVAL_SECONDS)

    async def sync_hosts(self) -> None:
        """A host online for everyone who may use the keys, paired the first time; the
        others offline; every host reports the active keys again. The background loop and a
        key's change both sync: one at a time, so two never pair a host for one person."""
        async with self._syncing:
            await self._sync_hosts()

    async def _sync_hosts(self) -> None:
        if self._runner is None:
            return
        self._active_keys = {
            key.route_id: key for key in await self._keys.list_all() if key.state is KeyState.ACTIVE
        }
        users = {user.value for user in await self._users.everyone()}
        records = {record.user_id: record for record in await self._host_records.list_all()}
        for user_id in [user_id for user_id in self._hosts if user_id not in users]:
            await self._stopped(user_id)
        for user_id in sorted(users):
            record = records.get(user_id) or await self._paired(UserId(user_id))
            if record is None:
                continue
            host = self._hosts.get(user_id)
            if host is not None and host.online:
                await host.report_changed()
                continue
            if host is not None:
                await self._stopped(user_id)
            record = await self._still_paired(record)
            if record is None:
                continue
            host = self._new_host(record)
            self._hosts[user_id] = host
            host.start()

    async def _still_paired(self, record: ServerHostRecord) -> ServerHostRecord | None:
        """`record` while its device is paired; else the host paired anew in its place."""
        user_id = UserId(record.user_id)
        try:
            if await self._accounts.host_device_active(user_id, ConnectorId(record.connector_id)):
                return record
        except DmwError as error:
            # Unreadable now: this person waits for the next sync, the others don't.
            _logger.warning(
                "A server host's device could not be read; trying again",
                extra=log_fields(error_code=error.code.identifier, user=str(user_id)),
            )
            return None
        return await self._paired(user_id, replacing=record)

    async def _stopped(self, user_id: uuid.UUID) -> None:
        """Take the person's host out of the table, then stop it: a stop that fails, for any
        reason, is logged and holds up no other person's host (its connection's cleanup failed,
        or the hub answered a handshake on the socket this stop had closed)."""
        host = self._hosts.pop(user_id)
        try:
            await host.stop()
        except Exception:
            # One host's failed stop holds up no other's.
            _logger.exception(
                "A server host did not stop cleanly", extra=log_fields(user=str(user_id))
            )

    async def _paired(
        self, user_id: UserId, *, replacing: ServerHostRecord | None = None
    ) -> ServerHostRecord | None:
        """The person's server host, paired for the first time or in place of `replacing`;
        `None`, logged, if pairing failed or another sync replaced it first: the next sync
        tries again."""
        vault, _ = self._require()
        device_key = DeviceKey.generate()
        try:
            connector_id = await self._accounts.pair_server_host(
                user_id,
                public_key=device_key.public,
                label=SERVER_HOST_LABEL,
                version=self._version,
            )
        except DmwError as error:
            # Refused at every sync while the cause lasts (a full set of connectors): said once.
            if self._pairing_refusals.get(user_id.value) != error.code.identifier:
                self._pairing_refusals[user_id.value] = error.code.identifier
                _logger.warning(
                    "A server host could not be paired; trying again at every sync",
                    extra=log_fields(error_code=error.code.identifier, user=str(user_id)),
                )
            return None
        self._pairing_refusals.pop(user_id.value, None)
        record = ServerHostRecord(
            user_id=user_id.value,
            connector_id=connector_id.value,
            device_key=vault.seal(
                device_key.private, device_key_associated_data(str(connector_id))
            ),
            device_public_key=device_key.public,
            paired_at=self._now(),
        )
        if replacing is None:
            await self._host_records.insert(record)
        elif not await self._host_records.replace(record, previous=replacing.connector_id):
            return None
        else:
            _logger.info(
                "A server host's device was revoked; a new one is paired",
                extra=log_fields(user=str(user_id), connector_id=str(connector_id)),
            )
        return record

    async def close(self) -> None:
        for host in self._hosts.values():
            await host.stop()
        self._hosts.clear()
        await self._gateway.close()

    def _new_host(self, record: ServerHostRecord) -> ServerHost:
        vault, runner = self._require()
        connector_id = ConnectorId(record.connector_id)
        private = vault.open(record.device_key, device_key_associated_data(str(connector_id)))
        return ServerHost(
            connector_id=connector_id,
            device_key=DeviceKey(private=private, public=record.device_public_key),
            hub=self._threads.connector_hub,
            runner=runner,
            report=self._report,
            authentication_message=self._accounts.authentication_message,
            version=self._version,
            now=self._now,
        )

    def _report(self) -> CapabilityReport:
        """Every host reports every active key: who may use them is the projects' rule,
        checked per turn."""
        return capability_report(
            list(self._active_keys.values()),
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

    async def host_and_project(self, thread_id: ThreadId) -> tuple[str, ProjectId]:
        view = (await self._threads.runner.load(thread_id)).view
        return view.host, ProjectId.parse(view.project_id)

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
    """The configured command; else the pinned GTA, as the server image installs it, or through
    `uv tool run`, which installs it once into uv's cache, as the connector installs its pin
    (ADR-0020)."""
    if settings.gta_command:
        return settings.gta_command
    if (installed := installed_command(settings.gta_requirement)) is not None:
        return installed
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
