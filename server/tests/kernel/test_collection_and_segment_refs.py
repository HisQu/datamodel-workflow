"""Collection version and segment references: one canonical form each (NFR-16)."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import (
    CollectionVersionRef,
    GitObjectId,
    SegmentPath,
    SegmentRef,
    SegmentStep,
    VersionRef,
)

ITEM_ID_TEXT: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a"
OBJECT_ID: Final = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"


def test_collection_version_reference_round_trips() -> None:
    reference = CollectionVersionRef(CollectionId.generate(), GitObjectId(OBJECT_ID))

    assert CollectionVersionRef.parse(str(reference)) == reference


def test_segment_reference_round_trips_with_nested_path() -> None:
    text = f"{ITEM_ID_TEXT}@{OBJECT_ID}#subentry.2/clause.1"

    reference = SegmentRef.parse(text)

    assert reference.document == VersionRef(ItemId.parse(ITEM_ID_TEXT), GitObjectId(OBJECT_ID))
    assert reference.segment_path.steps == (
        SegmentStep("subentry", 2),
        SegmentStep("clause", 1),
    )
    assert str(reference) == text


def test_single_segment_has_no_ordinal() -> None:
    assert SegmentPath.parse("head").steps == (SegmentStep("head", None),)


@pytest.mark.parametrize(
    "path_text",
    ["", "Head", "head/", "subentry.0", "subentry.01", "subentry.-1", "sub entry", "a//b"],
)
def test_non_canonical_segment_paths_are_rejected(path_text: str) -> None:
    with pytest.raises(DmwError) as raised:
        SegmentRef.parse(f"{ITEM_ID_TEXT}@{OBJECT_ID}#{path_text}")

    assert raised.value.code is ErrorCode.INVALID_VERSION_REFERENCE


def test_segment_reference_needs_its_separator() -> None:
    with pytest.raises(DmwError) as raised:
        SegmentRef.parse(f"{ITEM_ID_TEXT}@{OBJECT_ID}")

    assert raised.value.code is ErrorCode.INVALID_VERSION_REFERENCE


def test_collection_reference_reports_which_part_is_invalid() -> None:
    with pytest.raises(DmwError) as raised:
        CollectionVersionRef.parse(f"{ITEM_ID_TEXT}@not-a-commit")

    assert raised.value.details["invalid_part"] == "commit"
