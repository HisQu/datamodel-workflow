"""3 Nov follow-up: the installation's DMW and people's project names are separate."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.accounts import ProjectName
from dmw.accounts.domain.sessions import AuthenticationMethod
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.support import create_project, principal_of, set_up_administrator

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize("first_owner", ["person", "installation"])
async def test_the_installations_dmw_does_not_take_a_persons_project_name(
    accounts: AccountsModule, first_owner: str
) -> None:
    """Spec: orchestrator's 3 Nov approval: each namespace can have its own active DMW."""
    administrator = await set_up_administrator(accounts)
    if first_owner == "person":
        personal = await create_project(accounts, administrator, "DMW")
        core_id = await accounts.installation.own_dmw_project(None)
    else:
        core_id = await accounts.installation.own_dmw_project(None)
        personal = await create_project(accounts, administrator, "DMW")

    assert core_id != personal.id
    principal = principal_of(administrator)
    core = (await accounts.projects.get(principal, core_id)).project
    kept = (await accounts.projects.get(principal, personal.id)).project
    assert core.installation_owned
    assert core.name.text == "DMW"
    assert not kept.installation_owned
    assert kept.name.text == "DMW"
    assert kept.created_by == administrator.id
    assert await accounts.installation.own_dmw_project(None) == core_id

    with pytest.raises(DmwError) as duplicate_create:
        await create_project(accounts, administrator, "DMW")
    assert duplicate_create.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    other = await create_project(accounts, administrator, "Fictional chronicles")
    with pytest.raises(DmwError) as duplicate_rename:
        await accounts.project_lifecycle.rename(principal, other.id, ProjectName("DMW"))
    assert duplicate_rename.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS


async def test_only_the_installations_session_in_its_own_project_loads_its_library(
    accounts: AccountsModule,
) -> None:
    """Spec: ADR-0037, amendment 4: the session's own method decides, not its account alone, nor
    what a person may administer."""
    administrator = await set_up_administrator(accounts)
    other = await create_project(accounts, administrator, "Fictional chronicles")
    core = await accounts.installation.own_dmw_project(None)
    own = (await accounts.installation.open_session()).session
    by_password = replace(own, authentication_method=AuthenticationMethod.PASSWORD)
    persons = replace(own, user_id=administrator.id)

    asked = accounts.installation.loads_own_library
    assert await asked(own, core)
    assert not await asked(own, other.id)
    assert not await asked(by_password, core)
    assert not await asked(persons, core)
