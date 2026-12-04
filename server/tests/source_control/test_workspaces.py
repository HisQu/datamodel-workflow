"""The project workspace and its source mounts (M3-11): pins, policies, selection."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.model import Pusher
from dmw.content.public.git_host import MountPolicy, WorkspaceService, user_branch
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from tests.source_control.contract import _push
from tests.source_control.git_harness import GitHostHarness

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId

pytestmark = pytest.mark.asyncio

PROJECT = ProjectId.generate()
MAINTAINER = Pusher(user_id=UserId.generate(), is_source_maintainer=True)


class _Fixture:
    def __init__(self, harness: GitHostHarness) -> None:
        self.harness = harness
        self.workspaces = WorkspaceService(harness.host)
        self.head: GitObjectId | None = None
        self.workspace: CollectionId
        self.source: CollectionId

    async def prepare(self) -> None:
        host = self.harness.host
        self.workspace = (
            await host.create(
                project_id=PROJECT,
                kind=CollectionKind.WORKSPACE,
                name="Workspace",
                actor=MAINTAINER.user_id,
            )
        ).collection_id
        self.source = (
            await host.create(
                project_id=PROJECT,
                kind=CollectionKind.SOURCE,
                name="Register",
                actor=MAINTAINER.user_id,
            )
        ).collection_id
        await self.advance_source({"entries/1.txt": b"A\n"})

    async def advance_source(self, files: dict[str, bytes]) -> GitObjectId:
        commit = self.harness.deliver(self.source, self.head, files)
        result = await self.harness.host.accept_push(
            self.source, MAINTAINER, [_push("main", self.head, commit)]
        )
        assert result.refused == ()
        self.head = commit
        return commit


@pytest_asyncio.fixture
async def fixture(tmp_path: Path) -> _Fixture:
    prepared = _Fixture(GitHostHarness(tmp_path))
    await prepared.prepare()
    return prepared


async def test_a_mount_is_pinned_at_the_sources_main_and_holds_no_bodies(
    fixture: _Fixture,
) -> None:
    view = await fixture.workspaces.mount(
        fixture.workspace,
        source_id=fixture.source,
        name="register",
        policy=MountPolicy.AUTOMATIC,
        selection=[],
    )

    (item,) = view.mounts
    assert (item.mount.pinned, item.head, item.update_available) == (
        fixture.head,
        fixture.head,
        False,
    )
    assert item.mount.selection == ()
    assert view.revision == 1
    assert user_branch(MAINTAINER.user_id) == f"users/{MAINTAINER.user_id}/work"


async def test_an_automatic_mount_follows_the_source_and_an_on_demand_one_announces_once(
    fixture: _Fixture,
) -> None:
    other = (
        await fixture.harness.host.create(
            project_id=PROJECT, kind=CollectionKind.SOURCE, name="Other", actor=MAINTAINER.user_id
        )
    ).collection_id
    first = fixture.head
    other_first = fixture.harness.deliver(other, None, {"a.txt": b"1\n"})
    await fixture.harness.host.accept_push(other, MAINTAINER, [_push("main", None, other_first)])
    for source, name, policy in (
        (fixture.source, "register", MountPolicy.AUTOMATIC),
        (other, "other", MountPolicy.ON_DEMAND),
    ):
        await fixture.workspaces.mount(
            fixture.workspace, source_id=source, name=name, policy=policy, selection=[]
        )
    assert await fixture.workspaces.sweep() == []

    second = await fixture.advance_source({"entries/1.txt": b"B\n"})
    other_second = fixture.harness.deliver(other, other_first, {"a.txt": b"2\n"})
    await fixture.harness.host.accept_push(
        other, MAINTAINER, [_push("main", other_first, other_second)]
    )
    moves = await fixture.workspaces.sweep()

    assert {(m.source_id, m.old, m.new, m.policy) for m in moves} == {
        (fixture.source, first, second, MountPolicy.AUTOMATIC),
        (other, other_first, other_second, MountPolicy.ON_DEMAND),
    }
    assert await fixture.workspaces.sweep() == [], "announced once"
    view = await fixture.workspaces.view(fixture.workspace)
    by_name = {item.mount.name: item for item in view.mounts}
    assert by_name["register"].mount.pinned == second
    assert not by_name["register"].update_available
    assert by_name["other"].mount.pinned == other_first
    assert by_name["other"].update_available

    moved = await fixture.workspaces.move(fixture.workspace, other)
    assert moved is not None
    assert (moved.old, moved.new) == (other_first, other_second)
    assert await fixture.workspaces.move(fixture.workspace, other) is None


async def test_mounts_are_checked_and_survive_a_restart(fixture: _Fixture) -> None:
    foreign = (
        await fixture.harness.host.create(
            project_id=ProjectId.generate(),
            kind=CollectionKind.SOURCE,
            name="Elsewhere",
            actor=MAINTAINER.user_id,
        )
    ).collection_id
    with pytest.raises(DmwError) as wrong_project:
        await fixture.workspaces.mount(
            fixture.workspace,
            source_id=foreign,
            name="x",
            policy=MountPolicy.AUTOMATIC,
            selection=[],
        )
    assert wrong_project.value.code is ErrorCode.INVALID_VALUE
    with pytest.raises(DmwError):
        await fixture.workspaces.mount(
            fixture.workspace,
            source_id=fixture.source,
            name="../escape",
            policy=MountPolicy.AUTOMATIC,
            selection=[],
        )
    with pytest.raises(DmwError):
        await fixture.workspaces.mount(
            fixture.workspace,
            source_id=fixture.source,
            name="ok",
            policy=MountPolicy.AUTOMATIC,
            selection=["../secret"],
        )
    await fixture.workspaces.mount(
        fixture.workspace,
        source_id=fixture.source,
        name="register",
        policy=MountPolicy.ON_DEMAND,
        selection=["entries"],
    )

    changed = await fixture.workspaces.configure(
        fixture.workspace, fixture.source, policy=None, selection=["entries", "index"]
    )
    reopened = await WorkspaceService(fixture.harness.host).view(fixture.workspace)

    assert reopened == changed
    assert reopened.mounts[0].mount.selection == ("entries", "index")
    assert reopened.revision == 2
    removed = await fixture.workspaces.unmount(fixture.workspace, fixture.source)
    assert removed.mounts == ()
