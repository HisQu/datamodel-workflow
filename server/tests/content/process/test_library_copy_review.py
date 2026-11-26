"""A library copy in a review (ADR-0037 D7; IM-THREAD, "what changes in readable terms"):
the project's own version of a library item is a new file, and its review says it changes
that item; a new item that merely records library ancestry stays new. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, DeriveItem, ItemLocation, ProjectItemKind
from dmw.content.public.reviews import UnitChange, UnitKind
from dmw.content.public.versioning import FileChangeKind
from dmw.content.reviews.units import OtherItemChange, UnitInputs, review_units
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import GitObjectId
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.library_derivation_support import (
    AUTHOR,
    bindings_running,
    changed_step,
    library_with_root,
    merged,
    pinning_project,
    proposed,
    sequence,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.content.public.reviews import ReviewUnit
    from tests.content.process.library_derivation_support import Library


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

    await _reads_as_library_changes(content_module, view, library)


@pytest.mark.asyncio
async def test_a_library_edit_reads_as_a_change_when_the_change_set_added_its_pin(
    content_module: ContentModule,
) -> None:
    """Spec: ADR-0037 D7 and the final review of 25 Nov (R2): a change set that pins a library
    in one commit and derives one of its steps in the next still reads the copies as changes
    of the library items, compared with the versions the derivation named, though the diff's
    base pins nothing."""
    library, version = await library_with_root(content_module)
    project = ProjectId.generate()
    labels = new_reference(
        await merged(content_module, project, [CreateItem(LABELS)]),
        ProjectItemKind.LABEL_LIST,
        LABELS.name,
    )
    runs = (str(library.root.item_id),)
    pinned = await proposed(
        content_module,
        project,
        [CreateItem(bindings_running(library.project, version, labels, runs))],
    )

    view = await content_module.project_change_sets.commit_item_edits(
        pinned.record.change_set_id,
        expected_head=pinned.diff.head,
        edits=[
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=library.root,
            )
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    await _reads_as_library_changes(content_module, view, library)


@pytest.mark.asyncio
async def test_a_new_workflow_recording_library_ancestry_reads_as_new(
    content_module: ContentModule,
) -> None:
    """Spec: ADR-0037 D4 and the final review of 25 Nov (R1): a person's new Workflow under its
    own name may record a library version it derives from, and it is still a new Workflow, not
    an edit of that library Workflow: added, compared with nothing."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    summary = sequence("Fictional summary", {"key": "inner", "workflow": str(library.flow)})

    view = await proposed(
        content_module,
        project,
        [CreateItem(summary.model_copy(update={"derived_from": (str(library.root),)}))],
    )

    (added,) = (item for item in view.diff.items if item.kind is ProjectItemKind.WORKFLOW)
    assert (added.change, added.library_source) == (FileChangeKind.ADDED, None)
    assert await _unit_changes(content_module, view, {added.item_id}) == {
        added.item_id: UnitChange.ADDED
    }


async def _reads_as_library_changes(
    content: ContentModule, view: ChangeSetView, library: Library
) -> None:
    """Each copy names the library version it changes, the step shows only its edited field,
    and every copy's review unit is a change."""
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
    assert await _unit_changes(content, view, set(copies)) == dict.fromkeys(
        copies, UnitChange.CHANGED
    )


async def _unit_changes(
    content: ContentModule, view: ChangeSetView, items: set[ItemId]
) -> dict[ItemId, UnitChange | None]:
    state = await content.review_marks.review_state(view.record.change_set_id)
    return {
        unit.items[0].item_id: unit.change
        for unit in state.units
        if unit.kind is UnitKind.ITEM and unit.items and unit.items[0].item_id in items
    }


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
