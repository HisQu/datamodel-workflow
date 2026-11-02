"""The layout of a project checkpoint, `dmw-checkpoint/1` (ADR-0042, built provisionally,
awaiting acceptance). Pure: names and documents only.

A checkpoint is one Git repository that holds every repository of the project, each under its
kind and collection ID, so two repositories' `main` never meet:

    refs/heads/<b>               ->  refs/heads/<kind>/<collection id>/<b>
    refs/<other>                 ->  refs/tags/<kind>/<collection id>/<other>
    refs/dmw/mirror/..., refs/namespaces/...   left out
    refs/heads/dmw-checkpoint    one commit holding checkpoint.json; HEAD names it

DMW's never-moved refs (`refs/dmw/change-sets/<id>/merged|scrapped`, `refs/dmw/start`) are
kept as tags. A pull mirror's tracking refs hold an upstream's state, not DMW's, and the
intake namespace holds a push still being checked. Two refspecs per repository, the inverse
of the mapping, fetch its refs back under their original names (`git fetch --no-tags`).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.versioning.ports import ReferenceName
from dmw.kernel.json_forms import readable_json_bytes

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.content.domain.collections import CollectionKind, CollectionRecord
    from dmw.kernel.ids import CollectionId, ProjectId
    from dmw.kernel.refs import GitObjectId

CHECKPOINT_FORMAT: Final = "dmw-checkpoint/1"
MANIFEST_BRANCH: Final = "dmw-checkpoint"
MANIFEST_REFERENCE: Final = ReferenceName(f"refs/heads/{MANIFEST_BRANCH}")
MANIFEST_FILE_NAME: Final = "checkpoint.json"
LEFT_OUT_PREFIXES: Final = ("refs/dmw/mirror/", "refs/namespaces/")
"""Refs a checkpoint leaves out: a pull mirror's tracking refs and a push's intake."""
_HEADS: Final = "refs/heads/"
_REFS: Final = "refs/"
_FILE_NAME_STEM_LENGTH: Final = 60
_NOT_PLAIN: Final = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True, slots=True)
class CheckpointReference:
    """One kept ref: its name in its repository, its name in the checkpoint, its object."""

    original: ReferenceName
    checkpoint: ReferenceName
    target: GitObjectId


@dataclass(frozen=True, slots=True)
class RepositoryCheckpoint:
    """One repository of the project, with the refs the checkpoint keeps, by original name."""

    record: CollectionRecord
    references: tuple[CheckpointReference, ...]

    @property
    def restore_refspecs(self) -> tuple[str, str]:
        """Fetch these from the checkpoint into an empty repository, with `git fetch
        --no-tags`, to get this repository's refs back under their original names; without
        `--no-tags`, Git also follows the checkpoint's tags that point at what it fetched."""
        prefix = _prefix(self.record.kind, self.record.collection_id)
        return (f"{_HEADS}{prefix}/*:{_HEADS}*", f"refs/tags/{prefix}/*:{_REFS}*")


@dataclass(frozen=True, slots=True)
class ProjectCheckpoint:
    """The project's own Git at one time: each repository's refs, read once."""

    project_id: ProjectId
    project_name: str
    taken_at: datetime
    main_branch_name: str
    repositories: tuple[RepositoryCheckpoint, ...]

    @property
    def references(self) -> tuple[CheckpointReference, ...]:
        """Every kept ref of every repository, by checkpoint name."""
        kept = (
            reference for repository in self.repositories for reference in repository.references
        )
        return tuple(sorted(kept, key=lambda reference: reference.checkpoint))


def checkpoint_reference(
    kind: CollectionKind, collection_id: CollectionId, original: ReferenceName
) -> ReferenceName | None:
    """Where `original` of the repository `collection_id` lives in a checkpoint; `None` if
    the checkpoint leaves it out."""
    name = str(original)
    if name.startswith(LEFT_OUT_PREFIXES):
        return None
    prefix = _prefix(kind, collection_id)
    if name.startswith(_HEADS):
        return ReferenceName(f"{_HEADS}{prefix}/{name.removeprefix(_HEADS)}")
    return ReferenceName(f"refs/tags/{prefix}/{name.removeprefix(_REFS)}")


def repository_checkpoint(
    record: CollectionRecord, references: Mapping[ReferenceName, GitObjectId]
) -> RepositoryCheckpoint:
    """The repository's kept refs, from all its direct refs."""
    kept: list[CheckpointReference] = []
    for original in sorted(references):
        checkpoint = checkpoint_reference(record.kind, record.collection_id, original)
        if checkpoint is not None:
            kept.append(CheckpointReference(original, checkpoint, references[original]))
    return RepositoryCheckpoint(record, tuple(kept))


def manifest_document(checkpoint: ProjectCheckpoint) -> bytes:
    """`checkpoint.json`: the format, the project, the time, the main branch's name, and per
    repository its ID, kind, name, whether it is archived, its restore refspecs and each kept
    ref with its checkpoint name and object."""
    repositories = sorted(
        checkpoint.repositories,
        key=lambda repository: (
            repository.record.kind.value,
            repository.record.created_at,
            str(repository.record.collection_id),
        ),
    )
    return readable_json_bytes(
        {
            "format": CHECKPOINT_FORMAT,
            "project": {"id": str(checkpoint.project_id), "name": checkpoint.project_name},
            "taken_at": checkpoint.taken_at.isoformat(),
            "main_branch": checkpoint.main_branch_name,
            "left_out": list(LEFT_OUT_PREFIXES),
            "repositories": [_repository_entry(repository) for repository in repositories],
        }
    )


def checkpoint_file_name(project_name: str, taken_at: datetime) -> str:
    """`<project name as plain ASCII>-checkpoint-<YYYY-MM-DD>.bundle`."""
    ascii_name = unicodedata.normalize("NFKD", project_name).encode("ascii", "ignore").decode()
    stem = _NOT_PLAIN.sub("-", ascii_name.lower()).strip("-")
    stem = stem[:_FILE_NAME_STEM_LENGTH].rstrip("-") or "project"
    return f"{stem}-checkpoint-{taken_at.date().isoformat()}.bundle"


def _prefix(kind: CollectionKind, collection_id: CollectionId) -> str:
    return f"{kind.value}/{collection_id}"


def _repository_entry(repository: RepositoryCheckpoint) -> dict[str, object]:
    record = repository.record
    return {
        "id": str(record.collection_id),
        "kind": record.kind.value,
        "name": record.name,
        "archived": record.archived_at is not None,
        "restore_refspecs": list(repository.restore_refspecs),
        "references": [
            {
                "original": str(reference.original),
                "checkpoint": str(reference.checkpoint),
                "object": str(reference.target),
            }
            for reference in repository.references
        ],
    }
