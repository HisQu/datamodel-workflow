"""F44 (Johannes, 27 Oct): a person step wakes only the people it asks. Module A answers two
facts for module C: who may comment, and who curates a review's items. In-memory stand-ins
for module A; the curating branch asks module B's coverage, which needs a database."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import Action, ProjectResource
from dmw.api.threads_people import AccountsPeoplePermissions
from dmw.kernel.ids import ProjectId, UserId

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.api.composition.review_authority import ReviewAuthority

pytestmark = pytest.mark.asyncio


async def test_module_a_says_which_active_people_may_comment() -> None:
    project = ProjectId.generate()
    commenter, reader, gone = UserId.generate(), UserId.generate(), UserId.generate()

    async def active_principal(user_id: UserId) -> object:
        return None if user_id == gone else SimpleNamespace(user_id=user_id)

    async def can(principal: SimpleNamespace, action: Action, resource: ProjectResource) -> bool:
        assert (action, resource) == (Action.COMMENT, ProjectResource(project))
        return bool(principal.user_id == commenter)

    accounts = SimpleNamespace(
        users=SimpleNamespace(active_principal=active_principal),
        access=SimpleNamespace(can=can),
    )
    permissions = AccountsPeoplePermissions(
        cast("AccountsModule", accounts), cast("ReviewAuthority", SimpleNamespace())
    )
    assert await permissions.may_comment(project, [commenter, reader, gone]) == frozenset(
        {commenter}
    )
