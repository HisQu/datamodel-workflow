"""Telling connectors about hosted workspaces (M3-11, built provisionally, awaiting
acceptance of ADR-0022).

A connector that agreed to `workspaces/1` gets, for every project workspace its user may
read: `workspace.changed` right after connecting and after every change (with a Git token
for this connector and the mounts with their pinned commits), and `workspace.source_moved`
when a mounted source's pin moved or a newer commit waits. The composition root is the one
place that knows accounts, content and the connector hub (architecture §4.3).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import UTC
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.accounts import Action
from dmw.content.public.git_host import device_branch, user_branch
from dmw.content.public.versioning import CollectionKind
from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import log_fields
from dmw.threads import MountPolicy as ProtocolMountPolicy
from dmw.threads import WorkspaceChanged, WorkspaceMount, WorkspaceSourceMoved

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.accounts import AccountsModule
    from dmw.api.git_access import AccountsGitAccess
    from dmw.content import ContentModule
    from dmw.content.public.git_host import SourceMoved, WorkspaceView
    from dmw.kernel.ids import CollectionId, ProjectId, UserId
    from dmw.threads import ConnectorConnection

_logger: Final = logging.getLogger(__name__)
SWEEP_INTERVAL_SECONDS: Final = 5.0


class WorkspaceChannel(Protocol):
    """The connector hub, as far as workspaces need it."""

    def connections(self) -> list[ConnectorConnection]: ...

    def on_connected(self, listener: Callable[[ConnectorConnection], Awaitable[None]]) -> None: ...

    async def push_workspace_changed(
        self, connection: ConnectorConnection, payload: WorkspaceChanged
    ) -> bool: ...

    async def push_workspace_source_moved(
        self, connection: ConnectorConnection, payload: WorkspaceSourceMoved
    ) -> bool: ...


@final
class WorkspaceNotifier:
    __slots__ = ("_access", "_accounts", "_channel", "_content")

    def __init__(
        self,
        *,
        channel: WorkspaceChannel,
        content: ContentModule,
        accounts: AccountsModule,
        access: AccountsGitAccess,
    ) -> None:
        self._channel = channel
        self._content = content
        self._accounts = accounts
        self._access = access
        channel.on_connected(self.connector_connected)

    async def ensure(self, project_id: ProjectId, actor: UserId) -> CollectionId:
        """The project's workspace, created with the project (content.md D-18, SC-2); a new
        one is announced to the connectors that may read it."""
        hosting = self._content.hosting
        existing = await hosting.list_repositories(project_id, CollectionKind.WORKSPACE)
        workspace = await hosting.ensure_workspace(project_id, actor)
        if not existing:
            await self.changed(workspace.collection_id)
        return workspace.collection_id

    async def project_created(self, project_id: ProjectId, actor: UserId) -> None:
        """`ensure` for a project just created. If it fails, the project stands and gets its
        workspace when a member's connector connects."""
        try:
            await self.ensure(project_id, actor)
        except DmwError as error:
            _logger.warning(
                "The new project's workspace was not created; a connector will retry",
                extra=log_fields(error_code=error.code.identifier, project=str(project_id)),
            )

    async def connector_connected(self, connection: ConnectorConnection) -> None:
        """Send the connector the workspace of every project its user belongs to. A project
        made before workspaces came with projects gets its workspace here."""
        principal = await self._accounts.users.active_principal(connection.user_id)
        if principal is None:
            return
        for project in await self._accounts.projects.list_visible(principal):
            workspace = await self._content.hosting.ensure_workspace(project.id, principal.user_id)
            await self._push_changed(
                connection, await self._content.workspaces.view(workspace.collection_id)
            )

    async def changed(self, workspace_id: CollectionId) -> None:
        """A workspace changed (mounts, selection): tell every connector that may read it."""
        view = await self._content.workspaces.view(workspace_id)
        for connection in await self._readers(view.workspace.project_id):
            await self._push_changed(connection, view)

    async def moved(self, moves: list[SourceMoved]) -> None:
        """Mounted sources moved or have news: the new state, then the move itself."""
        for move in moves:
            view = await self._content.workspaces.view(move.workspace_id)
            payload = WorkspaceSourceMoved(
                workspace_id=str(move.workspace_id),
                source_id=str(move.source_id),
                old=None if move.old is None else str(move.old),
                new=str(move.new),
                policy=ProtocolMountPolicy(move.policy.value),
            )
            for connection in await self._readers(view.workspace.project_id):
                await self._push_changed(connection, view)
                await self._channel.push_workspace_source_moved(connection, payload)

    async def sweep_once(self) -> None:
        moves = await self._content.workspaces.sweep()
        if moves:
            await self.moved(moves)

    async def _readers(self, project_id: ProjectId) -> list[ConnectorConnection]:
        readers: list[ConnectorConnection] = []
        for connection in self._channel.connections():
            principal = await self._accounts.users.active_principal(connection.user_id)
            if principal is not None and await self._access.can(
                principal, Action.READ_REPOSITORY, project_id
            ):
                readers.append(connection)
        return readers

    async def _push_changed(self, connection: ConnectorConnection, view: WorkspaceView) -> None:
        issued = await self._access.issue_for_connector(
            connection.user_id, view.workspace.project_id, connection.connector_id
        )
        if issued is None:
            return
        workspace = view.workspace
        payload = WorkspaceChanged(
            project_id=str(workspace.project_id),
            workspace_id=str(workspace.collection_id),
            revision=view.revision,
            clone_path=f"/git/{workspace.collection_id}.git",
            user_branch=user_branch(connection.user_id),
            device_branch=device_branch(connection.user_id, str(connection.connector_id)),
            git_token=issued.token,
            token_expires_at=issued.expires_at.astimezone(UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            mounts=[
                WorkspaceMount(
                    source_id=str(item.mount.source_id),
                    name=item.mount.name,
                    pinned=None if item.mount.pinned is None else str(item.mount.pinned),
                    head=None if item.head is None else str(item.head),
                    policy=ProtocolMountPolicy(item.mount.policy.value),
                    update_available=item.update_available,
                    selection=list(item.mount.selection),
                )
                for item in view.mounts
            ],
        )
        await self._channel.push_workspace_changed(connection, payload)


async def run_workspace_sweeps(notifier: WorkspaceNotifier, stop: asyncio.Event) -> None:
    """Let `automatic` mounts follow their sources and announce news for `on_demand` ones,
    every few seconds until `stop`. Failures are logged and tried again."""
    while not stop.is_set():
        try:
            await notifier.sweep_once()
        except DmwError as error:
            _logger.warning(
                "A workspace sweep failed; trying again",
                extra=log_fields(error_code=error.code.identifier),
            )
        except Exception:
            _logger.exception("A workspace sweep failed unexpectedly; trying again")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=SWEEP_INTERVAL_SECONDS)
