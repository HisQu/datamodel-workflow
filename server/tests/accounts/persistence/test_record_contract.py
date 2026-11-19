"""What every store of account records keeps (`accounts/persistence/ports/`). Each case runs
against every adapter in `STORES`. Fictional people and projects only."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

import pytest
import pytest_asyncio
from pymongo import MongoClient

from dmw.accounts import (
    AccountRole,
    AccountState,
    PermissionChange,
    PermissionEvent,
    ProjectSettings,
    User,
)
from dmw.accounts.domain.identifiers import GroupId, PermissionEventId
from dmw.accounts.domain.permission_history import GroupChangeRecord
from dmw.accounts.domain.project_settings import (
    ProjectRuleName,
    ProjectSettingsChange,
    project_settings_at,
)
from dmw.accounts.domain.users import INITIAL_CREDENTIAL_GENERATION
from dmw.accounts.domain.values import DisplayName, EmailAddress
from dmw.accounts.persistence.permission_events import PERMISSION_EVENTS_COLLECTION_NAME
from dmw.accounts.persistence.ports.identity import AccountInsert
from dmw.accounts.persistence.settings_documents import RetiredProjectRuleName
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import SortDirection
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.mongo_databases import disposable_mongo_url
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


def _group_event(
    project_id: ProjectId,
    group: GroupId,
    name: str,
    at: datetime,
    change: PermissionChange = PermissionChange.GROUP_CHANGED,
) -> PermissionEvent:
    return PermissionEvent(
        id=PermissionEventId.generate(),
        project_id=project_id,
        change=change,
        user_id=None,
        membership=None,
        curation=None,
        settings=None,
        group_change=GroupChangeRecord(group_id=group, group_name=name),
        actor=None,
        at=at,
        reconstructed=False,
    )


@pytest.mark.mongo_integration
async def test_a_rule_history_page_reads_one_event_per_question_however_long_the_history(
    tmp_path: Path,
) -> None:
    """Sol's rounds of 17 Nov, P1 and P2. A group's name by a record is the last one this
    project's events recorded for it by then, and its removal stays its removal (18 Nov): an
    event that recorded none (a join link revoked once its group was gone) leaves it, and
    another project's never counts. The last rules
    record before another and a group's name each examine one event through an index, however
    many unrelated events lie between, as MongoDB's profiler counts the queries themselves."""
    defaults = ProjectSettings.from_defaults(
        settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    )
    project, other = ProjectId.generate(), ProjectId.generate()
    seminar, readers, never_named = GroupId.generate(), GroupId.generate(), GroupId.generate()
    settings = mongo_test_settings(tmp_path)
    async with mongo_test_connection(settings) as connection:
        stores = MongoAccountRecords(connection)
        await stores.ensure_ready()
        events = stores.permission_events
        first = _rule_record(project, defaults, NOON)
        history = [first, _group_event(project, seminar, "Seminar", NOON)]
        history += [_group_event(project, readers, "Readers", NOON) for _ in range(150)]
        history += [_group_event(other, seminar, "Not this project's", NOON)]
        history += [_group_event(project, seminar, "", NOON) for _ in range(60)]
        last = _rule_record(project, _rules(defaults), NOON)
        removed = _group_event(project, seminar, "Seminar", NOON, PermissionChange.GROUP_REMOVED)
        elsewhere = _group_event(other, readers, "", NOON, PermissionChange.GROUP_REMOVED)
        history += [last, removed, _group_event(project, seminar, "Seminar 2027", NOON), elsewhere]
        for event in history:
            await events.insert(event)

        with MongoClient[dict[str, Any]](disposable_mongo_url()) as client:
            database = client[settings.mongo.database_name]
            database.command({"profile": 2})
            assert await events.settings_record_before(project, first.id) is None
            before_last = await events.settings_record_before(project, last.id)
            assert await events.group_name_at(project, seminar, through=last.id) == "Seminar"
            assert await events.group_name_at(project, never_named, through=last.id) is None
            gone = await events.removals(project, {seminar, readers, never_named})
            database.command({"profile": 0})
            namespace = f"{settings.mongo.database_name}.{PERMISSION_EVENTS_COLLECTION_NAME}"
            reads = list(database["system.profile"].find({"ns": namespace, "op": "query"}))

    assert before_last is not None
    assert before_last.id == first.id
    # Sol, 18 Nov: a group's removal stays, whatever is recorded for it later; another project's
    # removal of a group is not this project's.
    assert {group: event.id for group, event in gone.items()} == {seminar: removed.id}
    # A read examines its one event, and at most one more where the planner tries a second index;
    # without the indexes these reads examine the 200-odd events between.
    examined = [(read["docsExamined"], read["keysExamined"]) for read in reads]
    assert len(examined) == 5
    assert all(documents <= 2 and keys <= 4 for documents, keys in examined), examined


