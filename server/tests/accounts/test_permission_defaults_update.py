"""New permission defaults reach existing projects (Johannes, 25 Nov, G: "No in this case we
do apply those to RG unless someone set that manually different!"; 14 Dec 13:18: "curation is a
necessary exactra setting for projects that don#T trust their memebers"), proven for each move
on a disposable database shaped like a live one from before it: its first start had the move's
old rows, one project kept them, one had a row changed by hand, one had only its
administrators' column changed. A later start moves what nobody set by hand, records it in the
history with his words, keeps the rest, and runs once. Fictional people only."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import MergeRule, ProjectRuleName, build_accounts_module
from dmw.accounts.domain.permission_defaults_update import DEFAULTS_MOVES, DefaultsMove
from dmw.accounts.persistence.permission_groups import PERMISSION_MIGRATIONS_COLLECTION_NAME
from dmw.kernel.config import ChangeKind, SelfMerge
from dmw.kernel.events import EventBus
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    TEST_CURATABLE_ITEM_KINDS,
    accounts_test_settings,
    create_project,
    principal_of,
    set_up_administrator,
)
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from dmw.accounts import AccountsModule, Principal, ProjectSettings
    from dmw.kernel.persistence.mongo import MongoDatabaseConnection
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _old_defaults(move: DefaultsMove) -> str:
    rows = "\n".join(
        f'{row.value} = {{ contributor = "{move.old.value}", '
        f'project_administrator = "{move.old.value}" }}'
        for row in move.rows
    )
    return f"[accounts.project_defaults.merge_rules]\n{rows}\n"


@asynccontextmanager
async def _database(
    tmp_path: Path, clock: ControlledClock, move: DefaultsMove
) -> AsyncIterator[tuple[MongoDatabaseConnection, Callable[[], AccountsModule]]]:
    """A leased database whose installation started with `move`'s old rows, and a way to
    start the accounts module on it again."""
    with leased_database() as database_name:
        settings = accounts_test_settings(
            tmp_path, database_name=database_name, extra_configuration=_old_defaults(move)
        )
        async with open_mongo_database_connection(settings.mongo) as connection:

            def start() -> AccountsModule:
                return build_accounts_module(
                    connection,
                    settings.accounts,
                    connector_hub=settings.threads.connector_hub,
                    clock=clock,
                    events=EventBus(),
                    curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                    data_volume=ROOMY_DATA_VOLUME,
                )

            yield connection, start


def _rows(settings: ProjectSettings, move: DefaultsMove) -> dict[ChangeKind, MergeRule]:
    return {row: settings.merge_rules[row] for row in move.rows}


async def _new_projects_rows(
    accounts: AccountsModule, principal: Principal, move: DefaultsMove
) -> dict[ChangeKind, MergeRule]:
    records = await accounts.installation_settings.history(principal, limit=1)
    return _rows(records[-1].settings.new_projects, move)


@pytest.mark.parametrize("move", DEFAULTS_MOVES, ids=lambda move: move.name)
async def test_a_later_start_moves_what_nobody_set_by_hand(
    tmp_path: Path, clock: ControlledClock, move: DefaultsMove
) -> None:
    old = MergeRule(contributor=move.old, project_administrator=move.old)
    new = MergeRule(contributor=move.new, project_administrator=move.new)
    chosen = move.rows[0]
    async with _database(tmp_path, clock, move) as (connection, start):
        before = start()
        await before.ensure_storage_ready()
        administrator = await set_up_administrator(before)
        principal = principal_of(administrator)
        # A first start keeps the configuration file's values: they are the operator's.
        assert await _new_projects_rows(before, principal, move) == dict.fromkeys(move.rows, old)
        untouched = await create_project(before, administrator, "Fictional registers")
        by_hand = await create_project(before, administrator, "Fictional letters")
        half = await create_project(before, administrator, "Fictional charters")
        for project, rule in (
            (by_hand, MergeRule(contributor=SelfMerge.NEVER, project_administrator=move.old)),
            (half, MergeRule(contributor=move.old, project_administrator=SelfMerge.NEVER)),
        ):
            settings = await before.project_settings.in_force(project.id)
            await before.project_settings.change(
                principal,
                project.id,
                replace(settings, merge_rules={**settings.merge_rules, chosen: rule}),
                reason="Fictional choice by hand.",
            )
        untouched_before = await before.project_settings.in_force(untouched.id)
        # The live database never saw this release: no mark of its update.
        migrations = connection.document_collection(PERMISSION_MIGRATIONS_COLLECTION_NAME)
        assert await migrations.delete_one({"_id": move.name})

        after = start()
        await after.ensure_storage_ready()
        rules = after.project_settings
        moved = await rules.in_force(untouched.id)
        assert moved == replace(
            untouched_before,
            merge_rules={**untouched_before.merge_rules, **dict.fromkeys(move.rows, new)},
        )
        # A row chosen by hand keeps the chosen column; its other rows still move.
        by_hand_rows = _rows(await rules.in_force(by_hand.id), move)
        assert by_hand_rows[chosen] == MergeRule(
            contributor=SelfMerge.NEVER, project_administrator=move.new
        )
        assert all(by_hand_rows[row] == new for row in move.rows[1:])
        assert _rows(await rules.in_force(half.id), move)[chosen] == MergeRule(
            contributor=move.new, project_administrator=SelfMerge.NEVER
        )
        # The installation's defaults for new projects move too, and new projects get them.
        assert await _new_projects_rows(after, principal, move) == dict.fromkeys(move.rows, new)
        fresh = await create_project(after, administrator, "Fictional deeds")
        assert _rows(await rules.in_force(fresh.id), move) == dict.fromkeys(move.rows, new)
        # The history says who moved it and why: the installation, in his words.
        merge_change = (await rules.rules(principal, untouched.id)).last_changes[
            ProjectRuleName.MERGE_RULES
        ]
        assert merge_change.reason == move.reason
        assert merge_change.actor not in {None, administrator.id}

        # Once: a further start writes nothing.
        written = await after.permission_history.history(principal, untouched.id, limit=1000)
        again = start()
        await again.ensure_storage_ready()
        assert (
            await again.permission_history.history(principal, untouched.id, limit=1000) == written
        )
