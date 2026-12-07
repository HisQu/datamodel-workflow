"""Collection version and segment references: one canonical form each (NFR-16)."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import (
    GitObjectId,
    SegmentRef,
    SegmentStep,
    VersionRef,
)

ITEM_ID_TEXT: Final = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a"
OBJECT_ID: Final = "3b18e512dba79e4c8300dd08aeb37f8e728b8dad"


@pytest.mark.parametrize(
    ("path", "steps"),
    [
        ("subentry.2/clause.1", (SegmentStep("subentry", 2), SegmentStep("clause", 1))),
        ("head", (SegmentStep("head", None),)),  # a single segment has no ordinal
    ],
)
def test_segment_reference_round_trips_with_nested_path(
    path: str, steps: tuple[SegmentStep, ...]
) -> None:
    text = f"{ITEM_ID_TEXT}@{OBJECT_ID}#{path}"

    reference = SegmentRef.parse(text)

    assert reference.document == VersionRef(ItemId.parse(ITEM_ID_TEXT), GitObjectId(OBJECT_ID))
    assert reference.segment_path.steps == steps
    assert str(reference) == text


@pytest.mark.parametrize(
    "path",
    [
        "#",
        "#Head",
        "#head/",
        "#subentry.0",
        "#subentry.01",
        "#subentry.-1",
        "#sub entry",
        "#a//b",
        "",
    ],
)
def test_non_canonical_segment_paths_are_rejected(path: str) -> None:
    with pytest.raises(DmwError) as raised:
        SegmentRef.parse(f"{ITEM_ID_TEXT}@{OBJECT_ID}{path}")

    assert raised.value.code is ErrorCode.INVALID_VERSION_REFERENCE
