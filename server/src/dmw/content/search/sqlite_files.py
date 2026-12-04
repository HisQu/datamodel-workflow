"""The SQLite file of each corpus, shared by the entry index and light mode's text index.

    <search index directory>/<collection id>.sqlite

Each user prepares its own tables; the file holds nothing that is not in the
repositories, so a lost file is rebuilt. Connections stay open, one per worker thread and
file: closing the last connection to a WAL file checkpoints it and deletes its `-wal` and
`-shm` files, which cost more than a search.
"""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import time
import weakref
from collections import OrderedDict
from typing import TYPE_CHECKING, Final, final

from dmw.content.search.attached import ExceptDocuments, OnlyDocuments
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from dmw.content.search.attached import DocumentRestriction
    from dmw.kernel.ids import CollectionId

_BUSY_TIMEOUT_MILLISECONDS: Final = 30_000
_WAL_RETRY_SECONDS: Final = 0.01
MAXIMUM_OPEN_FILES_PER_THREAD: Final = 8
"""Each open connection keeps its own page cache; the least recently used one closes."""

type PrepareTables = Callable[[sqlite3.Connection], None]


@final
class CorpusIndexFiles:
    """The corpus files under `directory`, with each thread's open connections. They
    are closed together once nothing refers to this object any more."""

    __slots__ = ("__weakref__", "_connections", "_directory", "_local")

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._local = threading.local()
        self._connections: set[sqlite3.Connection] = set()
        weakref.finalize(self, _close_all, self._connections)

    @contextlib.contextmanager
    def open(
        self, collection_id: CollectionId, prepare: PrepareTables
    ) -> Iterator[sqlite3.Connection]:
        """This thread's connection to the corpus's file, its tables prepared by `prepare`.
        A connection that fails is closed, so the next call opens the file afresh."""
        open_files = self._open_files()
        key = str(collection_id)
        try:
            opened = open_files.pop(key, None)
            if opened is None:
                opened = _OpenFile(self._connect(collection_id))
                if len(open_files) >= MAXIMUM_OPEN_FILES_PER_THREAD:
                    _, oldest = open_files.popitem(last=False)
                    self._connections.discard(oldest.connection)
                    oldest.connection.close()
            open_files[key] = opened  # the most recently used, last
            if prepare not in opened.prepared:
                prepare(opened.connection)
                opened.prepared.add(prepare)
            yield opened.connection
        except sqlite3.Error as error:
            broken = open_files.pop(key, None)
            if broken is not None:
                self._connections.discard(broken.connection)
                broken.connection.close()
            raise _index_failed(error) from error

    def _open_files(self) -> OrderedDict[str, _OpenFile]:
        open_files: OrderedDict[str, _OpenFile] | None = getattr(self._local, "files", None)
        if open_files is None:
            open_files = self._local.files = OrderedDict()
        return open_files

    def _connect(self, collection_id: CollectionId) -> sqlite3.Connection:
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(
                self._directory / f"{collection_id}.sqlite",
                timeout=_BUSY_TIMEOUT_MILLISECONDS / 1000,
                isolation_level=None,
                # Only its own thread uses it; the finalizer closes it from another.
                check_same_thread=False,
            )
        except (OSError, sqlite3.Error) as error:
            raise _index_failed(error) from error
        self._connections.add(connection)
        _switch_to_wal(connection)
        # An open connection keeps the WAL file at its largest; checkpoints truncate it.
        connection.execute("PRAGMA journal_size_limit = 0")
        return connection


def _switch_to_wal(connection: sqlite3.Connection) -> None:
    """SQLite doesn't wait for the lock this switch needs: while another connection reads
    or writes, it fails at once with "database is locked". Tried again within the busy
    timeout, as every other statement waits."""
    deadline = time.monotonic() + _BUSY_TIMEOUT_MILLISECONDS / 1000
    while True:
        try:
            connection.execute("PRAGMA journal_mode = WAL")
        except sqlite3.OperationalError as error:
            if "locked" not in str(error) or time.monotonic() > deadline:
                raise
            time.sleep(_WAL_RETRY_SECONDS)
        else:
            return


def _close_all(connections: set[sqlite3.Connection]) -> None:
    for connection in list(connections):
        connection.close()
    connections.clear()


@final
class _OpenFile:
    __slots__ = ("connection", "prepared")

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.prepared: set[PrepareTables] = set()


def prepare_tables(
    connection: sqlite3.Connection,
    *,
    current: Callable[[sqlite3.Connection], bool],
    create: Callable[[sqlite3.Connection], None],
) -> None:
    """Run `create` under the write lock unless the tables are `current`.

    Opening a current index only reads, so searches don't wait for a long indexing write.
    """
    if current(connection):
        return
    with write_transaction(connection):
        # Recheck after acquiring the write lock: another request may have migrated it.
        if not current(connection):
            create(connection)


def restriction_condition(
    item_id_column: str, restriction: DocumentRestriction | None
) -> tuple[str, tuple[str, ...]]:
    """An SQL condition (with its one parameter) that keeps the documents `restriction`
    leaves: `" AND …"`, or nothing without one. The item IDs travel as one JSON array."""
    match restriction:
        case None:
            return "", ()
        case OnlyDocuments(item_ids=item_ids):
            operator = "IN"
        case ExceptDocuments(item_ids=item_ids):
            operator = "NOT IN"
    listed = compact_json_text(sorted(str(item_id) for item_id in item_ids))
    condition = f" AND {item_id_column} {operator} (SELECT value FROM json_each(?))"  # noqa: S608 - fixed column and operator; the IDs are a parameter
    return condition, (listed,)


def table_names(connection: sqlite3.Connection) -> set[str]:
    return {name for (name,) in connection.execute("SELECT name FROM sqlite_master")}


def write_transaction(connection: sqlite3.Connection) -> contextlib.AbstractContextManager[None]:
    return _transaction(connection, "BEGIN IMMEDIATE")


def read_transaction(connection: sqlite3.Connection) -> contextlib.AbstractContextManager[None]:
    """One snapshot for every statement inside: under WAL, writers don't change it."""
    return _transaction(connection, "BEGIN")


@contextlib.contextmanager
def _transaction(connection: sqlite3.Connection, begin: str) -> Iterator[None]:
    connection.execute(begin)
    try:
        yield
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")


def _index_failed(error: Exception) -> DmwError:
    return DmwError(
        ErrorCode.CONTENT_STORE_FAILED,
        "The corpus search index cannot be read or written.",
        details={"component": "corpus_search_index"},
        cause=error,
    )
