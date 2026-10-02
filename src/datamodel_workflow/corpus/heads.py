"""Revision precedence and manual publication from observed corpus state."""

from dataclasses import dataclass

from datamodel_workflow.core.errors import ResourceNotFound


@dataclass(frozen=True)
class SourceHead:
    current_revision: str
    original_revision: str
    sequence: int
    upstream_source_key: str | None = None
    upstream_revision: str | None = None


@dataclass(frozen=True)
class GenerationMember:
    revision: str
    original_revision: str
    source_key: str
    removed: bool


def effective_revision(
    head: SourceHead | None, member: GenerationMember | None
) -> str | None:
    if member is None:
        return head.current_revision if head else None
    if member.removed:
        return None
    if (
        head is not None
        and head.upstream_source_key == member.source_key
        and head.current_revision != head.upstream_revision
    ):
        return head.current_revision
    if head is not None and head.upstream_source_key is None:
        if (
            head.current_revision == head.original_revision
            and member.original_revision == head.original_revision
        ):
            return member.revision
        return head.current_revision
    return member.revision


def source_view_revisions(
    head: SourceHead | None, member: GenerationMember | None, selected: str | None
) -> tuple[str, str, str]:
    current = effective_revision(head, member)
    if current is None:
        raise ResourceNotFound("source document not found")
    original = (
        head.original_revision
        if head
        else member.original_revision
        if member
        else current
    )
    return current, original, selected or current


@dataclass(frozen=True)
class ManualPublication:
    revision: str
    parent_revision: str | None
    original_revision: str
    sequence: int
    visibility_version: int
    upstream: tuple[str, str] | None


def manual_publication(
    revision: str,
    expected_revision: str | None,
    head: SourceHead | None,
    member: GenerationMember | None,
    visibility_version: int,
) -> ManualPublication:
    return ManualPublication(
        revision,
        expected_revision,
        head.original_revision
        if head
        else member.original_revision
        if member
        else revision,
        head.sequence + 1 if head else 1,
        visibility_version + 1,
        (member.source_key, member.revision) if member else None,
    )
