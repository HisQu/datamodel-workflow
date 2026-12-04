"""Item file paths that follow from the item's ID alone (D-3).

    <directory>/<shard>/<item id><suffix>

The shard is the item ID's last two hexadecimal digits, which are random, so one changed
item rewrites one small tree instead of a tree of every item of its kind. Renaming an item
never moves it.
"""

from __future__ import annotations

import re
from typing import Final

from dmw.content.versioning.ports import RepositoryPath
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId

_SHARD_DIGITS: Final = 2
_SHARDED_FILE_NAME: Final = re.compile(r"(?P<shard>[0-9a-f]{2})/(?P<item_id>[0-9a-f-]{36})")


def sharded_item_path(directory: RepositoryPath, item_id: ItemId, suffix: str) -> RepositoryPath:
    text = str(item_id)
    return RepositoryPath(f"{directory}/{text[-_SHARD_DIGITS:]}/{text}{suffix}")


def item_id_of_sharded_path(directory: RepositoryPath, path: RepositoryPath, suffix: str) -> ItemId:
    """The item ID a path under `directory` names; `STORED_CONTENT_INVALID` if it is not
    an item path, so a stray file is reported, never read as an item."""
    relative = path.text.removeprefix(f"{directory}/")
    match = (
        _SHARDED_FILE_NAME.fullmatch(relative.removesuffix(suffix))
        if relative != path.text and relative.endswith(suffix)
        else None
    )
    if match is None or not match.group("item_id").endswith(match.group("shard")):
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            f"A file in '{directory}' is not at an item path.",
            details={"repository_path": path.text},
        )
    try:
        return ItemId.parse(match.group("item_id"))
    except DmwError as error:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "An item path holds an invalid item ID.",
            details={"repository_path": path.text},
            cause=error,
        ) from error
