"""F44 (Johannes, 27 Oct): a person step wakes only the people it asks. For an ordinary
person step those are the active people who may comment in the project; module A answers.
In-memory stand-ins for module A; the change set review branch asks module B's curation
coverage, which the review route tests cover on a database."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import Action, ProjectResource
from dmw.api.threads_ports import AccountsPersonStepAudience
from dmw.kernel.ids import ProjectId, UserId

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule
    from dmw.content import ContentModule

pytestmark = pytest.mark.asyncio


async def test_an_ordinary_person_step_asks_the_active_people_who_may_comment() -> None:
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
    audience = AccountsPersonStepAudience(
        cast("AccountsModule", accounts), cast("ContentModule", SimpleNamespace())
    )
    assert await audience.who_may_answer(project, [commenter, reader, gone], None) == frozenset(
        {commenter}
    )
