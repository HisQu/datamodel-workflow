"""What a branch has held: its head and first-parent ancestors, newest first (CP-12).

The one reader of merged history. On `main` a first-parent commit is a merge or the start, so
what `main` held is what curators merged (P-5). Each question below walks the history once and
stops as soon as it has its answer; every walk is bounded by the caller's `limit`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Sequence

    from dmw.content.versioning.ports import CommitSummary, RepositoryPath, VersionStore
    from dmw.kernel.ids import UserId
    from dmw.kernel.refs import GitObjectId


@final
class FirstParentHistory:
    __slots__ = ("_head", "_limit", "_store")

    def __init__(self, store: VersionStore, head: GitObjectId, limit: int) -> None:
        self._store = store
        self._head = head
        self._limit = limit

    def commits(self) -> list[CommitSummary]:
        """The head and its first-parent ancestors, newest first, at most `limit`."""
        return self._store.first_parent_history(self._head, self._limit)

    def contains(self, commit: GitObjectId) -> bool:
        """Whether `commit` is on the history."""
        return any(summary.commit == commit for summary in self.commits())

    def held(self, paths: Sequence[RepositoryPath], blob: GitObjectId) -> bool:
        """Whether the item at `paths` was ever this blob on the history."""
        return any(found == blob for _, found in self._blobs(paths))

    def introduced(self, paths: Sequence[RepositoryPath], blob: GitObjectId) -> GitObjectId | None:
        """The oldest commit of the newest unbroken run whose tree holds this blob at `paths`:
        the merge that brought it (P-13); `None` if the history never held it."""
        introduced: GitObjectId | None = None
        for commit, found in self._blobs(paths):
            if found == blob:
                introduced = commit
            elif introduced is not None:
                break
        return introduced

    def held_blobs(self, paths: Sequence[RepositoryPath]) -> dict[GitObjectId, GitObjectId]:
        """Every blob the item at `paths` was on the history, newest first, each once, with the
        merge that brought it in its newest run."""
        versions: dict[GitObjectId, GitObjectId] = {}
        run_blob: GitObjectId | None = None
        run_counts = False
        for commit, blob in self._blobs(paths):
            if blob != run_blob:
                run_blob = blob
                run_counts = blob is not None and blob not in versions
            if run_counts and blob is not None:
                versions[blob] = commit
        return versions

    def authors_until(self, stops: Collection[GitObjectId]) -> frozenset[UserId] | None:
        """Who committed from the head back to a commit of `stops`; `None` if no stop is
        within `limit`."""
        authors: set[UserId] = set()
        for summary in self.commits():
            if summary.commit in stops:
                return frozenset(authors)
            if summary.author is not None:
                authors.add(summary.author)
        return None

    def since(self, known: GitObjectId | None, start: GitObjectId | None) -> list[CommitSummary]:
        """The commits after `known`, newest first, none before `start` (`start` included),
        read in pages that grow from `limit` until one of them, or the history's end, is
        reached."""
        page = self._limit
        while True:
            summaries = self._store.first_parent_history(self._head, page)
            commits = [summary.commit for summary in summaries]
            if known in commits:
                return summaries[: commits.index(known)]
            if start in commits:
                return summaries[: commits.index(start) + 1]
            if len(summaries) < page:
                return summaries
            page *= 4

    def _blobs(
        self, paths: Sequence[RepositoryPath]
    ) -> Iterator[tuple[GitObjectId, GitObjectId | None]]:
        """Each commit with the blob at the first of `paths` its tree holds, or `None`."""
        for summary in self.commits():
            found = next(
                (
                    stored.blob
                    for path in paths
                    if (stored := self._store.read_file(summary.commit, path)) is not None
                ),
                None,
            )
            yield summary.commit, found
