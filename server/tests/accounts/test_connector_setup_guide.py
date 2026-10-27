"""The guided connector setup's stored state (onboarding.md OB-2). Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import ConnectorSetupGuide, ConnectorSetupGuideEvent, ConnectorSetupGuideState
from dmw.accounts.domain.connector_setup_guide import CONNECTOR_SETUP_GUIDE_STATE_MACHINE
from dmw.accounts.persistence.users import USERS_COLLECTION_NAME
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.state_machine import IllegalStateTransitionError
from tests.accounts.support import invite_and_accept, principal_of, set_up_administrator

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings

State = ConnectorSetupGuideState
Event = ConnectorSetupGuideEvent


@pytest.mark.parametrize(
    ("state", "event", "target"),
    [
        (State.NOT_INTRODUCED, Event.INTRODUCE, State.ACTIVE),
        (State.NOT_INTRODUCED, Event.DISMISS, State.DISMISSED),
        (State.ACTIVE, Event.DISMISS, State.DISMISSED),
        (State.DISMISSED, Event.RESUME, State.ACTIVE),
    ],
)
def test_the_guide_moves_only_along_its_table(state: State, event: Event, target: State) -> None:
    assert CONNECTOR_SETUP_GUIDE_STATE_MACHINE.apply(state, event) is target


@pytest.mark.parametrize(
    ("state", "event"),
    [
        (State.NOT_INTRODUCED, Event.RESUME),
        (State.ACTIVE, Event.INTRODUCE),
        (State.ACTIVE, Event.RESUME),
        (State.DISMISSED, Event.INTRODUCE),
        (State.DISMISSED, Event.DISMISS),
    ],
)
def test_other_events_are_illegal(state: State, event: Event) -> None:
    with pytest.raises(IllegalStateTransitionError):
        CONNECTOR_SETUP_GUIDE_STATE_MACHINE.apply(state, event)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_new_account_has_not_met_the_guide_and_moves_only_its_own(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    member = await invite_and_accept(accounts, administrator, "bo.member")
    service = accounts.connector_setup_guide
    assert await service.read(principal_of(member)) == ConnectorSetupGuide()

    introduced = await service.apply(principal_of(member), Event.INTRODUCE)
    assert introduced.state is State.ACTIVE
    assert introduced.changed_at is not None
    assert await service.read(principal_of(member)) == introduced
    assert await service.read(principal_of(administrator)) == ConnectorSetupGuide()

    assert (await service.apply(principal_of(member), Event.DISMISS)).state is State.DISMISSED
    assert (await service.apply(principal_of(member), Event.RESUME)).state is State.ACTIVE
    with pytest.raises(IllegalStateTransitionError):
        await service.apply(principal_of(member), Event.INTRODUCE)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_two_concurrent_dismissals_have_one_winner(accounts: AccountsModule) -> None:
    administrator = await set_up_administrator(accounts)
    principal = principal_of(administrator)
    await accounts.connector_setup_guide.apply(principal, Event.INTRODUCE)
    outcomes = await asyncio.gather(
        accounts.connector_setup_guide.apply(principal, Event.DISMISS),
        accounts.connector_setup_guide.apply(principal, Event.DISMISS),
        return_exceptions=True,
    )
    assert sum(isinstance(outcome, ConnectorSetupGuide) for outcome in outcomes) == 1
    assert sum(isinstance(outcome, IllegalStateTransitionError) for outcome in outcomes) == 1
    assert (await accounts.connector_setup_guide.read(principal)).state is State.DISMISSED


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_an_account_stored_before_the_guide_existed_has_not_met_it(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    administrator = await set_up_administrator(accounts)
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        users = connection.document_collection(USERS_COLLECTION_NAME)
        assert await users.update_one(
            {"_id": administrator.id.value}, {"$unset": {"connector_setup_guide": ""}}
        )
    principal = principal_of(administrator)
    assert await accounts.connector_setup_guide.read(principal) == ConnectorSetupGuide()
    introduced = await accounts.connector_setup_guide.apply(principal, Event.INTRODUCE)
    assert introduced.state is State.ACTIVE
