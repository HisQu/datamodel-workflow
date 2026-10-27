"""What every store of account records keeps (`accounts/persistence/ports/`). Each case runs
against every adapter in `STORES`. Fictional people and projects only."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.accounts import PermissionChange, PermissionEvent, ProjectSettings
from dmw.accounts.domain.identifiers import PermissionEventId
from dmw.accounts.domain.project_settings import ProjectSettingsChange, project_settings_at
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.kernel.ids import ProjectId
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.support import settings_with_local_configuration

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from contextlib import AbstractAsyncContextManager
    from pathlib import Path

    from dmw.accounts.persistence.ports import AccountRecords

pytestmark = pytest.mark.asyncio

NOON: Final = datetime(2026, 10, 28, 12, 0, 0, 125000, tzinfo=UTC)
"""A time as A records it, to the millisecond."""


@asynccontextmanager
async def _mongo(tmp_path: Path) -> AsyncIterator[AccountRecords]:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        yield MongoAccountRecords(connection)


STORES: Final = (pytest.param(_mongo, id="mongo", marks=pytest.mark.mongo_integration),)


@pytest_asyncio.fixture(params=STORES)
async def records(request: pytest.FixtureRequest, tmp_path: Path) -> AsyncIterator[AccountRecords]:
    opened: Callable[[Path], AbstractAsyncContextManager[AccountRecords]] = request.param
    async with opened(tmp_path) as stores:
        await stores.ensure_ready()
        yield stores


def _rules(defaults: ProjectSettings) -> ProjectSettings:
    """Rules told apart by one fictional project they admit."""
    return replace(defaults, pinning_projects=frozenset({ProjectId.generate()}))


def _rule_record(project_id: ProjectId, settings: ProjectSettings, at: datetime) -> PermissionEvent:
    return PermissionEvent(
        id=PermissionEventId.generate(),
        project_id=project_id,
        change=PermissionChange.PROJECT_SETTINGS_CHANGED,
        user_id=None,
        membership=None,
        curation=None,
        settings=ProjectSettingsChange(settings=settings, changed=frozenset(), reason=""),
        actor=None,
        at=at,
        reconstructed=False,
    )


async def test_the_rules_in_force_are_the_last_record_made_by_then_as_the_history_folds(
    records: AccountRecords, tmp_path: Path
) -> None:
    """Read as one record, the rules agree with the fold of the whole history at every
    time: records written out of time order, at the same time and in the future included."""
    defaults = ProjectSettings.from_defaults(
        settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    )
    project = ProjectId.generate()
    other = ProjectId.generate()
    minute = timedelta(minutes=1)
    for at in (NOON, NOON - minute, NOON + minute, NOON + minute, NOON + 2 * minute):
        await records.permission_events.insert(_rule_record(project, _rules(defaults), at))
    await records.permission_events.insert(_rule_record(other, _rules(defaults), NOON - minute))
    history = await records.permission_events.settings_records(project)

    for at in (NOON - 2 * minute, NOON - minute, NOON, NOON + minute, NOON + 3 * minute):
        expected = project_settings_at(project, history, at)
        assert await records.permission_events.settings_in_force(project, at) == expected
    assert await records.permission_events.settings_in_force(project, NOON - 2 * minute) is None
    assert len(history) == 5
