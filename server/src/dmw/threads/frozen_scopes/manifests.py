"""Disk-backed reference sets. SQLite bounds sorting, algebra and paging in memory.

Only reference, type, text hash and length are retained. Publication is atomic; a
failed preparation never leaves a readable partial manifest. Bodies remain in content.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.kernel.digests import sha256_digest
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms.rfc8785 import jcs_text
from dmw.threads.frozen_scopes.models import FrozenUnit, UnitKind, exceeds_its_unit

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from pydantic import JsonValue


class ManifestBuilder:
    def __init__(self, directory: Path, maximum_units: int) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(prefix="building-", suffix=".sqlite", dir=directory)
        os.close(handle)
        self.path = Path(name)
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.execute("PRAGMA cache_size = -2048")
        self.connection.execute("PRAGMA temp_store = FILE")
        self.maximum_units = maximum_units
        self._tables = 0
        self._counts: dict[str, int] = {}

    def table(self) -> str:
        self._tables += 1
        name = f"scope_{self._tables}"
        self.connection.execute(
            f"CREATE TABLE {name} (unit TEXT PRIMARY KEY, kind TEXT, "
            "text_sha256 TEXT, size_bytes INTEGER)"
        )
        self._counts[name] = 0
        return name

    def add(self, table: str, reference: str, kind: UnitKind, text: str) -> None:
        body = text.encode("utf-8")
        if exceeds_its_unit(kind, len(body)):
            raise DmwError(ErrorCode.CONTENT_LIMIT_EXCEEDED, "A source unit exceeds 1 MiB.")
        inserted = self.connection.execute(
            f"INSERT OR IGNORE INTO {table} VALUES (?, ?, ?, ?)",  # noqa: S608 - private generated table names
            (reference, kind, sha256_digest(body), len(body)),
        )
        self._counts[table] += inserted.rowcount
        self.check_limit(table)

    def check_limit(self, table: str) -> int:
        count = self._counts[table]
        if count > self.maximum_units:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "The source scope exceeds maximum_scope_units.",
                details={"limit": self.maximum_units, "count": count},
            )
        return count

    def units(self, table: str) -> Iterator[FrozenUnit]:
        for row in self.connection.execute(f"SELECT * FROM {table} ORDER BY unit"):  # noqa: S608 - private generated table names
            yield FrozenUnit(unit=row[0], kind=row[1], text_sha256=row[2], size_bytes=row[3])

    def keep(self, table: str, references: Iterable[str]) -> str:
        """A new table of the units of `table` whose reference is one of `references`."""
        result = self.table()
        self.connection.executemany(
            f"INSERT OR IGNORE INTO {result} SELECT * FROM {table} WHERE unit = ?",  # noqa: S608 - generated table names
            ((reference,) for reference in references),
        )
        self._counts[result] = int(
            self.connection.execute(f"SELECT count(*) FROM {result}").fetchone()[0]  # noqa: S608 - generated table name
        )
        return result

    def combine(self, operation: str, tables: list[str]) -> str:
        result = self.table()
        # Operations and table names originate here, never from a request.
        selects = [f"SELECT * FROM {table}" for table in tables]  # noqa: S608 - generated table names
        sql = f" {operation} ".join(selects)
        self.connection.execute(f"INSERT INTO {result} {sql}")
        self._counts[result] = int(
            self.connection.execute(f"SELECT count(*) FROM {result}").fetchone()[0]  # noqa: S608 - generated table name
        )
        self.check_limit(result)
        return result

    def publish(self, table: str, versions: JsonValue) -> tuple[str, int]:
        count = self.check_limit(table)
        digest = hashlib.sha256((jcs_text(versions) + "\n").encode())
        for unit in self.units(table):
            digest.update((jcs_text(unit.model_dump(mode="json")) + "\n").encode())
        hexadecimal = digest.hexdigest()
        self.connection.execute(f"ALTER TABLE {table} RENAME TO units")
        for index in range(1, self._tables + 1):
            if f"scope_{index}" != table:
                self.connection.execute(f"DROP TABLE scope_{index}")
        self.connection.commit()
        self.connection.close()
        destination = self.path.parent / f"{hexadecimal}.sqlite"
        if destination.is_file():
            self.path.unlink()
        else:
            try:
                self.path.rename(destination)
            except (FileExistsError, PermissionError):
                # Another freeze may have published the same digest. On Windows,
                # replacing its file would fail while a connector page holds it open.
                if not destination.is_file():
                    raise
                self.path.unlink()
        return "sha256:" + hexadecimal, count

    def close(self) -> None:
        self.connection.close()
        self.path.unlink(missing_ok=True)


ORDINAL_STRIDE: Final = 256
"""How far apart the unit keys a reader keeps are (`units_from`)."""


def ordered_units(connection: sqlite3.Connection) -> Iterator[FrozenUnit]:
    """Every unit of a published manifest, in unit order."""
    for row in connection.execute(
        "SELECT unit, kind, text_sha256, size_bytes FROM units ORDER BY unit"
    ):
        yield FrozenUnit.model_validate(dict(row))


def units_from(
    connection: sqlite3.Connection, kept: Sequence[str], index: int, limit: int
) -> list[FrozenUnit]:
    """Up to `limit` units of a published manifest from the one at `index`, in unit order.
    `kept` is every `ORDINAL_STRIDE`th unit key in that order, from the reader's one pass over
    the manifest. The read starts at the kept key before `index`, at most `ORDINAL_STRIDE` rows
    away, not at the manifest's start, so reading a whole scope by index stays linear."""
    if not 0 <= index // ORDINAL_STRIDE < len(kept):
        return []
    rows = connection.execute(
        "SELECT unit, kind, text_sha256, size_bytes FROM units WHERE unit >= ? "
        "ORDER BY unit LIMIT ? OFFSET ?",
        (kept[index // ORDINAL_STRIDE], limit, index % ORDINAL_STRIDE),
    )
    return [FrozenUnit.model_validate(dict(row)) for row in rows]


def open_manifest(directory: Path, digest: str) -> sqlite3.Connection:
    # FrozenScope validates the digest before it reaches this internal boundary.
    file = directory / f"{digest.removeprefix('sha256:')}.sqlite"
    if not file.is_file():
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "The frozen source manifest is unavailable.")
    connection = sqlite3.connect(f"{file.as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection
