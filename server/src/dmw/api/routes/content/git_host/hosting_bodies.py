"""Request and response bodies of DMW's Git host: sources, the project workspace, mirrors,
Git tokens and `ref_updated` events (ADR-0022)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.git_host import FetchFailure, MountPolicy, RefOrigin

if TYPE_CHECKING:
    from dmw.content.public.git_host import (
        MirrorIn,
        MirrorJobs,
        MountedSource,
        RefUpdated,
        WorkspaceView,
    )
    from dmw.content.public.versioning import CollectionRecord
    from dmw.kernel.ids import CollectionId


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RepositoryCreationBody(_Body):
    name: str = Field(min_length=1, max_length=200)


class RepositoryBody(_Body):
    repository_id: str
    project_id: str
    kind: str
    name: str
    created_at: datetime
    archived_at: datetime | None
    clone_path: str = Field(description="Where Git clients clone it, below the server's origin.")

    @classmethod
    def of(cls, record: CollectionRecord) -> Self:
        return cls(
            repository_id=str(record.collection_id),
            project_id=str(record.project_id),
            kind=record.kind.value,
            name=record.name,
            created_at=record.created_at,
            archived_at=record.archived_at,
            clone_path=f"/git/{record.collection_id}.git",
        )


class HostedSourceBody(RepositoryBody):
    upstream_remote: str | None = Field(
        description="The upstream the source mirrors; null for one that gets uploads or pushes."
    )
    upstream_private: bool = Field(
        description="Fetched through a person's external connection (ADR-0035)."
    )

    fetch: FetchBody | None = Field(
        default=None, description="How the fetch of its upstream stands; null without one."
    )

    @classmethod
    def of_source(
        cls, record: CollectionRecord, mirror: MirrorIn | None, fetch: FetchBody | None = None
    ) -> Self:
        return cls(
            **RepositoryBody.of(record).model_dump(),
            upstream_remote=None if mirror is None else mirror.public_remote,
            upstream_private=mirror is not None and mirror.credential_binding is not None,
            fetch=fetch,
        )


class MirrorSettingsBody(_Body):
    remote: str = Field(
        min_length=1,
        max_length=2000,
        description="An https:// address. A private one keeps the connection it was imported "
        "with while the address stays the same.",
    )
    branches: list[str] = Field(min_length=1, max_length=50)
    interval_seconds: int | None = Field(
        default=None, ge=1, description="Null: only when someone asks (the webhook path)."
    )


class FetchBody(_Body):
    """How the fetch of a source's upstream stands. The server's mirror loop runs it, never
    the request that asked for it; a restart forgets it."""

    fetching: bool = Field(description="Asked for, or running.")
    failure: FetchFailure | None = Field(
        description="Why the last fetch failed; null after a success or before any."
    )

    @classmethod
    def of(cls, jobs: MirrorJobs, source_id: CollectionId) -> Self:
        return cls(fetching=jobs.fetching(source_id), failure=jobs.failure(source_id))


class GitTokenRequestBody(_Body):
    label: str = Field(default="git", max_length=100)


class GitTokenBody(_Body):
    token: str = Field(description="Shown once. Use it as the password of a Git remote.")
    expires_at: datetime


class RefUpdatedBody(_Body):
    event_id: str
    repository_id: str
    ref: str
    old: str | None
    new: str | None
    actor: str | None
    at: datetime
    sequence: int
    transaction_id: str
    origin: RefOrigin
    correlation_id: str | None
    cursor: int

    @classmethod
    def of(cls, event: RefUpdated) -> Self:
        return cls(
            event_id=event.event_id,
            repository_id=str(event.repository_id),
            ref=event.ref,
            old=None if event.old is None else str(event.old),
            new=None if event.new is None else str(event.new),
            actor=None if event.actor is None else str(event.actor),
            at=event.at,
            sequence=event.sequence,
            transaction_id=event.transaction_id,
            origin=event.origin,
            correlation_id=event.correlation_id,
            cursor=event.cursor,
        )


class MountCreationBody(_Body):
    source_id: str
    name: str = Field(min_length=1, max_length=64)
    policy: MountPolicy = MountPolicy.AUTOMATIC
    selection: list[str] = Field(default_factory=list, max_length=1000)


class MountChangeBody(_Body):
    policy: MountPolicy | None = None
    selection: list[str] | None = Field(default=None, max_length=1000)


class MountBody(_Body):
    source_id: str
    name: str
    pinned: str | None
    head: str | None = Field(description="The source's current main.")
    policy: MountPolicy
    update_available: bool
    selection: list[str]

    @classmethod
    def of(cls, item: MountedSource) -> Self:
        return cls(
            source_id=str(item.mount.source_id),
            name=item.mount.name,
            pinned=None if item.mount.pinned is None else str(item.mount.pinned),
            head=None if item.head is None else str(item.head),
            policy=item.mount.policy,
            update_available=item.update_available,
            selection=list(item.mount.selection),
        )


class WorkspaceBody(_Body):
    repository: RepositoryBody
    revision: int
    mounts: list[MountBody]
    user_branch: str = Field(description="Where the caller's PC saves.")

    @classmethod
    def of(cls, view: WorkspaceView, user_branch: str) -> Self:
        return cls(
            repository=RepositoryBody.of(view.workspace),
            revision=view.revision,
            mounts=[MountBody.of(item) for item in view.mounts],
            user_branch=user_branch,
        )
