"""The permission defaults of 25 Nov reach existing projects (Johannes, 25 Nov, G: "No in
this case we do apply those to RG unless someone set that manually different!"), proven on
a disposable database shaped like a live one from before this release: its first start had
the old `process` row, one project kept it, one had it changed by hand, one had only its
administrators' column changed. A later start moves what nobody set by hand, records it in
the history with his words, keeps the rest, and runs once. Fictional people only."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import MergeRule, ProjectRuleName, build_accounts_module
from dmw.accounts.domain.permission_defaults_update import MIGRATION_NAME, REASON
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

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from dmw.accounts import AccountsModule, Principal, ProjectSettings
    from dmw.kernel.persistence.mongo import MongoDatabaseConnection
    from tests.accounts.support import ControlledClock

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

OLD = SelfMerge.ONLY_WITHOUT_OTHER_CURATOR
OLD_DEFAULTS = f"""
[accounts.project_defaults.merge_rules]
process = {{ contributor = "{OLD.value}", project_administrator = "{OLD.value}" }}
"""


@asynccontextmanager
async def _database(
    tmp_path: Path, clock: ControlledClock
) -> AsyncIterator[tuple[MongoDatabaseConnection, Callable[[], AccountsModule]]]:
    """A leased database whose installation started with the old `process` row, and a way
    to start the accounts module on it again."""
    with leased_database() as database_name:
        settings = accounts_test_settings(
            tmp_path, database_name=database_name, extra_configuration=OLD_DEFAULTS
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
                )

            yield connection, start


def _process(settings: ProjectSettings) -> MergeRule:
    return settings.merge_rules[ChangeKind.PROCESS]


async def _new_projects_process(accounts: AccountsModule, principal: Principal) -> MergeRule:
    records = await accounts.installation_settings.history(principal, limit=1)
    return _process(records[-1].settings.new_projects)


async def test_a_later_start_moves_what_nobody_set_by_hand(
    tmp_path: Path, clock: ControlledClock
) -> None:
    async with _database(tmp_path, clock) as (connection, start):
        before = start()
        await before.ensure_storage_ready()
        administrator = await set_up_administrator(before)
        principal = principal_of(administrator)
        # A first start keeps the configuration file's values: they are the operator's.
        assert await _new_projects_process(before, principal) == MergeRule(
            contributor=OLD, project_administrator=OLD
        )
        untouched = await create_project(before, administrator, "Fictional registers")
        by_hand = await create_project(before, administrator, "Fictional letters")
        half = await create_project(before, administrator, "Fictional charters")
        for project, rule in (
            (by_hand, MergeRule(contributor=SelfMerge.NEVER, project_administrator=OLD)),
            (half, MergeRule(contributor=OLD, project_administrator=SelfMerge.ONLY_WHEN_ALONE)),
        ):
            settings = await before.project_settings.in_force(project.id)
            await before.project_settings.change(
                principal,
                project.id,
                replace(settings, merge_rules={**settings.merge_rules, ChangeKind.PROCESS: rule}),
                reason="Fictional choice by hand.",
            )
        untouched_before = await before.project_settings.in_force(untouched.id)
        # The live database never saw this release: no mark of its update.
        migrations = connection.document_collection(PERMISSION_MIGRATIONS_COLLECTION_NAME)
        assert await migrations.delete_one({"_id": MIGRATION_NAME})

        after = start()
        await after.ensure_storage_ready()
        rules = after.project_settings
        allowed = MergeRule(contributor=SelfMerge.ALLOWED, project_administrator=SelfMerge.ALLOWED)
        moved = await rules.in_force(untouched.id)
        assert moved == replace(
            untouched_before,
            merge_rules={**untouched_before.merge_rules, ChangeKind.PROCESS: allowed},
        )
        assert _process(await rules.in_force(by_hand.id)) == MergeRule(
            contributor=SelfMerge.NEVER, project_administrator=SelfMerge.ALLOWED
        )
        assert _process(await rules.in_force(half.id)) == MergeRule(
            contributor=SelfMerge.ALLOWED, project_administrator=SelfMerge.ONLY_WHEN_ALONE
        )
        # The installation's defaults for new projects move too, and new projects get them.
        assert await _new_projects_process(after, principal) == allowed
        fresh = await create_project(after, administrator, "Fictional deeds")
        assert _process(await rules.in_force(fresh.id)) == allowed
        # The history says who moved it and why: the installation, in his words.
        merge_change = (await rules.rules(principal, untouched.id)).last_changes[
            ProjectRuleName.MERGE_RULES
        ]
        assert merge_change.reason == REASON
        assert merge_change.actor not in {None, administrator.id}

        # Once: a further start writes nothing.
        written = await after.permission_history.history(principal, untouched.id, limit=1000)
        again = start()
        await again.ensure_storage_ready()
        assert (
            await again.permission_history.history(principal, untouched.id, limit=1000) == written
        )
