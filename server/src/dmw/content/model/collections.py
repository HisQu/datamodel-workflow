"""Collections (one Git repository each), their versions and import results."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId


class CollectionKind(StrEnum):
    """What a collection's repository holds."""

    CORPUS = "corpus"
    PROJECT_CONTENT = "project_content"


@dataclass(frozen=True, slots=True)
class CollectionRecord:
    """A collection as recorded in the app database. Its content lives in Git."""

    collection_id: CollectionId
    project_id: ProjectId
    kind: CollectionKind
    name: str
    created_by: UserId
    created_at: datetime


@dataclass(frozen=True, slots=True)
class CollectionVersion:
    """One version of a collection: a commit on its main branch."""

    reference: CollectionVersionRef
    parents: tuple[GitObjectId, ...]
    message: str
    author: UserId | None
    committed_at: datetime


@dataclass(frozen=True, slots=True)
class CorpusImportResult:
    """What an import did. `created_version` is false if nothing changed, and `version` is
    then the corpus version that already holds exactly this content."""

    version: CollectionVersionRef
    created_version: bool
    added_item_ids: tuple[ItemId, ...]
    modified_item_ids: tuple[ItemId, ...]
    removed_item_ids: tuple[ItemId, ...]
    unchanged_item_ids: tuple[ItemId, ...]
    segmentation_changed: bool
