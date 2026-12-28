"""Spec (F158 part 3's owner, 4 Nov 00:15, R1; the orchestrator, 3 Nov 23:56: Remove shows only
from a server capability, the erasure route's own guard): Remove is one of the Run's viewer
actions, offered to exactly those the erasure route admits, so the offer and the route never
disagree. Module A's decisions are a fake that refuses the actions named; the Run is a folded
fictional log."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import AccessAction, Action
from dmw.api.routes.threads.dependencies import ThreadCaller
from dmw.content.public.process import NOTHING_NEEDED
from dmw.kernel.action_decisions import PermissionRefusal
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.viewer_actions import ViewerActionName
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts import AccountsModule, Principal, ProjectResource
    from dmw.threads import ThreadOverview, ThreadsModule

pytestmark = pytest.mark.asyncio


class _Access:
    def __init__(self, refused: frozenset[Action]) -> None:
        self._refused = refused

    async def served_decisions(
        self, principal: Principal, resource: ProjectResource, actions: Sequence[Action]
    ) -> list[AccessAction]:
        del principal, resource
        return [
            AccessAction(
                action=action,
                refusal=PermissionRefusal.MISSING_PERMISSION if action in self._refused else None,
            )
            for action in actions
        ]

    async def require(
        self, principal: Principal, action: Action, resource: ProjectResource
    ) -> None:
        del principal, resource
        if action in self._refused:
            raise DmwError(ErrorCode.PERMISSION_DENIED, "Fictional refusal.")


def _caller(refused: frozenset[Action]) -> ThreadCaller:
    accounts = SimpleNamespace(access=_Access(refused))
    return ThreadCaller(
        principal=cast("Principal", SimpleNamespace(user_id=UserId.generate())),
        accounts=cast("AccountsModule", accounts),
        threads=cast("ThreadsModule", object()),
    )


def _overview(project: ProjectId) -> ThreadOverview:
    view = fold_path(LogBuilder().started(workflow=True).entries, OUTLINE, first_own_number=1)
    loaded = SimpleNamespace(
        view=view,
        outline=OUTLINE,
        needed_steps=NOTHING_NEEDED,
        thread=SimpleNamespace(project_id=project),
    )
    overview = SimpleNamespace(loaded=loaded, serves_participants=False, offers_a_save=False)
    return cast("ThreadOverview", overview)


@pytest.mark.parametrize(
    "refused",
    [frozenset(), frozenset({Action.MANAGE_MEMBERS}), frozenset({Action.DELETE_PROJECT})],
)
async def test_the_run_offers_remove_to_exactly_who_the_route_admits(
    refused: frozenset[Action],
) -> None:
    caller, project = _caller(refused), ProjectId.generate()

    viewer = await caller.viewer(_overview(project))

    [remove] = [action for action in viewer.actions if action.action is ViewerActionName.REMOVE]
    assert remove.allowed is (not refused)
    if remove.allowed:
        await caller.require_erasing_runs(project)
    else:
        assert remove.refusal is PermissionRefusal.MISSING_PERMISSION
        with pytest.raises(DmwError) as raised:
            await caller.require_erasing_runs(project)
        assert raised.value.code is ErrorCode.PERMISSION_DENIED
