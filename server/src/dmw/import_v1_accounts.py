"""`dmw-import-v1-accounts`: bring DMW v1's user accounts into this installation, once.

A composition root beside `dmw.entry_point`: it opens MongoDB and builds module A, whose
`V1AccountsImport` does the work.

Run it where the server runs, with the server's own configuration, and v1's users on
standard input: one canonical-EJSON document per line, as the server transition's S-2 writes
them (`users.v1.jsonl`). On a server installation (docs/deploy.md):

    python3 scripts/deploy_setup.py --directory <folder> compose exec -T server \\
        dmw-import-v1-accounts < users.v1.jsonl

Every line is read before anything is written, so an unreadable line stops it untouched.
It prints counts only, never an email, a name or a hash. A second run imports nothing twice
(`dmw.accounts.services.v1_accounts_import`).
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

from bson import json_util
from bson.json_util import JSONOptions

from dmw.accounts import SystemClock, build_accounts_module
from dmw.kernel.config import LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE, load_settings
from dmw.kernel.data_volume import DataVolume
from dmw.kernel.errors import DmwError
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.accounts import V1ImportCounts
    from dmw.kernel.config import DmwSettings

EXIT_CODE_INPUT_INVALID: Final = 1
EXIT_CODE_CONFIGURATION_INVALID: Final = 2
_EJSON: Final = JSONOptions(tz_aware=True)


def main() -> int:
    configuration_file = os.environ.get(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE)
    try:
        settings = load_settings(
            local_configuration_file=Path(configuration_file) if configuration_file else None
        )
    except DmwError as error:
        sys.stderr.write(f"The server's configuration is invalid: {error.message}\n")
        return EXIT_CODE_CONFIGURATION_INVALID
    v1_users = read_v1_users(sys.stdin.read().splitlines())
    if isinstance(v1_users, str):
        sys.stderr.write(v1_users + "\n")
        return EXIT_CODE_INPUT_INVALID
    counts = asyncio.run(_import(settings, v1_users))
    sys.stdout.write("".join(f"{line}\n" for line in describe(counts)))
    return 0


def read_v1_users(lines: Sequence[str]) -> list[Mapping[str, object]] | str:
    """Each non-empty line as a v1 user document, or what is wrong (by line number only)."""
    users: list[Mapping[str, object]] = []
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            document = json_util.loads(line, json_options=_EJSON)
        except ValueError:
            return f"Line {number} is not a JSON document; nothing was imported."
        if not isinstance(document, dict):
            return f"Line {number} is not a JSON object; nothing was imported."
        users.append(document)
    return users


def describe(counts: V1ImportCounts) -> list[str]:
    lines = [
        f"read: {counts.read}",
        f"imported: {counts.imported}",
        f"already here (same email, left as it is): {counts.already_here}",
    ]
    lines += [f"refused, {reason}: {count}" for reason, count in counts.refused.items()]
    return lines


async def _import(settings: DmwSettings, v1_users: list[Mapping[str, object]]) -> V1ImportCounts:
    async with open_mongo_database_connection(settings.mongo) as connection:
        accounts = build_accounts_module(
            connection,
            settings.accounts,
            connector_hub=settings.threads.connector_hub,
            data_volume=DataVolume.of(settings.content),
            clock=SystemClock(),
            events=EventBus(),
            # Curation is no part of an import.
            curatable_item_kinds=frozenset(),
        )
        await accounts.ensure_storage_ready()
        return await accounts.v1_accounts.run(v1_users)


if __name__ == "__main__":
    sys.exit(main())
