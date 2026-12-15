"""Searching Runs: their titles, then their entries' words, in pages (threads.md T-14)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.services.thread_reads.read_values import (
    SNIPPET_CHARACTERS,
    SearchHit,
    ThreadSearchPage,
    search_snippet,
)

if TYPE_CHECKING:
    from dmw.threads.domain.run_scope import RunScope
    from dmw.threads.persistence.storage import ThreadsStorage

SEARCH_LIMIT_MAXIMUM: Final = 100


async def search_page(  # noqa: PLR0913 - the query, its page, and the Run it leaves out
    storage: ThreadsStorage,
    runs: RunScope,
    query: str,
    *,
    limit: int,
    offset: int,
    exclude: ThreadId | None,
) -> ThreadSearchPage:
    """Titles, then owning entries, each once, with one bounded lookahead, of the Runs
    `runs` covers (`RunVisibility.scope`).

    Text-score ties use the stored ID. New writes may change subsequent search pages;
    exact entry reads always name immutable references.
    """
    if not query.strip() or len(query) > SNIPPET_CHARACTERS * 3:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A search query has 1 to 480 characters.",
            details={"field": "query"},
        )
    if offset < 0:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "A search page starts at offset 0 or later.",
            details={"field": "offset"},
        )
    if not runs.whole_projects and not runs.own_runs:
        return ThreadSearchPage((), None)
    bounded = min(max(limit, 1), SEARCH_LIMIT_MAXIMUM)
    title_count = await storage.threads.count_title_matches(runs, query, exclude_thread=exclude)
    titles = (
        (
            await storage.threads.search_titles(
                runs,
                query,
                limit=bounded + 1,
                offset=offset,
                exclude_thread=exclude,
            )
        )
        if offset < title_count
        else []
    )
    hits = [
        SearchHit(
            entry=None,
            thread_id=thread.thread_id,
            thread_title=thread.title,
            author_user_id=None,
            at=thread.created_at.isoformat(),
            snippet=thread.title,
        )
        for thread in titles
    ]
    titles_by_id = {thread.thread_id: thread.title for thread in titles}
    remaining = bounded + 1 - len(hits)
    matches = (
        await storage.entries.search(
            runs,
            query,
            limit=remaining,
            offset=max(offset - title_count, 0),
            exclude_thread=exclude,
        )
        if remaining > 0
        else []
    )
    for stored in matches:
        thread_id = ThreadId(stored.thread_id)
        if thread_id not in titles_by_id:
            record = await storage.threads.find(thread_id)
            titles_by_id[thread_id] = record.title if record is not None else ""
        author = stored.author.get("user_id")
        hits.append(
            SearchHit(
                entry=ThreadEntryRef(thread_id=thread_id, entry_number=stored.number),
                thread_id=thread_id,
                thread_title=titles_by_id[thread_id],
                author_user_id=author if isinstance(author, str) else None,
                at=stored.at.isoformat(),
                snippet=search_snippet(stored.search_text or "", query),
            )
        )
    return ThreadSearchPage(
        tuple(hits[:bounded]), offset + bounded if len(hits) > bounded else None
    )
