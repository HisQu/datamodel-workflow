"""Hosted workspace messages, feature `workspaces/1` (ADR-0022, M3-11, built provisionally,
awaiting acceptance).

The server tells a connector about the project workspaces its user belongs to: where the
workspace repository is, the Git token and branches to use, and the sources mounted in it
with their pinned commits. Frozen source bodies stay on the server; a mount names a
source and a commit, and the connector fetches only the paths it works on.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import Field, StringConstraints

from dmw.threads.connector_hub.protocol.values import LocalName, ProtocolModel, Timestamp, UuidV7

WORKSPACES_FEATURE = "workspaces/1"

GitCommitId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]


class MountPolicy(StrEnum):
    AUTOMATIC = "automatic"
    """The pinned commit follows the source; the connector moves it between turns."""
    ON_DEMAND = "on_demand"
    """The pin moves only when someone asks; meanwhile the connector shows an update."""


class WorkspaceMount(ProtocolModel):
    source_id: UuidV7
    name: LocalName
    """The folder name of the mount below the workspace's `sources` folder."""
    pinned: GitCommitId | None
    head: GitCommitId | None
    """The source's current `main`."""
    policy: MountPolicy
    update_available: bool
    selection: Annotated[list[str], Field(max_length=1000)]
    """Paths to materialise. Empty: nothing, the source stays on the server."""


class WorkspaceChanged(ProtocolModel):
    """The workspace as it is now. Sent after connecting and whenever it changes."""

    project_id: UuidV7
    workspace_id: UuidV7
    revision: Annotated[int, Field(ge=0)]
    clone_path: Annotated[str, Field(pattern=r"^/git/\S+\.git$")]
    user_branch: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    """The user's own branch, `users/<user id>/work`."""
    device_branch: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    """Where a diverged PC saves, `users/<user id>/devices/<connector id>`."""
    git_token: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    token_expires_at: Timestamp
    mounts: list[WorkspaceMount]


class WorkspaceSourceMoved(ProtocolModel):
    """A mounted source's pin moved (`automatic`) or has a newer commit (`on_demand`)."""

    workspace_id: UuidV7
    source_id: UuidV7
    old: GitCommitId | None
    new: GitCommitId
    policy: MountPolicy
