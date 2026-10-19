"""Where things are in a corpus commit's tree (D-3).

    corpus.json                          format, collection ID, segmentation
    documents/<shard>/<item id>.json     one file per document

A document's path follows from its item ID alone, so renaming (a new key) never moves
it. The shard is the item ID's last two hexadecimal digits, which are random, so one
changed document rewrites one small tree instead of a tree of the whole corpus.
"""

from __future__ import annotations

import re
from typing import Final

from dmw.content.versioning.ports import RepositoryPath
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

CORPUS_MANIFEST_PATH: Final = RepositoryPath("corpus.json")
DOCUMENTS_DIRECTORY: Final = RepositoryPath("documents")
DOCUMENT_FILE_SUFFIX: Final = ".json"
_SHARD_DIGITS: Final = 2
_DOCUMENT_PATH_PATTERN: Final = re.compile(
    r"documents/(?P<shard>[0-9a-f]{2})/(?P<item_id>[0-9a-f-]{36})\.json"
)


def document_path(item_id: ItemId) -> RepositoryPath:
    text = str(item_id)
    return RepositoryPath(
        f"{DOCUMENTS_DIRECTORY}/{text[-_SHARD_DIGITS:]}/{text}{DOCUMENT_FILE_SUFFIX}"
    )


def item_id_of_document_path(path: RepositoryPath) -> ItemId:
    """The item ID a document path names; `STORED_CONTENT_INVALID` for any other file."""
    match = _DOCUMENT_PATH_PATTERN.fullmatch(path.text)
    if match is None or not match.group("item_id").endswith(match.group("shard")):
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A file in the documents directory is not at a document path.",
            details={"repository_path": path.text},
        )
    try:
        return ItemId.parse(match.group("item_id"))
    except DmwError as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A document path holds an invalid item ID.",
            details={"repository_path": path.text},
            cause=error,
        ) from error
