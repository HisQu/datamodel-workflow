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

from dmw.content.project.item_kinds import item_paths
from dmw.content.versioning.branch_operations import HISTORY_SEARCH_LIMIT
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterator, Mapping

    from dmw.content.process.definition_context import BlobReader
    from dmw.content.project.item_kinds import ItemLocation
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
    added: Collection[ItemLocation],
    read_library_blob_at: Callable[[GitObjectId], BlobReader],
) -> dict[ItemLocation, LibraryEdit]:
    """The library edits among `added`, the items the diff from `base` to `head` adds, by item
    and kind (two kinds may share an ID), each with its library version's content. Each is
    decided by the newest commit on `head`'s line whose first parent holds it at none of its
    paths: a library edit where that commit's trailer names it, so an item made again under an
    ID is judged by its own commit. The version is read with the libraries pinned at that
    commit, else at its parent, as its edit found it (`read_library_blob_at`); one no library
    holds any more is left out, compared with nothing.
    The walk ends once every item is decided."""
    undecided = set(added)
    edits: dict[ItemLocation, LibraryEdit] = {}
    for summary in _commits_since(store, base=base, head=head) if undecided else ():
        parent = summary.parents[0] if summary.parents else None
        recorded = dict(_trailers(summary.message))
        for location in list(undecided):
            if _holds(store, parent, location):
                continue
            undecided.discard(location)
            source = recorded.get(location.item_id)
            content = None if source is None else _source(read_library_blob_at, summary, source)
            if source is not None and content is not None:
                edits[location] = LibraryEdit(source, content)
        if not undecided:
            break
    return edits


def _commits_since(
    store: VersionStore, *, base: GitObjectId, head: GitObjectId
) -> Iterator[CommitSummary]:
    """`head`'s first-parent line, newest first, down to the first commit `base` holds; a
    line of more than `HISTORY_SEARCH_LIMIT` commits is refused, never read in part."""
    commit: GitObjectId | None = head
    read = 0
    while commit is not None and store.merge_base(commit, base) != commit:
        if read == HISTORY_SEARCH_LIMIT:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "The change set has too many commits to read which items change library items.",
                details={"base": str(base), "head": str(head)},
            )
        summary = store.commit_summary(commit)
        if summary is None:
            return
        read += 1
        yield summary
        commit = summary.parents[0] if summary.parents else None


def _holds(store: VersionStore, commit: GitObjectId | None, location: ItemLocation) -> bool:
    paths = item_paths(location.kind, location.item_id)
    return commit is not None and any(store.read_file(commit, path) is not None for path in paths)


def _source(
    read_library_blob_at: Callable[[GitObjectId], BlobReader],
    summary: CommitSummary,
    source: VersionRef,
) -> bytes | None:
    """The library version's content as the libraries pinned at the commit hold it, else at its
    parent: an edit that drops the pin in the same commit found it there."""
    for commit in (summary.commit, *summary.parents[:1]):
        content = read_library_blob_at(commit)(source.version)
        if content is not None:
            return content
    return None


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
