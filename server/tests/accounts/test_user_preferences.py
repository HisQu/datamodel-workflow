"""Each user's own view settings: defaults, changes, older records. Fictional data only."""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AutoSettleAfter,
    FavouriteWorkflowChange,
    InstallationSettingName,
    PersonalMemoryPolicy,
    PreferredReasoningLevel,
    ReadingWidth,
    ReasoningLevelChange,
    RunsOrder,
    SettleWaiting,
    StarredLlm,
    StarredLlmChange,
    StarredRouteKind,
    UserPreferences,
    UserPreferencesChange,
    WorkflowGraphDensity,
)
from dmw.accounts.persistence.permission_events import PERMISSION_EVENTS_COLLECTION_NAME
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME
from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import invite_and_accept, principal_of, set_up_administrator

if TYPE_CHECKING:
    from enum import StrEnum

    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.persistence.documents import Document

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_change_is_kept_and_touches_only_its_own_account(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "bo.member")
    change = UserPreferencesChange(workflow_graph_density=WorkflowGraphDensity.COMPACT)
    changed = await accounts.preferences.change(principal_of(member), change)
    assert changed.workflow_graph_density is WorkflowGraphDensity.COMPACT
    assert await accounts.preferences.read(principal_of(member)) == changed
    assert await accounts.preferences.read(principal_of(administrator)) == UserPreferences()


async def test_each_star_is_added_or_removed_on_its_own(accounts: AccountsModule) -> None:
    # F97: two devices starring different Workflows keep both stars; unstarring keeps the rest.
    administrator = await set_up_administrator(accounts)
    principal = principal_of(administrator)
    first = ItemId.parse("01a15806-d722-75c5-a78e-28ba8305c95a")
    second = ItemId.parse("01a15806-d722-75c5-a78e-28bfc594d292")

    def star(workflow: ItemId, *, favourite: bool = True) -> UserPreferencesChange:
        change = FavouriteWorkflowChange(workflow, favourite)
        return UserPreferencesChange(favourite_workflow=change)

    await accounts.preferences.change(principal, star(first))
    await accounts.preferences.change(principal, star(second))
    starred = await accounts.preferences.change(principal, star(first))
    assert starred.favourite_workflows == {str(first), str(second)}
    unstarred = await accounts.preferences.change(principal, star(first, favourite=False))
    assert unstarred.favourite_workflows == {str(second)}
    assert (await accounts.preferences.read(principal)).favourite_workflows == {str(second)}


async def test_each_llm_star_is_added_or_removed_on_its_own(accounts: AccountsModule) -> None:
    """BA16-04's witness: two devices that read no stars each star one LLM; both stars stay,
    in the order starred, and unstarring one keeps the other."""
    principal = principal_of(await set_up_administrator(accounts))
    model_a = StarredLlm(route_kind=StarredRouteKind.AGENT, route="codex", model_id="fictional-a")
    model_b = StarredLlm(
        route_kind=StarredRouteKind.API_KEY, route="api.example.invalid", model_id="fictional-b"
    )

    def star(llm: StarredLlm, *, starred: bool = True) -> UserPreferencesChange:
        return UserPreferencesChange(starred_llm=StarredLlmChange(llm, starred))

    await accounts.preferences.change(principal, star(model_a))
    await accounts.preferences.change(principal, star(model_b))
    again = await accounts.preferences.change(principal, star(model_a))
    assert again.starred_llms == (model_a, model_b)
    unstarred = await accounts.preferences.change(principal, star(model_a, starred=False))
    assert unstarred.starred_llms == (model_b,)
    assert (await accounts.preferences.read(principal)).starred_llms == (model_b,)


async def test_each_agents_reasoning_level_is_set_or_cleared_on_its_own(
    accounts: AccountsModule,
) -> None:
    """A preferred level per agent (Johannes, 3 Nov 16:51): setting one agent's keeps the
    others', setting it again replaces it, and clearing it goes back to the installation's.
    An agent ID may hold a dot."""
    principal = principal_of(await set_up_administrator(accounts))

    def level(agent_id: str, effort_id: str | None) -> UserPreferencesChange:
        return UserPreferencesChange(reasoning_level=ReasoningLevelChange(agent_id, effort_id))

    await accounts.preferences.change(principal, level("codex", "high"))
    await accounts.preferences.change(principal, level("claude.code", "medium"))
    replaced = await accounts.preferences.change(principal, level("codex", "xhigh"))
    assert replaced.reasoning_levels == (
        PreferredReasoningLevel(agent_id="claude.code", effort_id="medium"),
        PreferredReasoningLevel(agent_id="codex", effort_id="xhigh"),
    )
    cleared = await accounts.preferences.change(principal, level("claude.code", None))
    assert cleared.reasoning_levels == (
        PreferredReasoningLevel(agent_id="codex", effort_id="xhigh"),
    )
    assert (await accounts.preferences.read(principal)).reasoning_levels == cleared.reasoning_levels


