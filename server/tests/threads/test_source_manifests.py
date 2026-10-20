"""Immutable publication must not replace a manifest an active reader holds open."""

from __future__ import annotations

from contextlib import closing
from typing import TYPE_CHECKING

from dmw.threads.source_inputs.manifests import ManifestBuilder, open_manifest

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
