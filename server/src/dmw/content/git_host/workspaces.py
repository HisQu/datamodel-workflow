"""A project's one shared cloud workspace and the sources mounted in it (ADR-0022, M3-11).

The workspace repository holds what members work on; the mounts say which hosted sources
the workspace uses, at which commit, and whether the pin follows the source by itself
(`automatic`) or only when someone asks (`on_demand`). A mount holds a pinned commit and a
selection of paths, never source bodies: frozen sources stay in DMW's repositories and a
PC fetches only the selected paths.

The state is one small file beside the workspace repository, `dmw-workspace.json`, written
atomically. Every change raises its `revision`. Built provisionally, awaiting acceptance.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.versioning.repository_layout import branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from dmw.content.domain.collections import CollectionRecord
    from dmw.content.git_host.host import GitRepositoryHost
    from dmw.kernel.ids import UserId

WORKSPACE_FILE_NAME: Final = "dmw-workspace.json"
_MOUNT_NAME: Final = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
_MAXIMUM_MOUNTS: Final = 50
_MAXIMUM_SELECTION: Final = 1000
_SELECTED_PATH: Final = re.compile(
    r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,254}(/[A-Za-z0-9_][A-Za-z0-9_.-]{0,254})*$"
)


class MountPolicy(StrEnum):
    AUTOMATIC = "automatic"
    ON_DEMAND = "on_demand"


@dataclass(frozen=True, slots=True)
class SourceMount:
    source_id: CollectionId
    name: str
    pinned: GitObjectId | None
    policy: MountPolicy
    selection: tuple[str, ...]
    announced: GitObjectId | None = None
    """The newest source head connectors were told about, so an `on_demand` mount's
    "update available" is announced once per commit."""


@dataclass(frozen=True, slots=True)
class MountedSource:
    mount: SourceMount
    head: GitObjectId | None
    """The source's current `main`."""

    @property
    def update_available(self) -> bool:
        return self.head is not None and self.head != self.mount.pinned


@dataclass(frozen=True, slots=True)
class WorkspaceView:
    workspace: CollectionRecord
    revision: int
    mounts: tuple[MountedSource, ...]


@dataclass(frozen=True, slots=True)
class SourceMoved:
    """A mount's pin moved (`automatic`) or a newer commit is waiting (`on_demand`)."""

    workspace_id: CollectionId
    source_id: CollectionId
    old: GitObjectId | None
    new: GitObjectId
    policy: MountPolicy


@dataclass(frozen=True, slots=True)
class _State:
    revision: int
    mounts: tuple[SourceMount, ...]


def user_branch(user_id: UserId) -> str:
    """The user's own branch in a workspace: where their PC saves."""
    return f"users/{user_id}/work"


def device_branch(user_id: UserId, device: str) -> str:
    """Where a PC that diverged from the user's branch saves instead (SC-10). The device
    is named by the first 12 hex digits of its connector ID: Windows paths are short."""
    return f"users/{user_id}/dev/{device.replace('-', '')[:12]}"


