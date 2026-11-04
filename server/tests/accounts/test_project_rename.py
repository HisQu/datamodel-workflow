"""Task contract, 3 Nov: a project's own administrator can rename it."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.accounts import ProjectRole
from dmw.accounts.domain.values import ProjectName
from dmw.accounts.persistence.projects import PROJECTS_COLLECTION_NAME
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from tests.accounts.support import (
    create_project,
    invite_and_accept,
    principal_of,
    set_up_administrator,
)

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.kernel.config import DmwSettings

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_project_administrators_can_rename_and_keep_their_access(
    accounts: AccountsModule,
) -> None:
    administrator = await set_up_administrator(accounts)
    project = await create_project(accounts, administrator, "Fictional chronicles")
    manager = await invite_and_accept(
        accounts,
        administrator,
        "bea.manager",
        project=project,
        role=ProjectRole.PROJECT_ADMINISTRATOR,
    )
    renamed = await accounts.project_lifecycle.rename(
        principal_of(manager), project.id, ProjectName.parse("  RG (Bärbel)  ")
    )
    assert renamed.name.text == "RG (Bärbel)"
    overview = await accounts.projects.get(principal_of(manager), project.id)
    assert overview.project.name.text == "RG (Bärbel)"


async def test_legacy_duplicates_stay_until_renamed(
    accounts: AccountsModule, mongo_accounts_settings: DmwSettings
) -> None:
    """Task contract: the two existing RG projects stay; no migration or index."""
    administrator = await set_up_administrator(accounts)
    principal = principal_of(administrator)
    first = await create_project(accounts, administrator, "RG")
    second = await create_project(accounts, administrator, "Other")
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        projects = connection.document_collection(PROJECTS_COLLECTION_NAME)
        assert await projects.update_one(
            {"_id": second.id.value}, {"$set": {"name": "RG"}, "$unset": {"state": ""}}
        )
    unchanged = await accounts.project_lifecycle.rename(principal, first.id, ProjectName("RG"))
    assert unchanged.name.text == "RG"
    with pytest.raises(DmwError) as taken:
        await create_project(accounts, administrator, "RG")
    assert taken.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    renamed = await accounts.project_lifecycle.rename(
        principal, second.id, ProjectName("RG (Bärbel)")
    )
    assert renamed.name.text == "RG (Bärbel)"
    assert (await accounts.projects.get(principal, first.id)).project.name.text == "RG"
