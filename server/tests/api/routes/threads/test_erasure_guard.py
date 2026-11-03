"""Spec (the orchestrator, 3 Nov 23:56: Remove shows only from a server capability, computed
from the erasure route's own guard; Johannes, 23:45: a project's administrator removes a Run in
the app): the Run's overview offers Remove to exactly those the erasure route admits, so the
offer and the route never disagree. Module A's decisions are a fake that refuses the actions
named."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest

from dmw.accounts import AccessAction, Action
from dmw.api.routes.threads.dependencies import ThreadCaller
from dmw.kernel.action_decisions import PermissionRefusal
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.accounts import AccountsModule, Principal, ProjectResource
    from dmw.threads import ThreadsModule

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
    accounts = type("Accounts", (), {"access": _Access(refused)})()
    return ThreadCaller(
        principal=cast("Principal", object()),
        accounts=cast("AccountsModule", accounts),
        threads=cast("ThreadsModule", object()),
    )


@pytest.mark.parametrize(
    "refused",
    [frozenset(), frozenset({Action.MANAGE_MEMBERS}), frozenset({Action.DELETE_PROJECT})],
)
async def test_the_overview_offers_remove_to_exactly_who_the_route_admits(
    refused: frozenset[Action],
) -> None:
    caller, project = _caller(refused), ProjectId.generate()

    offered = await caller.may_erase_runs(project)

    assert offered is (not refused)
    if offered:
        await caller.require_erasing_runs(project)
    else:
        with pytest.raises(DmwError) as raised:
            await caller.require_erasing_runs(project)
        assert raised.value.code is ErrorCode.PERMISSION_DENIED