@final
class WorkspaceService:
    __slots__ = ("_host",)

    def __init__(self, host: GitRepositoryHost) -> None:
        self._host = host

    async def view(self, workspace_id: CollectionId) -> WorkspaceView:
        record = await self._workspace(workspace_id)
        state = _read(self._host.directory_of(workspace_id))
        return await self._view_of(record, state)

    async def mount(
        self,
        workspace_id: CollectionId,
        *,
        source_id: CollectionId,
        name: str,
        policy: MountPolicy,
        selection: Sequence[str],
    ) -> WorkspaceView:
        """Mount a source of the same project, pinned at its current `main`."""
        record = await self._writable_workspace(workspace_id)
        source = await self._host.writable(source_id)
        if source.kind is not CollectionKind.SOURCE or source.project_id != record.project_id:
            raise _invalid_mount(_Rule.SOURCE_OF_PROJECT)
        _check_name(name)
        _check_selection(selection)
        head = await self._head_of(source_id)
        async with self._host.write_lock(workspace_id):
            state = _read(self._host.directory_of(workspace_id))
            if len(state.mounts) >= _MAXIMUM_MOUNTS or any(
                mount.source_id == source_id or mount.name == name for mount in state.mounts
            ):
                raise DmwError(
                    ErrorCode.RESOURCE_ALREADY_EXISTS,
                    "The source or the name is mounted already.",
                    details={"resource_kind": "workspace_mount"},
                )
            mount = SourceMount(source_id, name, head, policy, tuple(selection), announced=head)
            changed = _State(state.revision + 1, (*state.mounts, mount))
            await asyncio.to_thread(_write, self._host.directory_of(workspace_id), changed)
        return await self._view_of(record, changed)

    async def unmount(self, workspace_id: CollectionId, source_id: CollectionId) -> WorkspaceView:
        record = await self._writable_workspace(workspace_id)
        async with self._host.write_lock(workspace_id):
            state = _read(self._host.directory_of(workspace_id))
            _find(state, source_id)
            changed = _State(
                state.revision + 1,
                tuple(mount for mount in state.mounts if mount.source_id != source_id),
            )
            await asyncio.to_thread(_write, self._host.directory_of(workspace_id), changed)
        return await self._view_of(record, changed)

    async def configure(
        self,
        workspace_id: CollectionId,
        source_id: CollectionId,
        *,
        policy: MountPolicy | None,
        selection: Sequence[str] | None,
    ) -> WorkspaceView:
        """Change a mount's policy or selection. Selecting more paths is how a user asks
        for more of a source to be on their PC; nothing else widens a checkout."""
        record = await self._writable_workspace(workspace_id)
        if selection is not None:
            _check_selection(selection)
        async with self._host.write_lock(workspace_id):
            state = _read(self._host.directory_of(workspace_id))
            mount = _find(state, source_id)
            updated = replace(
                mount,
                policy=policy or mount.policy,
                selection=mount.selection if selection is None else tuple(selection),
            )
            changed = _State(
                state.revision + 1,
                tuple(updated if m.source_id == source_id else m for m in state.mounts),
            )
            await asyncio.to_thread(_write, self._host.directory_of(workspace_id), changed)
        return await self._view_of(record, changed)

    async def move(self, workspace_id: CollectionId, source_id: CollectionId) -> SourceMoved | None:
        """Pin the mount at the source's current `main` (the answer to "update available");
        `None` if it is there already."""
        await self._writable_workspace(workspace_id)
        head = await self._head_of(source_id)
        async with self._host.write_lock(workspace_id):
            state = _read(self._host.directory_of(workspace_id))
            mount = _find(state, source_id)
            if head is None or head == mount.pinned:
                return None
            moved = SourceMoved(workspace_id, source_id, mount.pinned, head, mount.policy)
            await asyncio.to_thread(
                _write,
                self._host.directory_of(workspace_id),
                _replace_mount(state, replace(mount, pinned=head, announced=head)),
            )
        return moved

    async def sweep(self) -> list[SourceMoved]:
        """Look at every workspace once: an `automatic` mount takes the source's new head;
        an `on_demand` mount announces it once. Returns what changed."""
        moves: list[SourceMoved] = []
        directories = await asyncio.to_thread(
            lambda: sorted(self._host.root_directory.glob(f"*.git/{WORKSPACE_FILE_NAME}"))
        )
        for file in directories:
            workspace_id = CollectionId.parse(file.parent.name.removesuffix(".git"))
            moves += await self._sweep_workspace(workspace_id)
        return moves

    async def _sweep_workspace(self, workspace_id: CollectionId) -> list[SourceMoved]:
        moves: list[SourceMoved] = []
        async with self._host.write_lock(workspace_id):
            directory = self._host.directory_of(workspace_id)
            state = _read(directory)
            mounts: list[SourceMount] = []
            for mount in state.mounts:
                head = await self._head_of(mount.source_id)
                if head is None or head == mount.pinned:
                    mounts.append(mount)
                elif mount.policy is MountPolicy.AUTOMATIC:
                    moves.append(
                        SourceMoved(workspace_id, mount.source_id, mount.pinned, head, mount.policy)
                    )
                    mounts.append(replace(mount, pinned=head, announced=head))
                elif head != mount.announced:
                    moves.append(
                        SourceMoved(workspace_id, mount.source_id, mount.pinned, head, mount.policy)
                    )
                    mounts.append(replace(mount, announced=head))
                else:
                    mounts.append(mount)
            if moves:
                await asyncio.to_thread(
                    _write, directory, _State(state.revision + 1, tuple(mounts))
                )
        return moves

    @staticmethod
    def _moved(workspace_id: CollectionId, mount: SourceMount, head: GitObjectId) -> SourceMoved:
        return SourceMoved(workspace_id, mount.source_id, mount.pinned, head, mount.policy)

    async def _workspace(self, workspace_id: CollectionId) -> CollectionRecord:
        record = await self._host.describe(workspace_id)
        if record.kind is not CollectionKind.WORKSPACE:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No workspace has this ID.",
                details={"resource_kind": "workspace", "collection_id": str(workspace_id)},
            )
        return record

    async def _writable_workspace(self, workspace_id: CollectionId) -> CollectionRecord:
        record = await self._workspace(workspace_id)
        return await self._host.writable(record.collection_id)

    async def _head_of(self, source_id: CollectionId) -> GitObjectId | None:
        main = str(branch_reference(self._host.main_branch_name))
        return (await self._host.references(source_id)).get(main)

    async def _view_of(self, record: CollectionRecord, state: _State) -> WorkspaceView:
        mounted = [
            MountedSource(mount, await self._head_of(mount.source_id)) for mount in state.mounts
        ]
        return WorkspaceView(record, state.revision, tuple(mounted))


