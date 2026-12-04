"""3 Nov follow-up: the installation's DMW and people's project names are separate."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import ProjectName
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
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
