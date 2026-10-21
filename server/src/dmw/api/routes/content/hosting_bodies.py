"""Request and response bodies of DMW's Git host: sources, the project workspace, mirrors,
Git tokens and `ref_updated` events (ADR-0022)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content import MirrorStatus, RefOrigin

if TYPE_CHECKING:
    from dmw.content import CollectionRecord, MirrorFetchResult, RefUpdated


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


class MirrorSettingsBody(_Body):
    remote: str = Field(min_length=1, max_length=2000, description="A public https:// address.")
    branches: list[str] = Field(min_length=1, max_length=50)
    interval_seconds: int | None = Field(
        default=None, ge=1, description="Null: only when someone asks (the webhook path)."
    )


class MirrorMovedBody(_Body):
    branch: str
    old: str | None
    new: str


class MirrorFetchBody(_Body):
    status: MirrorStatus
    moved: list[MirrorMovedBody]

    @classmethod
    def of(cls, result: MirrorFetchResult) -> Self:
        return cls(
            status=result.status,
            moved=[
                MirrorMovedBody(branch=branch, old=None if old is None else str(old), new=str(new))
                for branch, old, new in result.moved
            ],
        )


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
