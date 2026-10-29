"""M3-11 on a live server: a connector is told about the project workspace, uses the Git
token it got to save and fetch, and hears about source movements by mount policy.

The connector is a fake channel plus the real `git`; the real connector is tested in
`connector/test/workspaces`. Fictional data only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pytest

from dmw.api import workspace_notifier
from dmw.api.workspace_notifier import WorkspaceNotifier
from dmw.content.public.git_host import device_branch
from dmw.kernel.ids import ConnectorId, UserId
from tests.source_control.live_git import (
    commit_file,
    git,
    live_server,
    new_local_repository,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from pathlib import Path

    from dmw.threads import ConnectorConnection, WorkspaceChanged, WorkspaceSourceMoved

pytestmark = pytest.mark.mongo_integration


@dataclass
class _FakeChannel:
    """What the connector hub offers the notifier, recording what it would send."""

    connection_list: list[ConnectorConnection] = field(default_factory=list)
    changed: list[WorkspaceChanged] = field(default_factory=list)
    moved: list[WorkspaceSourceMoved] = field(default_factory=list)

    def connections(self) -> list[ConnectorConnection]:
        return self.connection_list

    def on_connected(self, listener: Callable[[ConnectorConnection], Awaitable[None]]) -> None:
        del listener

    async def push_workspace_changed(
        self, connection: ConnectorConnection, payload: WorkspaceChanged
    ) -> bool:
        del connection
        self.changed.append(payload)
        return True

    async def push_workspace_source_moved(
        self, connection: ConnectorConnection, payload: WorkspaceSourceMoved
    ) -> bool:
        del connection
        self.moved.append(payload)
        return True


def _push_source(live_remote: str, work: Path, name: str, content: bytes) -> str:
    commit = commit_file(work, name, content)
    pushed = git("push", live_remote, "HEAD:refs/heads/main", cwd=work)
    assert pushed.returncode == 0, pushed.output
    return commit


def test_a_connector_gets_the_workspace_saves_to_its_branch_and_hears_of_source_moves(  # noqa: PLR0915
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The server's own notifier sweeps too, and a sweep tells of a move once: had it swept
    # between the push and this test's sweep, the fake channel would never hear of the move.
    # It sweeps once at startup, before any mount, and then not while this test runs.
    monkeypatch.setattr(workspace_notifier, "SWEEP_INTERVAL_SECONDS", 3600.0)
    with live_server(tmp_path / "server") as live:
        # A hosted source with one entry, and the project's workspace with it mounted.
        source = live.create_source()
        admin_token = live.issue_token()
        upstream = new_local_repository(tmp_path / "upstream")
        first = _push_source(live.remote(source, admin_token), upstream, "entries.txt", b"A\n")
        workspace = live.api.get(
            f"/api/projects/{live.project_id}/workspace", headers=live.administrator
        ).json()
        workspace_id = workspace["repository"]["repository_id"]
        for name, policy in (("followed", "automatic"), ("asked", "on_demand")):
            created = live.api.post(
                f"/api/workspaces/{workspace_id}/mounts",
                json={"source_id": source, "name": name, "policy": policy}
                if name == "followed"
                else {
                    "source_id": live.create_source("Second register"),
                    "name": name,
                    "policy": policy,
                },
                headers=live.administrator,
            )
            assert created.status_code == 201, created.text

        # The connector connects: it is told about the workspace, with a token for it.
        channel = _FakeChannel()
        user = UserId.parse(
            live.api.get("/api/accounts/sessions/current", headers=live.administrator).json()[
                "user"
            ]["id"]
        )
        connection = _connection(user)
        channel.connection_list.append(connection)
        notifier = WorkspaceNotifier(
            channel=channel,
            content=live.resources.content,
            accounts=live.resources.accounts,
            access=live.resources.git_access,  # type: ignore[arg-type]
        )
        live.run_on_server(lambda: notifier.connector_connected(connection))
        (changed,) = channel.changed
        assert changed.workspace_id == workspace_id
        assert changed.user_branch == f"users/{user}/work"
        assert changed.device_branch == device_branch(user, str(connection.connector_id))
        followed = next(mount for mount in changed.mounts if mount.name == "followed")
        assert (followed.pinned, followed.head, followed.update_available) == (first, first, False)
        assert followed.selection == []

        # Its token clones the workspace, and saves to the user's own branch only.
        remote = live.remote(workspace_id, changed.git_token, user="connector")
        work = tmp_path / "pc1"
        assert git("clone", remote, str(work), cwd=tmp_path).returncode == 0
        note = commit_file(work, "notes.md", b"a note\n")
        saved = git("push", remote, f"HEAD:refs/heads/{changed.user_branch}", cwd=work)
        assert saved.returncode == 0, saved.output
        main = git("push", remote, "HEAD:refs/heads/main", cwd=work)
        assert main.returncode != 0
        assert "merged by the server" in main.output

        # A second PC of the same user, freshly connected, gets the note from the server.
        second = tmp_path / "pc2"
        assert (
            git(
                "clone", "--branch", changed.user_branch, remote, str(second), cwd=tmp_path
            ).returncode
            == 0
        )
        assert (second / "notes.md").read_bytes() == b"a note\n"
        assert git("rev-parse", "HEAD", cwd=second).output.strip() == note

        # Offline edits of two PCs end in two branches, never a lost write.
        other = commit_file(second, "notes.md", b"edited on the second PC\n")
        diverged = git("push", remote, f"HEAD:refs/heads/{changed.device_branch}", cwd=second)
        assert diverged.returncode == 0, diverged.output
        heads = git("ls-remote", "--heads", remote, cwd=tmp_path).output
        assert f"{note}\trefs/heads/{changed.user_branch}" in heads
        assert f"{other}\trefs/heads/{changed.device_branch}" in heads

        # The source moves: the automatic mount follows, the on-demand one only announces.
        second_commit = _push_source(
            live.remote(source, admin_token), upstream, "entries.txt", b"B\n"
        )
        live.run_on_server(notifier.sweep_once)
        moves = {move.source_id: move for move in channel.moved}
        assert moves[source].policy.value == "automatic"
        assert (moves[source].old, moves[source].new) == (first, second_commit)
        view = live.api.get(
            f"/api/projects/{live.project_id}/workspace", headers=live.administrator
        ).json()
        mounts = {mount["name"]: mount for mount in view["mounts"]}
        assert mounts["followed"]["pinned"] == second_commit
        assert mounts["followed"]["update_available"] is False
        assert mounts["asked"]["update_available"] is False  # its own source did not move


def _connection(user: UserId) -> ConnectorConnection:
    from dmw.threads import ConnectorConnection  # noqa: PLC0415

    class _Socket:
        async def send(self, text: str) -> None: ...
        async def receive(self) -> object: ...
        async def close(self, code: object) -> None: ...

    from datetime import UTC, datetime  # noqa: PLC0415

    now = datetime.now(UTC)
    return ConnectorConnection(
        socket=_Socket(),  # type: ignore[arg-type]
        connection_id="fictional",
        connector_id=ConnectorId.generate(),
        user_id=user,
        opened_at=now,
        last_received_at=now,
        features=frozenset({"workspaces/1"}),
    )
