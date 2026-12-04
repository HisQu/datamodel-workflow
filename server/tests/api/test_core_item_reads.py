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
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule

CORE = ProjectId.generate()
OTHER = ProjectId.generate()
# A project the caller can't read: whatever it pins, it shows nothing to them.
HIDDEN = ProjectId.generate()
ITEM = VersionRef(item_id=ItemId.generate(), version=GitObjectId.parse("1" * 40))


def _caller(
    *, other_pins_the_core: bool, reads_the_core: bool = False, hidden_pins_the_core: bool = False
) -> ContentCaller:
    readable = [CORE, OTHER] if reads_the_core else [OTHER]

    async def can(_principal: Principal, _action: Action, resource: ProjectResource) -> bool:
        return resource.project_id in readable

    async def require(_principal: Principal, action: Action, _resource: ProjectResource) -> None:
        raise DmwError(ErrorCode.PERMISSION_DENIED, "Refused.", details={"action": action.value})

    async def list_readable(_principal: Principal) -> list[SimpleNamespace]:
        # A member of the core who is no administrator reads only the other project (F62).
        return [SimpleNamespace(id=project) for project in readable]

    async def collection_of_item(_item_id: ItemId) -> SimpleNamespace:
        return SimpleNamespace(project_id=CORE)

    async def may_reference(project_id: ProjectId, _reference: VersionRef) -> bool:
        pins = (project_id == OTHER and other_pins_the_core) or (
            project_id == HIDDEN and hidden_pins_the_core
        )
        return project_id == CORE or pins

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


# Spec: Q-37 cut 2 (the orchestrator's conditions of 19 Nov): a page of an item opens in a
# project that shows it to the caller; the list names only projects the caller may read, the
# item's own first, and is refused exactly as the item's read is.
@pytest.mark.asyncio
async def test_the_projects_showing_an_item_are_its_own_first_then_those_that_pin_it() -> None:
    caller = _caller(other_pins_the_core=True, reads_the_core=True)

    showing = await caller.projects_showing_item(ITEM)
    assert showing.projects == [CORE, OTHER]
    assert showing.holder == CORE


@pytest.mark.asyncio
async def test_a_project_the_caller_cannot_read_never_shows_an_item_though_it_pins_it() -> None:
    caller = _caller(other_pins_the_core=True, hidden_pins_the_core=True)

    showing = await caller.projects_showing_item(ITEM)
    assert showing.projects == [OTHER]
    # Spec: audit E3 (Sol R2-1): the project shown first is no holder, so a form there copies.
    assert showing.holder is None


@pytest.mark.asyncio
async def test_an_item_the_caller_may_not_read_is_shown_by_no_project() -> None:
    caller = _caller(other_pins_the_core=False, hidden_pins_the_core=True)

    assert (await caller.projects_showing_item(ITEM)).projects == []


# Spec: the orchestrator's condition of 19 Nov: every item's read stops at the first project
# that shows it; only the list asks them all.
@pytest.mark.asyncio
async def test_an_item_read_asks_no_other_project_once_its_own_shows_it() -> None:
    caller = _caller(other_pins_the_core=True, reads_the_core=True)
    asked = cast("SimpleNamespace", caller.content).project_libraries
    pin_checks: list[ProjectId] = []
    may_reference = asked.may_reference

    async def counted(project_id: ProjectId, reference: VersionRef) -> bool:
        pin_checks.append(project_id)
        pinned: bool = await may_reference(project_id, reference)
        return pinned

    asked.may_reference = counted
    await caller.require_readable_item(ITEM)

    assert pin_checks == []
