"""Problems kept whole (M1-4; Johannes, 2 Dec 17:22, on store formats: "All three, with
migrations (Recommended)"): batch items, their earlier attempts, chunks and maintained rebuilds
stored a reduced problem; this upgrade rewrites each in the whole shape the log keeps.

It runs at every start (`ThreadsModule.recover`) and never refuses, since a refusal there would
stop the server: it reads raw documents, and a code the registry doesn't know becomes
`failure_unclassified` (`former_problems.py`). Each write is conditional on the old values it
read, so a writer that got there first wins and a second run finds nothing; until it has run,
reads upcast the old shapes themselves. The report is logged before anything changes.

Temporary. Once live's log shows "Problems kept whole: nothing to upgrade" on a deploy (live is
the only installation with stored data), delete this module, `threads/persistence/
former_problems.py` and the `BeforeValidator(upcast_…)` reads in `items.py`, `chunks.py` and
`persistence/maintained_rebuilds.py`. The registry code `failure_unclassified` stays: rewritten
records keep `details.former_code`.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.structured_logging import log_fields
from dmw.threads.batches.persistence.chunks import CHUNKS_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from dmw.threads.persistence.former_problems import former_problem, whole_problem
from dmw.threads.persistence.maintained_rebuilds import MAINTAINED_REBUILDS_COLLECTION_NAME

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

_logger: Final = logging.getLogger(__name__)

_FORMER: Final[Document] = {"problem.code": {"$exists": True}, "problem.title": {"$exists": False}}
_HOLDS_FORMER: Final[Document] = {"$or": [_FORMER, {"earlier_attempts": {"$elemMatch": _FORMER}}]}
"""A record whose problem, or an earlier attempt's, has a code and no title: the reduced shape."""

type _Rewrite = tuple[DocumentCollection, Document, Document]
"""The collection, the record's ID with the old values read, and the whole values."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProblemsKeptWholeReport:
    items: int
    chunks: int
    rebuilds: int
    unclassified: Mapping[str, int] = field(default_factory=dict)
    """Former code → how many problems now read `failure_unclassified`."""

    @property
    def nothing_to_upgrade(self) -> bool:
        return not (self.items or self.chunks or self.rebuilds)


@final
class ProblemsKeptWholeUpgrade:
    __slots__ = ("_chunks", "_items", "_rebuilds")

    def __init__(self, connection: DatabaseConnection) -> None:
        self._items = connection.document_collection(ITEMS_COLLECTION_NAME)
        self._chunks = connection.document_collection(CHUNKS_COLLECTION_NAME)
        self._rebuilds = connection.document_collection(MAINTAINED_REBUILDS_COLLECTION_NAME)

    async def run(self) -> ProblemsKeptWholeReport:
        unclassified: Counter[str] = Counter()
        items = await _rewrites(self._items, unclassified, keep_step=True)
        chunks = await _rewrites(self._chunks, unclassified, keep_step=False)
        rebuilds = await _rewrites(self._rebuilds, unclassified, keep_step=False)
        report = ProblemsKeptWholeReport(
            items=len(items), chunks=len(chunks), rebuilds=len(rebuilds), unclassified=unclassified
        )
        _log(report)
        for collection, query, changes in (*items, *chunks, *rebuilds):
            await collection.update_one(query, {"$set": changes})
        return report


async def _rewrites(
    collection: DocumentCollection, unclassified: Counter[str], *, keep_step: bool
) -> list[_Rewrite]:
    def whole(stored: object) -> object:
        former = former_problem(stored)
        if former is None:
            return stored
        problem = whole_problem(former, keep_step=keep_step)
        details = problem["details"]
        if isinstance(details, dict) and isinstance(details.get("former_code"), str):
            unclassified[str(details["former_code"])] += 1
        return problem

    rewrites: list[_Rewrite] = []
    for document in await collection.find_many(_HOLDS_FORMER, sort=(), limit=None):
        changes: Document = {}
        if former_problem(document.get("problem")) is not None:
            changes["problem"] = whole(document["problem"])
        attempts = document.get("earlier_attempts")
        if isinstance(attempts, list):
            upgraded = [
                {**attempt, "problem": whole(attempt.get("problem"))}
                if isinstance(attempt, dict)
                else attempt
                for attempt in attempts
            ]
            if upgraded != attempts:
                changes["earlier_attempts"] = upgraded
        query: Document = {"_id": document["_id"], **{key: document[key] for key in changes}}
        rewrites.append((collection, query, changes))
    return rewrites


def _log(report: ProblemsKeptWholeReport) -> None:
    for former_code, count in sorted(report.unclassified.items()):
        _logger.warning(
            "Problems kept whole: stored problems under a code DMW no longer has now read "
            "'failure_unclassified'",
            extra=log_fields(former_code=former_code, problems=count),
        )
    _logger.info(
        "Problems kept whole: %s",
        "nothing to upgrade" if report.nothing_to_upgrade else "upgraded",
        extra=log_fields(items=report.items, chunks=report.chunks, rebuilds=report.rebuilds),
    )
