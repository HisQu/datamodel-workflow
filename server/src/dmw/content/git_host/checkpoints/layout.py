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
of the mapping, fetch its refs back under their original names.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.versioning.ports import ReferenceName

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
        """Fetch these from the checkpoint into an empty repository to get this repository's
        refs back under their original names."""
        raise NotImplementedError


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
        raise NotImplementedError


def checkpoint_reference(
    kind: CollectionKind, collection_id: CollectionId, original: ReferenceName
) -> ReferenceName | None:
    """Where `original` of the repository `collection_id` lives in a checkpoint; `None` if
    the checkpoint leaves it out."""
    raise NotImplementedError


def repository_checkpoint(
    record: CollectionRecord, references: Mapping[ReferenceName, GitObjectId]
) -> RepositoryCheckpoint:
    """The repository's kept refs, from all its direct refs."""
    raise NotImplementedError


def manifest_document(checkpoint: ProjectCheckpoint) -> bytes:
    """`checkpoint.json`: the format, the project, the time, the main branch's name, and per
    repository its ID, kind, name, whether it is archived, its restore refspecs and each kept
    ref with its checkpoint name and object."""
    raise NotImplementedError


def checkpoint_file_name(project_name: str, taken_at: datetime) -> str:
    """`<project name as plain ASCII>-checkpoint-<YYYY-MM-DD>.bundle`."""
    raise NotImplementedError