def _read(directory: Path) -> _State:
    path = directory / WORKSPACE_FILE_NAME
    if not path.exists():
        return _State(0, ())
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        return _State(
            document["revision"],
            tuple(
                SourceMount(
                    source_id=CollectionId.parse(item["source_id"]),
                    name=item["name"],
                    pinned=_commit(item["pinned"]),
                    policy=MountPolicy(item["policy"]),
                    selection=tuple(item["selection"]),
                    announced=_commit(item["announced"]),
                )
                for item in document["mounts"]
            ),
        )
    except (ValueError, KeyError, TypeError) as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID, "A workspace's mounts are damaged.", cause=error
        ) from error


def _write(directory: Path, state: _State) -> None:
    document = {
        "revision": state.revision,
        "mounts": [
            {
                "source_id": str(mount.source_id),
                "name": mount.name,
                "pinned": None if mount.pinned is None else str(mount.pinned),
                "policy": mount.policy.value,
                "selection": list(mount.selection),
                "announced": None if mount.announced is None else str(mount.announced),
            }
            for mount in state.mounts
        ],
    }
    path = directory / WORKSPACE_FILE_NAME
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(readable_json_bytes(document))
    temporary.replace(path)


def _commit(text: str | None) -> GitObjectId | None:
    return None if text is None else GitObjectId(text)


def _find(state: _State, source_id: CollectionId) -> SourceMount:
    for mount in state.mounts:
        if mount.source_id == source_id:
            return mount
    raise DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "The source is not mounted in this workspace.",
        details={"resource_kind": "workspace_mount", "collection_id": str(source_id)},
    )


def _replace_mount(state: _State, mount: SourceMount) -> _State:
    return _State(
        state.revision + 1,
        tuple(mount if m.source_id == mount.source_id else m for m in state.mounts),
    )


def _check_name(name: str) -> None:
    if _MOUNT_NAME.fullmatch(name) is None:
        raise _invalid_mount(_Rule.MOUNT_NAME)


def _check_selection(selection: Sequence[str]) -> None:
    if len(selection) > _MAXIMUM_SELECTION or any(
        _SELECTED_PATH.fullmatch(path) is None for path in selection
    ):
        raise _invalid_mount(_Rule.SELECTION)


class _Rule(StrEnum):
    SOURCE_OF_PROJECT = "source_of_project"
    MOUNT_NAME = "mount_name"
    SELECTION = "selection"


_RULE_MESSAGES: Final = {
    _Rule.SOURCE_OF_PROJECT: "Mount a source of this project.",
    _Rule.MOUNT_NAME: "A mount name is plain letters, digits, dots and dashes.",
    _Rule.SELECTION: f"A selection is at most {_MAXIMUM_SELECTION} plain relative paths.",
}


def _invalid_mount(rule: _Rule) -> DmwError:
    return DmwError(
        ErrorCode.INVALID_VALUE,
        _RULE_MESSAGES[rule],
        details={"field": "mount", "rule": rule.value},
    )