@pytest.mark.mongo_integration
async def test_a_rule_record_naming_the_retired_memory_rules_still_reads(tmp_path: Path) -> None:
    """Records from before memories were personal only (J-01 (a)) name three rules that no
    longer exist; the append-only history keeps them, and they read without them."""
    defaults = ProjectSettings.from_defaults(
        settings_with_local_configuration(tmp_path, "").accounts.project_defaults
    )
    project = ProjectId.generate()
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        records = MongoAccountRecords(connection)
        await records.ensure_ready()
        record = _rule_record(project, defaults, NOON)
        await records.permission_events.insert(record)
        retired = {name.value: ["project_administrator"] for name in RetiredProjectRuleName}
        collection = connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME)
        assert await collection.update_one(
            {"_id": record.id.value},
            {
                "$set": {
                    **{f"settings.{name}": roles for name, roles in retired.items()},
                    "changed": [*retired, ProjectRuleName.RELEASE_ROLES.value],
                }
            },
        )

        (read,) = await records.permission_events.settings_records(project)
        assert read.settings is not None
        assert read.settings.settings == defaults
        assert read.settings.changed == frozenset({ProjectRuleName.RELEASE_ROLES})
        assert await records.permission_events.settings_in_force(project, NOON) == defaults
        # A new record never writes them again.
        await records.permission_events.insert(_rule_record(project, defaults, NOON))
        written = await collection.find_many(
            {"project_id": project.value}, sort=[("at", SortDirection.ASCENDING)], limit=None
        )
        assert [name in str(written[-1]) for name in retired] == [False] * len(retired)


def _person(email: str, *, state: AccountState = AccountState.ACTIVE) -> User:
    return User(
        id=UserId.generate(),
        email=EmailAddress(email),
        display_name=DisplayName("Fictional Person"),
        account_role=AccountRole.MEMBER,
        state=state,
        created_at=NOON,
    )


async def test_of_two_first_administrators_written_at_once_one_is_inserted(
    records: AccountRecords,
) -> None:
    first, second = _person("ada@example.invalid"), _person("ben@example.invalid")

    outcomes = await asyncio.gather(
        records.users.insert(first, None, first_administrator=True),
        records.users.insert(second, None, first_administrator=True),
    )

    assert sorted(outcomes) == [AccountInsert.FIRST_ADMINISTRATOR_EXISTS, AccountInsert.INSERTED]
    assert await records.users.first_administrator_exists()
    kept = first if outcomes[0] is AccountInsert.INSERTED else second
    assert await records.users.find_by_id(kept.id) == kept


async def test_an_email_holds_one_account_and_says_so(records: AccountRecords) -> None:
    """Also for a would-be first administrator while there is none: the email is the reason."""
    first, second = _person("cleo@example.invalid"), _person("cleo@example.invalid")

    outcomes = await asyncio.gather(
        records.users.insert(first, None, first_administrator=False),
        records.users.insert(second, None, first_administrator=False),
    )
    third = _person("cleo@example.invalid")
    as_administrator = await records.users.insert(third, None, first_administrator=True)

    assert sorted(outcomes) == [AccountInsert.EMAIL_TAKEN, AccountInsert.INSERTED]
    assert as_administrator is AccountInsert.EMAIL_TAKEN
    assert not await records.users.first_administrator_exists()
    kept = first if outcomes[0] is AccountInsert.INSERTED else second
    assert await records.users.find_by_email(EmailAddress("cleo@example.invalid")) == kept


async def test_one_email_proof_moves_an_account_once(records: AccountRecords) -> None:
    """Of two uses of one proof, at its credential generation, one moves the account; a
    proof of another generation moves nothing."""
    pending = _person("dora@example.invalid", state=AccountState.PENDING_VERIFICATION)
    await records.users.insert(pending, None, first_administrator=False)

    moved = await asyncio.gather(
        *(
            records.users.mark_email_verified(
                pending, target=AccountState.ACTIVE, generation=INITIAL_CREDENTIAL_GENERATION
            )
            for _ in range(2)
        )
    )
    stale = await records.users.mark_email_verified(
        pending, target=AccountState.ACTIVE, generation=INITIAL_CREDENTIAL_GENERATION + 1
    )

    (verified,) = [user for user in moved if user is not None]
    assert verified.state is AccountState.ACTIVE
    assert verified.email_verified
    assert stale is None
    assert await records.users.find_by_id(pending.id) == verified
