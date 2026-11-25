"""Which new items of a change set are the project's own version of a library item (ADR-0037 D7).

Only the writer knows: a derivation of a library version, a library Workflow copied on the
way, or a new Workflow under a name only a pinned library holds (WN-3c). A new item that
merely records library ancestry stays new. So the commit that writes such an item records it
in a trailer, `DMW-Library-Edit: <item ID> <library version>`, as a merge records its change
set, and a review reads the trailers of the change set's commits instead of guessing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.versioning.branch_operations import HISTORY_SEARCH_LIMIT
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import GitObjectId

LIBRARY_EDIT_TRAILER: Final = "DMW-Library-Edit"


@dataclass(frozen=True, slots=True)
class LibraryEdit:
    """A new item that changes a library version: the version, and its content to compare with."""

    source: VersionRef
    content: bytes


def library_edit_trailers(sources: Mapping[ItemId, VersionRef]) -> str:
    """The trailer lines a commit message ends with for the library edits it writes."""
    lines = [f"{LIBRARY_EDIT_TRAILER}: {item_id} {source}" for item_id, source in sources.items()]
    return "\n\n" + "\n".join(lines) if lines else ""


def library_edits(
    store: VersionStore, *, base: GitObjectId, head: GitObjectId, read_library_blob: BlobReader
) -> dict[ItemId, LibraryEdit]:
    """The library edits the commits from `base` to `head` record, each with its library
    version's content, read by `read_library_blob` (the libraries pinned at `head`, so a pin
    the change set added counts). One whose version no library holds any more is left out: it
    is compared with nothing, as an added item."""
    recorded: dict[ItemId, VersionRef] = {}
    commit: GitObjectId | None = head
    for _ in range(HISTORY_SEARCH_LIMIT):
        if commit is None or store.merge_base(commit, base) == commit:
            break
        summary = store.commit_summary(commit)
        if summary is None:
            break
        for item_id, source in _trailers(summary.message):
            recorded.setdefault(item_id, source)
        commit = summary.parents[0] if summary.parents else None
    edits: dict[ItemId, LibraryEdit] = {}
    for item_id, source in recorded.items():
        content = read_library_blob(source.version)
        if content is not None:
            edits[item_id] = LibraryEdit(source, content)
    return edits


def _trailers(message: str) -> list[tuple[ItemId, VersionRef]]:
    prefix = f"{LIBRARY_EDIT_TRAILER}: "
    found: list[tuple[ItemId, VersionRef]] = []
    for line in message.splitlines():
        if not line.startswith(prefix):
            continue
        item, _, source = line.removeprefix(prefix).strip().partition(" ")
        try:
            found.append((ItemId.parse(item), VersionRef.parse(source)))
        except DmwError:
            continue
    return found
