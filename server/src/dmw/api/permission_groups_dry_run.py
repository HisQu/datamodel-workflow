"""`dmw-permission-groups-dry-run`: check that the move from roles to groups as permission sets
(permissions revision 3, accepted by Johannes on 1 Nov 2026) changes nobody's access.

A composition root beside `dmw.entry_point`: it opens MongoDB, builds module A and runs
`PermissionMigration.dry_run`, which maps today's records and asks the permission check today
and the new one every question. It writes nothing. Run it where the server runs, with the
server's own configuration (docs/deploy.md):

    python3 scripts/deploy_setup.py --directory <folder> compose exec -T server \\
        dmw-permission-groups-dry-run

It prints counts and the identifiers of any question answered differently, never a name or an
email. Exit 0: every answer agrees; 1: some differ; 2: the configuration is invalid.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.accounts import ItemKindName, SystemClock, build_accounts_module
from dmw.content.public.project import CURATABLE_ITEM_KINDS
from dmw.data import DATA_CURATABLE_ITEM_KINDS
from dmw.kernel.config import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, load_settings
from dmw.kernel.errors import DmwError
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection

if TYPE_CHECKING:
    from dmw.accounts import PermissionGroupsDryRun
    from dmw.kernel.config import DmwSettings

EXIT_CODE_DIFFERENCES: Final = 1
EXIT_CODE_CONFIGURATION_INVALID: Final = 2


def main() -> int:
    configuration_file = os.environ.get(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE)
    try:
        settings = load_settings(
            local_configuration_file=Path(configuration_file) if configuration_file else None
        )
    except DmwError as error:
        sys.stderr.write(f"The server's configuration is invalid: {error.message}\n")
        return EXIT_CODE_CONFIGURATION_INVALID
    result = asyncio.run(dry_run_on(settings))
    sys.stdout.write("".join(f"{line}\n" for line in describe(result)))
    return EXIT_CODE_DIFFERENCES if result.differences else 0


def describe(result: PermissionGroupsDryRun) -> list[str]:
    report = result.report
    lines = [
        f"projects: {report.projects}",
        f"questions asked of both checks: {result.questions}",
        f"answered differently: {len(result.differences)}",
        f"projects whose releasers keep a group of their own: {len(report.release_snapshots)}",
        f"groups DMW makes whose name takes a number: {len(report.renamed_groups)}",
    ]
    lines += [
        f"differs: account {difference.user_id} · {difference.action.value} · "
        f"project {difference.project_id} · kind {difference.item_kind} · "
        f"today {difference.today} · migrated {difference.migrated}"
        for difference in result.differences
    ]
    lines += [
        f"releasers kept in a group: project {project}" for project in report.release_snapshots
    ]
    return lines


async def dry_run_on(settings: DmwSettings) -> PermissionGroupsDryRun:
    """The dry run over the configured database. It skips module A's start-up preparation
    (indexes, the one-time preference reset and history backfills), which writes: the server
    that owns the database has prepared it already."""
    async with open_mongo_database_connection(settings.mongo) as connection:
        accounts = build_accounts_module(
            connection,
            settings.accounts,
            connector_hub=settings.threads.connector_hub,
            clock=SystemClock(),
            events=EventBus(),
            curatable_item_kinds=frozenset(
                ItemKindName(kind) for kind in (*CURATABLE_ITEM_KINDS, *DATA_CURATABLE_ITEM_KINDS)
            ),
        )
        return await accounts.permission_migration.dry_run()


if __name__ == "__main__":
    sys.exit(main())
