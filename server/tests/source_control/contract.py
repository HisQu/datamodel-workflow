"""The `RepositoryHost` conformance checks (docs/requirements-source-control.md SC-1, SC-2,
SC-23, SC-25, SC-28, SC-29, SC-33).

Every backend runs the same checks: the Git adapter in `test_git_repository_host.py`, a
future NRESE adapter in its own module with its own `HostHarness`. A check reads and
writes only through `RepositoryHost` and the harness, never through Git.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Protocol

import pytest

from dmw.content.domain.collections import CollectionKind
from dmw.content.git_host.model import (
    MirrorIn,
    MirrorStatus,
    Pusher,
    PushVerdict,
    RefOrigin,
    RefUpdateRequest,
)
from dmw.content.versioning.ports import ReferenceName
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from dmw.content.git_host.ports import RepositoryHost


class Upstream(Protocol):
    """A fake upstream a mirror follows."""

    remote: str

    def commit(
        self, branch: str, files: dict[str, bytes], *, replace_history: bool = False
    ) -> GitObjectId: ...


class HostHarness(Protocol):
    """What a backend's test module supplies besides the host itself."""

    @property
    def host(self) -> RepositoryHost: ...

    def deliver(
        self, repository_id: CollectionId, parent: GitObjectId | None, files: dict[str, bytes]
    ) -> GitObjectId:
        """Make a commit's objects available in the repository, as a transport would. No
        ref points at it."""
        ...

    async def adopt(self, project_id: ProjectId, kind: CollectionKind) -> CollectionId:
        """A repository of a kind the host does not create itself (project content, corpus)."""
        ...

    def upstream(self) -> Upstream: ...


type Check = Callable[[HostHarness], Awaitable[None]]

PROJECT = ProjectId.generate()
OTHER_PROJECT = ProjectId.generate()
ALICE = UserId.generate()
BOB = UserId.generate()
MEMBER_ALICE = Pusher(user_id=ALICE, is_source_maintainer=False)
MAINTAINER_BOB = Pusher(user_id=BOB, is_source_maintainer=True)


def _heads(name: str) -> ReferenceName:
    return ReferenceName(f"refs/heads/{name}")


def _push(name: str, expected: GitObjectId | None, new: GitObjectId | None) -> RefUpdateRequest:
    return RefUpdateRequest(_heads(name), expected, new)


async def check_lifecycle_keeps_ids_and_old_reads(harness: HostHarness) -> None:
    """SC-1: stable IDs and kinds; an archived repository resolves and refuses writes."""
    host = harness.host
    source = await host.create(
        project_id=PROJECT, kind=CollectionKind.SOURCE, name="Fictional register", actor=ALICE
    )
    assert source.kind is CollectionKind.SOURCE
    assert [
        record.collection_id
        for record in await host.list_repositories(PROJECT, CollectionKind.SOURCE)
    ] == [source.collection_id]
    assert await host.list_repositories(OTHER_PROJECT, CollectionKind.SOURCE) == []
    commit = harness.deliver(source.collection_id, None, {"a.txt": b"one\n"})
    result = await host.accept_push(
        source.collection_id, MAINTAINER_BOB, [_push("main", None, commit)]
    )
    assert result.outcomes[0].verdict is PushVerdict.ACCEPTED

    await host.archive(source.collection_id)

    assert (await host.describe(source.collection_id)).archived_at is not None
    assert (await host.references(source.collection_id))["refs/heads/main"] == commit
    newer = harness.deliver(source.collection_id, commit, {"a.txt": b"two\n"})
    with pytest.raises(DmwError) as refused:
        await host.accept_push(source.collection_id, MAINTAINER_BOB, [_push("main", commit, newer)])
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert (await host.references(source.collection_id))["refs/heads/main"] == commit


async def check_one_workspace_per_project(harness: HostHarness) -> None:
    """SC-2: a project has exactly one workspace; another project has its own."""
    host = harness.host
    first = await host.create(
        project_id=PROJECT, kind=CollectionKind.WORKSPACE, name="Workspace", actor=ALICE
    )
    with pytest.raises(DmwError) as second:
        await host.create(
            project_id=PROJECT, kind=CollectionKind.WORKSPACE, name="Another", actor=BOB
        )
    assert second.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    other = await host.create(
        project_id=OTHER_PROJECT, kind=CollectionKind.WORKSPACE, name="Workspace", actor=BOB
    )
    assert other.collection_id != first.collection_id
    assert [
        r.collection_id for r in await host.list_repositories(PROJECT, CollectionKind.WORKSPACE)
    ] == [first.collection_id]


