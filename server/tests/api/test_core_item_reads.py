"""Who may read an item of the DMW core (F62, ADR-0037 Amendment 2 D5; Sol r1 P1): a person
who can't read the core reaches its items only through a project they read that pins it, though
a project always names its own items. That a listed core they can't read is not among the
projects they read is A's (`test_projects.py`). Fictional identities; module A and B stand-ins
answer only what the rule asks."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import AccountRole, Action, Principal, ProjectResource
from dmw.api.routes.content.dependencies import ContentCaller
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule

CORE = ProjectId.generate()
OTHER = ProjectId.generate()
ITEM = VersionRef(item_id=ItemId.generate(), version=GitObjectId.parse("1" * 40))


def _caller(*, other_pins_the_core: bool) -> ContentCaller:
    async def can(_principal: Principal, _action: Action, resource: ProjectResource) -> bool:
        return resource.project_id == OTHER

    async def require(_principal: Principal, action: Action, _resource: ProjectResource) -> None:
        raise DmwError(ErrorCode.PERMISSION_DENIED, "Refused.", details={"action": action.value})

    async def list_readable(_principal: Principal) -> list[SimpleNamespace]:
        # A member of the core who is no administrator reads only the other project (F62).
        return [SimpleNamespace(id=OTHER)]

    async def collection_of_item(_item_id: ItemId) -> SimpleNamespace:
        return SimpleNamespace(project_id=CORE)

    async def may_reference(project_id: ProjectId, _reference: VersionRef) -> bool:
        return project_id == CORE or (project_id == OTHER and other_pins_the_core)

    accounts = SimpleNamespace(
        access=SimpleNamespace(can=can, require=require),
        projects=SimpleNamespace(list_readable=list_readable),
    )
    content = SimpleNamespace(
        project_content=SimpleNamespace(collection_of_item=collection_of_item),
        project_libraries=SimpleNamespace(may_reference=may_reference),
    )
    return ContentCaller(
        principal=Principal(user_id=UserId.generate(), account_role=AccountRole.MEMBER),
        accounts=cast("AccountsModule", accounts),
        content=cast("ContentModule", content),
    )


@pytest.mark.asyncio
async def test_a_core_member_who_is_no_administrator_cannot_read_its_items() -> None:
    with pytest.raises(DmwError) as refused:
        await _caller(other_pins_the_core=False).require_readable_item(ITEM)

    assert refused.value.code is ErrorCode.PERMISSION_DENIED


@pytest.mark.asyncio
async def test_a_project_they_read_that_pins_the_core_still_names_its_items() -> None:
    await _caller(other_pins_the_core=True).require_readable_item(ITEM)
