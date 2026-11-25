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

from dmw.content.project.item_kinds import item_location_of_path
from dmw.content.versioning.branch_operations import HISTORY_SEARCH_LIMIT
from dmw.content.versioning.ports import FileChangeKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.versioning.ports import CommitSummary, VersionStore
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
    store: VersionStore,
    *,
    base: GitObjectId,
    head: GitObjectId,
    read_library_blob_at: Callable[[GitObjectId], BlobReader],
) -> dict[ItemId, LibraryEdit]:
    """The library edits among the items the commits from `base` to `head` add, each with its
    library version's content. The newest commit that added an item's file decides it, so an
    item removed and made again under its ID is judged by its own commit. The version is read
    in the libraries pinned at that commit (`read_library_blob_at`), so a pin the change set
    adds before or drops after the edit changes nothing; one no library holds any more is left
    out, compared with nothing, as an added item."""
    decided: dict[ItemId, LibraryEdit | None] = {}
    for summary in _commits_since(store, base=base, head=head):
        recorded = dict(_trailers(summary.message))
        read_library_blob: BlobReader | None = None
        for item_id in _added_items(store, summary):
            if item_id in decided:
                continue
            source = recorded.get(item_id)
            content = None
            if source is not None:
                read_library_blob = read_library_blob or read_library_blob_at(summary.commit)
                content = read_library_blob(source.version)
            decided[item_id] = (
                None if source is None or content is None else (LibraryEdit(source, content))
            )
    return {item_id: edit for item_id, edit in decided.items() if edit is not None}


def _commits_since(
    store: VersionStore, *, base: GitObjectId, head: GitObjectId
) -> Iterator[CommitSummary]:
    """`head`'s first-parent line, newest first, down to the first commit `base` holds; a
    line longer than `HISTORY_SEARCH_LIMIT` is refused, never read in part."""
    commit: GitObjectId | None = head
    for _ in range(HISTORY_SEARCH_LIMIT):
        if commit is None or store.merge_base(commit, base) == commit:
            return
        summary = store.commit_summary(commit)
        if summary is None:
            return
        yield summary
        commit = summary.parents[0] if summary.parents else None
    raise DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        "The change set has too many commits to read which items change library items.",
        details={"base": str(base), "head": str(head)},
    )


def _added_items(store: VersionStore, summary: CommitSummary) -> set[ItemId]:
    """The items whose file `summary`'s commit adds to its first parent's tree; one it only
    moves to another path is changed, not added."""
    parent = summary.parents[0] if summary.parents else None
    added: set[ItemId] = set()
    removed: set[ItemId] = set()
    for change in store.changed_files(parent, summary.commit):
        location = item_location_of_path(change.path)
        if location is None:
            continue
        if change.kind is FileChangeKind.ADDED:
            added.add(location.item_id)
        elif change.kind is FileChangeKind.REMOVED:
            removed.add(location.item_id)
    return added - removed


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
