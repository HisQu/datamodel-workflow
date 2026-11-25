"""A library copy in a review (ADR-0037 D7; IM-THREAD, "what changes in readable terms"):
the project's own version of a library item is a new file, and its review says it changes
that item. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import DeriveItem, ItemLocation, ProjectItemKind
from dmw.content.public.reviews import UnitChange, UnitKind
from dmw.content.public.versioning import FileChangeKind
from dmw.content.reviews.units import OtherItemChange, UnitInputs, review_units
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId
from tests.content.process.library_derivation_support import (
    changed_step,
    library_with_root,
    pinning_project,
    proposed,
)

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.reviews import ReviewUnit


@pytest.mark.asyncio
async def test_a_library_copy_reads_as_a_change_of_the_library_item_it_derives_from(
    content_module: ContentModule,
) -> None:
    """Spec: IM-THREAD ("what changes in readable terms"), found on 25 Nov: an edit Run's
    review listed an edited library process schema as "new". Each copy a derivation makes is
    a new file of the project (D7), and the review says it changes the library item: the diff
    names that library version and compares the copy with it, so only the edited field shows,
    and the copy's review unit is a change, not an addition."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )

    view = await proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=library.root,
            )
        ],
    )

    copies = {
        item.item_id: item
        for item in view.diff.items
        if item.kind in {ProjectItemKind.STEP, ProjectItemKind.WORKFLOW}
    }
    assert {str(item.library_source) for item in copies.values()} == {
        str(library.step),
        str(library.flow),
        str(library.root),
    }
    (step,) = (item for item in copies.values() if item.kind is ProjectItemKind.STEP)
    assert step.change is FileChangeKind.ADDED
    assert getattr(step.content, "changed_fields", None) == ("description",)
    state = await content_module.review_marks.review_state(view.record.change_set_id)
    unit_changes = {
        unit.items[0].item_id: unit.change
        for unit in state.units
        if unit.kind is UnitKind.ITEM and unit.items and unit.items[0].item_id in copies
    }
    assert unit_changes == dict.fromkeys(copies, UnitChange.CHANGED)


def test_a_library_copy_keeps_the_digest_its_marks_were_given_on() -> None:
    """Spec: a unit's digest names its content at the head, so a mark keeps counting while it
    stays the same (curation-ui.md CU-5). Reading a copy as a change says only how it reads; a
    curator's mark on it given before still counts."""
    copy = ItemLocation(ProjectItemKind.STEP, ItemId.generate())
    blob = GitObjectId("1" * 40)

    def unit(*, library_copy: bool) -> ReviewUnit:
        inputs = UnitInputs(
            modules=(),
            other_items=(OtherItemChange(copy, None, blob, library_copy=library_copy),),
            base_terms=frozenset(),
            head_terms=frozenset(),
            findings=(),
            check_results=(),
            maximum_listed_triples=10,
        )
        return next(u for u in review_units(inputs) if u.kind is UnitKind.ITEM)

    as_copy, as_new = unit(library_copy=True), unit(library_copy=False)
    assert (as_copy.change, as_new.change) == (UnitChange.CHANGED, UnitChange.ADDED)
    assert as_copy.digest == as_new.digest
