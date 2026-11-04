"""Immutable publication must not replace a manifest an active reader holds open, and a reader
finds a unit by its index without reading the manifest from its start."""

from __future__ import annotations

from contextlib import closing
from typing import TYPE_CHECKING

from dmw.threads.frozen_scopes.manifests import (
    ORDINAL_STRIDE,
    ManifestBuilder,
    open_manifest,
    units_from,
)

if TYPE_CHECKING:
    from pathlib import Path


def _publish(directory: Path) -> tuple[str, int]:
    builder = ManifestBuilder(directory, 10)
    try:
        table = builder.table()
        builder.add(table, "urn:fictional:one", "document", "One invented note.")
        builder.add(table, "urn:fictional:two", "document", "Another invented note.")
        return builder.publish(table, {"rendering_version": 1})
    finally:
        builder.close()


def test_identical_publication_keeps_an_existing_reader_valid(tmp_path: Path) -> None:
    digest, count = _publish(tmp_path)
    assert count == 2
    with closing(open_manifest(tmp_path, digest)) as reading:
        cursor = reading.execute("SELECT * FROM units ORDER BY unit")
        first = cursor.fetchone()
        assert _publish(tmp_path) == (digest, count)
        assert first["unit"] == "urn:fictional:one"
        assert cursor.fetchone()["unit"] == "urn:fictional:two"
    assert len(list(tmp_path.iterdir())) == 1


def test_a_unit_is_found_by_its_index_in_bounded_steps_wherever_it_sits(tmp_path: Path) -> None:
    """Sol r1 S1, 3 Nov: a tool run reads a scope's files by index, 128 at a time, up to
    maximum_scope_units (200,000). A read near the manifest's end must cost about what one near
    its start does, or reading a whole scope grows with the square of its size."""
    count = 20_000
    builder = ManifestBuilder(tmp_path, count)
    try:
        table = builder.table()
        for number in range(count):
            builder.add(table, f"urn:fictional:unit:{number:06d}", "segment", f"Text {number}.")
        digest, _ = builder.publish(table, {"rendering_version": 1})
    finally:
        builder.close()
    with closing(open_manifest(tmp_path, digest)) as reading:
        ordered = [row["unit"] for row in reading.execute("SELECT unit FROM units ORDER BY unit")]
        kept = ordered[::ORDINAL_STRIDE]
        for index in (0, 1, ORDINAL_STRIDE - 1, ORDINAL_STRIDE, count - 1):
            assert [unit.unit for unit in units_from(reading, kept, index, 1)] == [ordered[index]]
        across = units_from(reading, kept, ORDINAL_STRIDE - 2, 4)
        assert [unit.unit for unit in across] == ordered[ORDINAL_STRIDE - 2 : ORDINAL_STRIDE + 2]
        assert units_from(reading, kept, count, 1) == []

        thousands_of_steps = 0

        def counted() -> int:
            nonlocal thousands_of_steps
            thousands_of_steps += 1
            return 0

        reading.set_progress_handler(counted, 1000)
        for index in range(count - 128, count):
            units_from(reading, kept, index, 1)
        reading.set_progress_handler(None, 0)
    # From the manifest's start these 128 reads step past about 2.5 million rows, several
    # million SQLite steps; from the kept key before each, past at most 128 * ORDINAL_STRIDE.
    assert thousands_of_steps < 1000