async def test_an_installation_record_from_before_the_levels_reads_them_as_configured(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """The live database is never reset: an installation record made before the setting
    existed reads as the configuration's levels, and an administrator changes them."""
    admin = principal_of(await set_up_administrator(accounts))
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        events = connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME)
        assert await events.update_many(
            {"change": "installation_settings_changed"},
            {"$unset": {"settings.reasoning_levels": ""}},
        )
    configured = await accounts.preferences.installation_reasoning_levels()
    assert configured == (
        PreferredReasoningLevel(agent_id="claude-code", effort_id="high"),
        PreferredReasoningLevel(agent_id="codex", effort_id="xhigh"),
    )
    [record] = await accounts.installation_settings.history(admin, limit=1)
    assert record.settings.reasoning_levels == configured

    medium = (PreferredReasoningLevel(agent_id="codex", effort_id="medium"),)
    await accounts.installation_settings.change(
        admin, replace(record.settings, reasoning_levels=medium), reason="Fictional reason."
    )
    [changed] = await accounts.installation_settings.history(admin, limit=1)
    assert changed.changed == frozenset({InstallationSettingName.REASONING_LEVELS})
    assert await accounts.preferences.installation_reasoning_levels() == medium


async def test_nothing_stores_a_reasoning_level_until_someone_sets_one(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """A rollback to a server from before the setting still reads every record (DMW's
    orchestrator, 4 Nov 01:24): a new account, the first start's installation record and an
    administrator's change of another setting store no reasoning level."""
    administrator = await set_up_administrator(accounts)
    admin = principal_of(administrator)
    [first] = await accounts.installation_settings.history(admin, limit=1)
    flipped = replace(first.settings, creator_curates=not first.settings.creator_curates)
    await accounts.installation_settings.change(admin, flipped, reason="Fictional reason.")
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        users = connection.document_collection(USERS_COLLECTION_NAME)
        user = await users.find_one({"_id": administrator.id.value})
        events = connection.document_collection(PERMISSION_EVENTS_COLLECTION_NAME)
        records = await events.find_many(
            {"change": "installation_settings_changed"},
            sort=(("at", SortDirection.ASCENDING),),
            limit=None,
        )
    assert user is not None
    preferences = user["preferences"]
    assert isinstance(preferences, dict)
    assert "reasoning_levels" not in preferences
    stored = [record["settings"] for record in records]
    assert len(stored) == 2
    assert all(
        isinstance(settings, dict) and "reasoning_levels" not in settings for settings in stored
    )
    assert (await accounts.preferences.installation_reasoning_levels()) == (
        first.settings.reasoning_levels
    )


# Each spec: its default for every account with no migration, a change to another choice and the
# word stored for it; only a person whose choice is not the default has the setting stored, so a
# server from before the setting still reads every other record (rolling back past one that has it
# is deploy.md D-9's restore).
@dataclass(frozen=True, slots=True)
class _StoredOnceChosen:
    setting: str
    default: StrEnum | bool
    chosen: UserPreferencesChange
    word: str | bool
    """What the record stores for `chosen`."""


_STORED_ONLY_ONCE_CHOSEN = [
    # Johannes, 30 Nov 13:33: "by default sorted by when a Run's first message was sent ... last
    # activity is a sorting option and a personal preference"; 15 Dec: "its a setting under
    # personal preferences".
    pytest.param(
        _StoredOnceChosen(
            "runs_order",
            RunsOrder.STARTED,
            UserPreferencesChange(runs_order=RunsOrder.LAST_ACTIVITY),
            "last_activity",
        ),
        id="runs_order",
    ),
    # Johannes, 15 Dec: "can't i have some setting to autodecline them?"; the orchestrator,
    # 15 Dec: ending is the default, as Reopen undoes it.
    pytest.param(
        _StoredOnceChosen(
            "settle_waiting",
            SettleWaiting.END,
            UserPreferencesChange(settle_waiting=SettleWaiting.KEEP_WAITING),
            "keep_waiting",
        ),
        id="settle_waiting",
    ),
    # Johannes, 18 Dec 15:54: "the viewports width default is still a personal preference to be
    # chosen"; the page's own width stays the default (the orchestrator, 19 Dec).
    pytest.param(
        _StoredOnceChosen(
            "reading_width",
            ReadingWidth.STANDARD,
            UserPreferencesChange(reading_width=ReadingWidth.FULL),
            "full",
        ),
        id="reading_width",
    ),
    # Issue #263: closing a tab goes to the last active one by default; a preference switches it.
    pytest.param(
        _StoredOnceChosen(
            "closing_returns_to_last_tab",
            default=True,
            chosen=UserPreferencesChange(closing_returns_to_last_tab=False),
            word=False,
        ),
        id="closing_returns_to_last_tab",
    ),
]


@pytest.mark.parametrize("spec", _STORED_ONLY_ONCE_CHOSEN)
async def test_a_setting_reads_as_its_default_and_is_stored_only_once_chosen(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings, spec: _StoredOnceChosen
) -> None:
    setting = spec.setting
    administrator = await set_up_administrator(accounts)
    principal = principal_of(administrator)
    assert getattr(await accounts.preferences.read(principal), setting) is spec.default

    async def stored() -> object:
        async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
            user = await connection.document_collection(USERS_COLLECTION_NAME).find_one(
                {"_id": administrator.id.value}
            )
        assert user is not None
        preferences = user["preferences"]
        assert isinstance(preferences, dict)
        return preferences.get(setting)

    assert await stored() is None
    choice = getattr(spec.chosen, setting)
    assert getattr(await accounts.preferences.change(principal, spec.chosen), setting) is choice
    assert await stored() == spec.word
    assert getattr(await accounts.preferences.read(principal), setting) is choice
    # Chosen back, the default is no longer stored.
    back = replace(UserPreferencesChange(), **{setting: spec.default})
    assert getattr(await accounts.preferences.change(principal, back), setting) is spec.default
    assert await stored() is None


async def test_each_setting_changes_on_its_own(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    principal = principal_of(administrator)
    detailed = UserPreferencesChange(workflow_graph_density=WorkflowGraphDensity.DETAILED)
    await accounts.preferences.change(principal, detailed)
    help_in_place = UserPreferencesChange(open_help_in_new_tab=False)
    changed = await accounts.preferences.change(principal, help_in_place)
    assert changed == UserPreferences(
        workflow_graph_density=WorkflowGraphDensity.DETAILED, open_help_in_new_tab=False
    )
    # Spec: Johannes, 5 Nov 17:51: change Content opens independently of Help opens.
    changed = await accounts.preferences.change(
        principal, UserPreferencesChange(open_content_in_new_tab=False)
    )
    assert changed.open_content_in_new_tab is False
    assert changed.open_help_in_new_tab is False
    changed = await accounts.preferences.change(
        principal, UserPreferencesChange(open_help_in_new_tab=True)
    )
    assert changed.open_content_in_new_tab is False


async def test_older_preferences_default_content_to_new_tab_without_rewriting(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """Spec: Johannes, 5 Nov 17:51: older records keep working, with no migration."""
    administrator = await set_up_administrator(accounts)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        users = connection.document_collection(USERS_COLLECTION_NAME)
        assert await users.update_one(
            {"_id": administrator.id.value},
            {"$set": {"preferences": {"open_help_in_new_tab": False}}},
        )
        before = await users.find_one({"_id": administrator.id.value})
        preferences = await accounts.preferences.read(principal_of(administrator))
        assert preferences.open_content_in_new_tab is True
        assert preferences.open_help_in_new_tab is False
        assert await users.find_one({"_id": administrator.id.value}) == before


async def test_an_account_stored_before_the_settings_existed_reads_the_defaults(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    administrator = await set_up_administrator(accounts)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        users = connection.document_collection(USERS_COLLECTION_NAME)
        assert await users.update_one(
            {"_id": administrator.id.value}, {"$unset": {"preferences": ""}}
        )
    principal = principal_of(administrator)
    assert await accounts.preferences.read(principal) == UserPreferences()
    change = UserPreferencesChange(workflow_graph_density=WorkflowGraphDensity.COMPACT)
    changed = await accounts.preferences.change(principal, change)
    assert changed.workflow_graph_density is WorkflowGraphDensity.COMPACT


async def test_only_people_who_chose_auto_settle_are_listed_with_their_time(
    accounts: AccountsModule,
) -> None:
    """F69: module C's sweep asks whose Threads settle themselves; off and unset are nobody's."""
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "bo.member")
    weekly = UserPreferencesChange(auto_settle_after=AutoSettleAfter.ONE_WEEK)
    await accounts.preferences.change(principal_of(member), weekly)
    assert UserPreferences().auto_settle_after is AutoSettleAfter.OFF
    assert await accounts.preferences.auto_settling() == [(member.id, AutoSettleAfter.ONE_WEEK)]
    off = UserPreferencesChange(auto_settle_after=AutoSettleAfter.OFF)
    await accounts.preferences.change(principal_of(member), off)
    assert await accounts.preferences.auto_settling() == []


async def test_the_reset_changes_only_old_keep_once_and_preserves_a_new_choice(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """Spec: accepted PK10-R option A: old KEEP -> OFF, CONFIRM/OFF/absent unchanged, once.
    Both default KEEP and explicit KEEP had the same stored shape (PK10-01)."""
    administrator = await set_up_administrator(accounts)
    people = [
        administrator,
        *[
            await invite_and_accept(accounts, administrator, f"memory.reset.{number}")
            for number in range(5)
        ],
    ]
    policies = ("keep", "keep", "confirm", "off", None, None)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        users = connection.document_collection(USERS_COLLECTION_NAME)
        # The installation's own account is stored too; the counts are these people's.
        theirs = {"_id": {"$in": [person.id.value for person in people]}}

        async def counts() -> tuple[int, ...]:
            return tuple(
                [
                    await users.count({**theirs, "preferences.personal_memory_policy": policy})
                    for policy in ("keep", "confirm", "off", None)
                ]
            )

        for number, (person, policy) in enumerate(zip(people, policies, strict=True)):
            # Fictional documents in the pre-PK-10 shape, including two older shapes.
            unset = {"personal_memory_policy_reset": ""}
            if policy is None:
                unset["preferences" if number == 5 else "preferences.personal_memory_policy"] = ""
            update: Document = {"$unset": unset}
            if policy is not None:
                update["$set"] = {"preferences.personal_memory_policy": policy}
            assert await users.update_one({"_id": person.id.value}, update)
        before = await users.find_many({}, sort=(), limit=None)
        before_counts = await counts()
        assert before_counts == (2, 1, 1, 2)

        await MongoAccountRecords(connection).ensure_ready()

        after_counts = await counts()
        logging.getLogger(__name__).info(
            "PK10-R run 1 counts (keep, confirm, off, absent): %s -> %s",
            before_counts,
            after_counts,
        )
        assert after_counts == (0, 1, 3, 2)
        reset_ids = {person.id.value for person in people[:2]}
        for document in before:
            expected = dict(document)
            if document["_id"] in reset_ids:
                preferences = document["preferences"]
                assert isinstance(preferences, dict)
                expected["preferences"] = {**preferences, "personal_memory_policy": "off"}
                expected["personal_memory_policy_reset"] = True
            assert await users.find_one({"_id": document["_id"]}) == expected

        after = {
            document["_id"]: document for document in await users.find_many({}, sort=(), limit=None)
        }
        await MongoAccountRecords(connection).ensure_ready()
        repeated_counts = await counts()
        logging.getLogger(__name__).info(
            "PK10-R run 2 counts (keep, confirm, off, absent): %s -> %s",
            after_counts,
            repeated_counts,
        )
        assert repeated_counts == (0, 1, 3, 2)
        assert {
            document["_id"]: document for document in await users.find_many({}, sort=(), limit=None)
        } == after

        # A reset user and an old CONFIRM user may each choose KEEP again, for good.
        for person in (people[0], people[2]):
            await accounts.preferences.change(
                principal_of(person),
                UserPreferencesChange(personal_memory_policy=PersonalMemoryPolicy.KEEP),
            )
        chosen = {
            document["_id"]: document for document in await users.find_many({}, sort=(), limit=None)
        }
        await MongoAccountRecords(connection).ensure_ready()
        assert {
            document["_id"]: document for document in await users.find_many({}, sort=(), limit=None)
        } == chosen
