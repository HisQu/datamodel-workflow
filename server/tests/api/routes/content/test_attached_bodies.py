"""The attached-data filter as the search and the document lists read it from their query
(`attached_bodies.py`), checked without a corpus."""

from __future__ import annotations

import pytest

from dmw.api.routes.content.attached_bodies import AttachedFilterFields
from dmw.content.public.corpus import AttachedWith, LabelPlace, LabelRef
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId


def test_a_label_named_with_a_segment_type_must_lie_there() -> None:
    """v1's header and subentry labels side by side: `head:<label>` lies in the head, a bare
    label wherever the search is limited to."""
    labels = ItemId.generate()
    fields = AttachedFilterFields(label=[f"head:{labels}#person", f"{labels}#place"])
    assert fields.attached_filter() == AttachedWith(
        frozenset(),
        frozenset({LabelRef(labels, "place")}),
        frozenset(),
        accepted_only=False,
        placed=frozenset({LabelPlace(LabelRef(labels, "person"), "head")}),
    )


def test_a_placed_label_beside_nothing_attached_is_refused() -> None:
    with pytest.raises(DmwError):
        AttachedFilterFields(
            attached=["none"], label=[f"head:{ItemId.generate()}#person"]
        ).attached_filter()
