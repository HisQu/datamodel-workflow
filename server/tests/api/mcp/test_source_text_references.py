"""Spec: threads.md T-3a, "A document key is a key" (users' Runs, 30 Nov: files named with "@"
answered `resource_not_found` to `read_source_text`). An exact version or segment reference is
read as one; any other text, a file name with "@" in it included, is a document key. Pure."""

from __future__ import annotations

from dmw.api.mcp.tools.corpus import exact_reference
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import SegmentRef, VersionRef

BLOB = "a" * 40


def test_an_exact_version_or_segment_reference_is_read_as_one() -> None:
    document = f"{ItemId.generate()}@{BLOB}"

    assert exact_reference(document) == VersionRef.parse(document)
    found = exact_reference(f"{document}#page.1")
    assert isinstance(found, SegmentRef)
    assert found.document == VersionRef.parse(document)


def test_a_file_name_with_an_at_sign_is_a_document_key() -> None:
    for key in ("brief@1520.txt", "urkunde@kloster.xml", "@notes.md", "a@b@c.txt"):
        assert exact_reference(key) is None
