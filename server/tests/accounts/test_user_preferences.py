"""Each user's own view settings: defaults, changes, older records. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import (
    AutoSettleAfter,
    FavouriteWorkflowChange,
    PersonalMemoryPolicy,
    StarredLlm,
    StarredLlmChange,
    StarredRouteKind,
    UserPreferences,
    UserPreferencesChange,
    WorkflowGraphDensity,
    WorkflowGraphLayout,
)
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME
from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import invite_and_accept, principal_of, set_up_administrator

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_new_account_reads_the_defaults(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    assert await accounts.preferences.read(principal_of(administrator)) == UserPreferences()
    assert UserPreferences().workflow_graph_density is WorkflowGraphDensity.STANDARD
    assert UserPreferences().workflow_graph_layout is WorkflowGraphLayout.HORIZONTAL
    assert UserPreferences().open_help_in_new_tab is True
    # D-4 / PK-10: agents may not save until their host chooses otherwise.
    assert UserPreferences().personal_memory_policy is PersonalMemoryPolicy.OFF
    assert (
        await accounts.preferences.read(principal_of(administrator))
    ).personal_memory_policy is PersonalMemoryPolicy.OFF


async def test_a_change_is_kept_and_touches_only_its_own_account(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "bo.member")
    change = UserPreferencesChange(workflow_graph_density=WorkflowGraphDensity.COMPACT)
    changed = await accounts.preferences.change(principal_of(member), change)
    assert changed.workflow_graph_density is WorkflowGraphDensity.COMPACT
    assert await accounts.preferences.read(principal_of(member)) == changed
    assert await accounts.preferences.read(principal_of(administrator)) == UserPreferences()


async def test_an_empty_change_leaves_the_settings_as_they_are(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    principal = principal_of(administrator)
    detailed = UserPreferencesChange(workflow_graph_density=WorkflowGraphDensity.DETAILED)
    await accounts.preferences.change(principal, detailed)
    unchanged = await accounts.preferences.change(principal, UserPreferencesChange())
    assert unchanged.workflow_graph_density is WorkflowGraphDensity.DETAILED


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


async def test_changing_one_setting_keeps_the_others(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    principal = principal_of(administrator)
    compact = UserPreferencesChange(workflow_graph_density=WorkflowGraphDensity.COMPACT)
    await accounts.preferences.change(principal, compact)
    vertical = UserPreferencesChange(workflow_graph_layout=WorkflowGraphLayout.VERTICAL)
    changed = await accounts.preferences.change(principal, vertical)
    assert changed == UserPreferences(
        workflow_graph_density=WorkflowGraphDensity.COMPACT,
        workflow_graph_layout=WorkflowGraphLayout.VERTICAL,
    )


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