async def check_project_content_takes_proposals_not_main(harness: HostHarness) -> None:
    """SC-25: nothing pushed moves the accepted head of project content; a branch becomes
    a proposal."""
    host = harness.host
    repository = await harness.adopt(PROJECT, CollectionKind.PROJECT_CONTENT)
    commit = harness.deliver(repository, None, {"module.ttl": b"# fictional\n"})

    main = await host.accept_push(repository, MAINTAINER_BOB, [_push("main", None, commit)])
    assert main.outcomes[0].verdict is PushVerdict.REFUSED
    assert "reviewed merge" in (main.outcomes[0].reason or "")

    branch = await host.accept_push(repository, MEMBER_ALICE, [_push("my-fix", None, commit)])
    outcome = branch.outcomes[0]
    assert outcome.verdict is PushVerdict.PROPOSED
    assert str(outcome.published_ref) == f"refs/heads/proposals/{ALICE}/my-fix"
    heads = await host.references(repository)
    assert "refs/heads/main" not in heads
    assert heads[f"refs/heads/proposals/{ALICE}/my-fix"] == commit

    reserved = await host.accept_push(
        repository, MEMBER_ALICE, [_push("change-sets/x", None, commit)]
    )
    assert reserved.outcomes[0].verdict is PushVerdict.REFUSED


async def check_source_main_is_for_maintainers_and_fast_forward(harness: HostHarness) -> None:
    """M3-10: a source accepts `main` from its maintainers only, fast-forward only."""
    host = harness.host
    source = (
        await host.create(
            project_id=PROJECT, kind=CollectionKind.SOURCE, name="Register", actor=BOB
        )
    ).collection_id
    first = harness.deliver(source, None, {"a.txt": b"1\n"})
    second = harness.deliver(source, first, {"a.txt": b"2\n"})
    rewritten = harness.deliver(source, None, {"a.txt": b"other history\n"})

    by_member = await host.accept_push(source, MEMBER_ALICE, [_push("main", None, first)])
    assert by_member.outcomes[0].verdict is PushVerdict.REFUSED

    await host.accept_push(source, MAINTAINER_BOB, [_push("main", None, first)])
    await host.accept_push(source, MAINTAINER_BOB, [_push("main", first, second)])
    assert (await host.references(source))["refs/heads/main"] == second

    forced = await host.accept_push(source, MAINTAINER_BOB, [_push("main", second, rewritten)])
    assert forced.outcomes[0].verdict is PushVerdict.REFUSED
    assert (await host.references(source))["refs/heads/main"] == second

    side = await host.accept_push(source, MEMBER_ALICE, [_push("fix", None, second)])
    assert side.outcomes[0].verdict is PushVerdict.PROPOSED


async def check_workspace_members_push_only_their_branches(harness: HostHarness) -> None:
    """Workspace: a member pushes `users/<own id>/...`; main and others' branches are refused."""
    host = harness.host
    workspace = (
        await host.create(
            project_id=PROJECT, kind=CollectionKind.WORKSPACE, name="Workspace", actor=ALICE
        )
    ).collection_id
    commit = harness.deliver(workspace, None, {"notes/n.md": b"note\n"})
    own = f"users/{ALICE}/work"

    assert (await host.accept_push(workspace, MEMBER_ALICE, [_push(own, None, commit)])).outcomes[
        0
    ].verdict is PushVerdict.ACCEPTED
    for refused in ("main", f"users/{BOB}/work", "shared"):
        outcome = (
            await host.accept_push(workspace, MEMBER_ALICE, [_push(refused, None, commit)])
        ).outcomes[0]
        assert outcome.verdict is PushVerdict.REFUSED, refused
    deleted = await host.accept_push(workspace, MEMBER_ALICE, [_push(own, commit, None)])
    assert deleted.outcomes[0].verdict is PushVerdict.ACCEPTED
    assert own not in {
        name.removeprefix("refs/heads/") for name in await host.references(workspace)
    }


