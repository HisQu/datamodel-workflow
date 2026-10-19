"""The item kinds of a project's content and where each lives in a commit's tree (D-8).

    project-content.json                              format, collection ID
    ontology-modules/<shard>/<item id>.ttl            dmw-ontology-module/1
    shapes/<shard>/<item id>.ttl                      dmw-shapes/1
    competency-questions/<shard>/<item id>.json       dmw-competency-question/1

Kind names are also what module A stores in curator assignments.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.versioning.ports import RepositoryPath
from dmw.content.versioning.sharded_paths import item_id_of_sharded_path, sharded_item_path
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.ids import ItemId

PROJECT_CONTENT_MANIFEST_PATH: Final = RepositoryPath("project-content.json")


class ProjectItemKind(StrEnum):
    ONTOLOGY_MODULE = "ontology_module"
    SHAPES = "shapes"
    COMPETENCY_QUESTION = "competency_question"

    @property
    def is_rdf_graph(self) -> bool:
        return self is not ProjectItemKind.COMPETENCY_QUESTION


@dataclass(frozen=True, slots=True)
class ItemKindLayout:
    directory: RepositoryPath
    suffix: str


ITEM_KIND_LAYOUTS: Final[Mapping[ProjectItemKind, ItemKindLayout]] = MappingProxyType(
    {
        ProjectItemKind.ONTOLOGY_MODULE: ItemKindLayout(RepositoryPath("ontology-modules"), ".ttl"),
        ProjectItemKind.SHAPES: ItemKindLayout(RepositoryPath("shapes"), ".ttl"),
        ProjectItemKind.COMPETENCY_QUESTION: ItemKindLayout(
            RepositoryPath("competency-questions"), ".json"
        ),
    }
)


@dataclass(frozen=True, slots=True)
class ItemLocation:
    """Which item a file is."""

    kind: ProjectItemKind
    item_id: ItemId


def item_path(kind: ProjectItemKind, item_id: ItemId) -> RepositoryPath:
    layout = ITEM_KIND_LAYOUTS[kind]
    return sharded_item_path(layout.directory, item_id, layout.suffix)


def item_location_of_path(path: RepositoryPath) -> ItemLocation | None:
    """The item at `path`, or `None` for the manifest. Any other file is
    `STORED_CONTENT_INVALID`: a project content tree holds items and the manifest only."""
    if path == PROJECT_CONTENT_MANIFEST_PATH:
        return None
    top_directory = path.segments[0]
    for kind, layout in ITEM_KIND_LAYOUTS.items():
        if layout.directory.text == top_directory:
            return ItemLocation(
                kind=kind, item_id=item_id_of_sharded_path(layout.directory, path, layout.suffix)
            )
    raise DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        "A file in the project content is neither the manifest nor an item.",
        details={"repository_path": path.text},
    )
