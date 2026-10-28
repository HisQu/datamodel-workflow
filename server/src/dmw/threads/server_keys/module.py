"""Server hosts assembled over their records in MongoDB: the server keys' composition root."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.threads.server_keys.records import MongoServerHostRecords, MongoServerKeyRecords
from dmw.threads.server_keys.service import ServerKeys

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.config import ServerKeysSettings
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.kernel.secret_vault import VaultOpening
    from dmw.threads.module import ThreadsModule
    from dmw.threads.server_keys.ports import ServerHostAccounts, ServerKeyUsers


def build_server_keys(  # noqa: PLR0913 - every collaborator by keyword
    connection: DatabaseConnection,
    settings: ServerKeysSettings,
    *,
    vault: VaultOpening,
    threads: ThreadsModule,
    accounts: ServerHostAccounts,
    users: ServerKeyUsers,
    server_version: str,
    now: Callable[[], datetime],
) -> ServerKeys:
    """Server hosts (ADR-0023, provisional), connected to the runner so participants' turns
    may run on them (R2). No I/O."""
    keys = ServerKeys(
        MongoServerKeyRecords(connection),
        MongoServerHostRecords(connection),
        settings,
        vault=vault,
        threads=threads,
        accounts=accounts,
        users=users,
        server_version=server_version,
        now=now,
    )
    threads.runner.route_sharing.connect(keys)
    return keys