async def check_objects_must_have_arrived(harness: HostHarness) -> None:
    """SC-39: a ref never points at objects the host does not have."""
    host = harness.host
    source = (
        await host.create(
            project_id=PROJECT, kind=CollectionKind.SOURCE, name="Register", actor=BOB
        )
    ).collection_id
    missing = GitObjectId("1" * 40)
    outcome = (
        await host.accept_push(source, MAINTAINER_BOB, [_push("main", None, missing)])
    ).outcomes[0]
    assert outcome.verdict is PushVerdict.REFUSED
    assert await host.references(source) == {}


async def check_ref_events_are_ordered_replayable_and_only_for_moves(harness: HostHarness) -> None:
    """SC-28, SC-29: one `ref_updated` per movement with the envelope, per-ref sequence,
    a replay cursor, and nothing for a refused push."""
    host = harness.host
    source = (
        await host.create(
            project_id=PROJECT, kind=CollectionKind.SOURCE, name="Register", actor=BOB
        )
    ).collection_id
    first = harness.deliver(source, None, {"a.txt": b"1\n"})
    second = harness.deliver(source, first, {"a.txt": b"2\n"})
    await host.accept_push(source, MAINTAINER_BOB, [_push("main", None, first)])
    await host.accept_push(source, MEMBER_ALICE, [_push("main", first, second)])  # refused
    await host.accept_push(source, MAINTAINER_BOB, [_push("main", first, second)])

    events = await host.events_after(source, 0, 100)

    moves = [event for event in events if event.ref == "refs/heads/main"]
    assert [(event.old, event.new, event.sequence) for event in moves] == [
        (None, first, 1),
        (first, second, 2),
    ]
    assert all(event.actor == BOB and event.origin is RefOrigin.PUSH for event in moves)
    assert len({event.event_id for event in events}) == len(events)
    assert all(event.repository_id == source and event.transaction_id for event in events)
    cursors = [event.cursor for event in events]
    assert cursors == sorted(cursors)
    replay = await host.events_after(source, moves[0].cursor, 100)
    assert [event.event_id for event in replay if event.ref == "refs/heads/main"] == [
        moves[1].event_id
    ]


async def check_mirror_moves_followed_branches_forward_once(harness: HostHarness) -> None:
    """SC-23, SC-30: a fetch emits one `ref_updated` (origin `mirror`) per moved branch,
    nothing when the upstream did not move, and refuses an upstream that rewrote history."""
    host = harness.host
    source = (
        await host.create(
            project_id=PROJECT, kind=CollectionKind.SOURCE, name="Register", actor=BOB
        )
    ).collection_id
    upstream = harness.upstream()
    first = upstream.commit("main", {"entries/1.txt": b"entry one, version A\n"})
    await host.configure_mirror(source, MirrorIn(upstream.remote, ("main",), None))

    fetched = await host.fetch_mirror(source)
    assert fetched is not None
    assert fetched.status is MirrorStatus.FETCHED
    assert fetched.moved == (("main", None, first),)
    again = await host.fetch_mirror(source)
    assert again is not None
    assert again.status is MirrorStatus.UNCHANGED

    second = upstream.commit("main", {"entries/1.txt": b"entry one, version B\n"})
    await host.fetch_mirror(source)
    events = [e for e in await host.events_after(source, 0, 100) if e.ref == "refs/heads/main"]
    assert [(e.old, e.new, e.origin, e.actor) for e in events] == [
        (None, first, RefOrigin.MIRROR, None),
        (first, second, RefOrigin.MIRROR, None),
    ]

    upstream.commit("main", {"entries/1.txt": b"rewritten\n"}, replace_history=True)
    with pytest.raises(DmwError) as diverged:
        await host.fetch_mirror(source)
    assert diverged.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert (await host.references(source))["refs/heads/main"] == second


CONTRACT_CHECKS: dict[str, Check] = {
    "lifecycle": check_lifecycle_keeps_ids_and_old_reads,
    "one_workspace": check_one_workspace_per_project,
    "project_content": check_project_content_takes_proposals_not_main,
    "source_main": check_source_main_is_for_maintainers_and_fast_forward,
    "workspace_branches": check_workspace_members_push_only_their_branches,
    "objects_arrived": check_objects_must_have_arrived,
    "ref_events": check_ref_events_are_ordered_replayable_and_only_for_moves,
    "mirror": check_mirror_moves_followed_branches_forward_once,
}
