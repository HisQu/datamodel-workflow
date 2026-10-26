"""Where things are in a corpus commit's tree (D-3).

    corpus.json                          format, collection ID, segmentation
    documents/<shard>/<item id>.json     one file per document

A document's path follows from its item ID alone (`versioning/sharded_paths.py`), so
renaming (a new key) never moves it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.versioning.ports import RepositoryPath
from dmw.content.versioning.sharded_paths import item_id_of_sharded_path, sharded_item_path

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId

CORPUS_MANIFEST_PATH: Final = RepositoryPath("corpus.json")
DOCUMENTS_DIRECTORY: Final = RepositoryPath("documents")
DOCUMENT_FILE_SUFFIX: Final = ".json"


def document_path(item_id: ItemId) -> RepositoryPath:
    return sharded_item_path(DOCUMENTS_DIRECTORY, item_id, DOCUMENT_FILE_SUFFIX)


def is_document_path(path: RepositoryPath) -> bool:
    return path.text.startswith(f"{DOCUMENTS_DIRECTORY.text}/")


def item_id_of_document_path(path: RepositoryPath) -> ItemId:
    """The item ID a document path names; `STORED_CONTENT_INVALID` for any other file."""
    return item_id_of_sharded_path(DOCUMENTS_DIRECTORY, path, DOCUMENT_FILE_SUFFIX)
