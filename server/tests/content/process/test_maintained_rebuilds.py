"""Spec: ADR-0044 and Johannes, 3 Nov 09:42 ("update all the parts that depend on ontology
together"). A change set that moves what a maintained item is built from waits for its rebuild,
which joins the same change set; the rebuild records what it read, exactly what the step's own
reading reads; a merge is judged on the tree it lands, so a change that is fresh at its head but
not on top of `main` is sent to "update from main"; nothing but the rebuild writes the item.
Fictional content (`maintained_support.py`)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.public.project import CreateItem, OntologyModuleContent, ReplaceItem
from dmw.content.services.process.maintained_verdicts import MaintainedState
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.preparation.selector_values import SelectorValueReader
from tests.content.fictional_definitions import LABELS
from tests.content.process.maintained_support import (
    AUTHOR,
    EXTRA_MODULE,
    artifact,
    blocked_items,
    built_artifact,
    commit_edits,
    fictional_world,
    maintained_bindings,
    new_version,
    properties_artifact,
)
from tests.fictional_ontologies import CORE_TURTLE, PREFIXES

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ItemEdit
    from dmw.kernel.ids import ItemId


def _labels_changed(items: Mapping[str, ItemId]) -> ReplaceItem:
    return ReplaceItem(items["label list"], LABELS.model_copy(update={"description": "Changed."}))


def _module_changed(items: Mapping[str, ItemId]) -> ReplaceItem:
    return ReplaceItem(
        items["module"],
        OntologyModuleContent(
            kind="ontology_module", name="Core", turtle=CORE_TURTLE + EXTRA_MODULE[len(PREFIXES) :]
        ),
    )


@pytest.mark.asyncio
async def test_a_step_not_merged_yet_cannot_keep_an_item_up_to_date(
    content_module: ContentModule,
) -> None:
    """P-5: only reviewed versions run, so a producer proposed with its declaration blocks
    the merge with the fix to merge the producer first."""
    world = await fictional_world(content_module, rebuilt=False, producer_merged=False)
    (verdict,) = (await content_module.maintained_items.at(await world.head(world.setup))).verdicts
    assert verdict.state is MaintainedState.UNBUILDABLE
    assert verdict.problem is not None
    assert "not merged yet" in verdict.problem
    with pytest.raises(DmwError) as refused:
        await world.merge(world.setup)
    (item,) = blocked_items(refused.value)
    assert item["fix"] == "change_declaration"


@pytest.mark.asyncio
async def test_a_declared_item_is_out_of_date_until_rebuilt_and_records_what_it_read(
    content_module: ContentModule,
) -> None:
    world = await fictional_world(content_module, rebuilt=False)
    view = world.setup
    before = (await content_module.maintained_items.at(await world.head(view))).verdicts[0]
    assert before.state is MaintainedState.STALE

    rebuilt = await world.rebuild(view, "# Built")
    version = await world.head(rebuilt)
    after = (await content_module.maintained_items.at(version)).verdicts[0]
    assert after.state is MaintainedState.FRESH
    guideline = await content_module.process_items.open_artifact(
        new_version(rebuilt, "Fictional guideline")
    )
    assert guideline.name == "Fictional guideline", "the item keeps its own name"
    assert guideline.built == after.expected
    assert guideline.derived_from == (
        str(CollectionVersionRef(version.collection_id, view.diff.head)),
        *(str(read) for read in after.reads),
    )
    assert {read.item_id for read in after.reads} == {
        world.items["label list"],
        world.items["module"],
        world.items["properties"],
    }


@pytest.mark.asyncio
async def test_what_a_rebuild_reads_is_what_its_step_reads(content_module: ContentModule) -> None:
    world = await fictional_world(content_module)
    version = await content_module.project_content.latest_version(world.project)
    step = await content_module.process_items.open_step(VersionRef.parse(world.step))
    assert isinstance(step.definition, ToolStepDefinition)
    reader = SelectorValueReader(content_module)
    rendered: set[str] = set()
    for source in step.definition.inputs.values():
        assert isinstance(source, SelectorSource)
        value = await reader.render(
            source.selector,
            ThreadBindings(content_version=str(version), corpus_version=None, subject=None),
            None,
            project_id=world.project,
        )
        rendered |= set(value.references_read) - {str(version)}
    (verdict,) = (await content_module.maintained_items.at(version)).verdicts
    assert {str(read) for read in verdict.reads} == rendered


@pytest.mark.parametrize("change", ["label list edited", "module added", "properties edited"])
@pytest.mark.asyncio
async def test_a_change_that_moves_what_it_reads_waits_for_its_rebuild_in_the_change(
    content_module: ContentModule, change: str
) -> None:
    world = await fictional_world(content_module)
    edits: dict[str, ItemEdit] = {
        "label list edited": _labels_changed(world.items),
        "module added": CreateItem(
            OntologyModuleContent(kind="ontology_module", name="Extra", turtle=EXTRA_MODULE)
        ),
        "properties edited": ReplaceItem(
            world.items["properties"],
            properties_artifact("http://www.w3.org/2000/01/rdf-schema#comment"),
        ),
    }
    view = await world.propose([edits[change]])

    with pytest.raises(DmwError) as refused:
        await world.merge(view)
    assert refused.value.code is ErrorCode.MERGE_BLOCKED_BY_MAINTAINED_ITEMS
    (item,) = blocked_items(refused.value)
    assert item == {
        "role": "annotation_guideline",
        "item_id": str(world.items["guideline"]),
        "name": "Fictional guideline",
        "step": world.step,
        "state": "stale",
        "problem": None,
        "fix": "rebuild",
    }

    await world.merge(await world.rebuild(view, f"# Built after: {change}"))
    main = await content_module.project_content.latest_version(world.project)
    (verdict,) = (await content_module.maintained_items.at(main)).verdicts
    assert verdict.state is MaintainedState.FRESH


@pytest.mark.asyncio
async def test_the_runner_is_told_which_change_sets_wait_for_which_rebuilds(
    content_module: ContentModule,
) -> None:
    """Module C's runner asks module B what to rebuild: the change set that moves what the
    item reads, at its head, until its rebuild is in it; never an unrelated change set."""
    world = await fictional_world(content_module)
    moved = await world.propose([_labels_changed(world.items)])
    unrelated = await world.propose([CreateItem(artifact("Unrelated notes", "# Notes"))])

    (due,) = await content_module.maintained_items.rebuilds_due(limit=50)
    assert (due.change_set_id, due.head.commit) == (moved.record.change_set_id, moved.diff.head)
    assert due.project_id == world.project
    assert [item.item_id for item in due.items] == [world.items["guideline"]]
    assert unrelated.record.change_set_id != due.change_set_id

    await world.rebuild(moved, "# Rebuilt")
    assert await content_module.maintained_items.rebuilds_due(limit=50) == []


@pytest.mark.asyncio
async def test_the_review_shows_what_blocks_the_merge_before_anyone_merges(
    content_module: ContentModule,
) -> None:
    """The review reads the gate's own answer at the head over `main` as it is now."""
    world = await fictional_world(content_module)
    moved = await world.propose([_labels_changed(world.items)])
    blocks = await content_module.maintained_items.blocks_now(moved.record.change_set_id)
    assert [(block.item_id, block.fix.value) for block in blocks.items] == [
        (world.items["guideline"], "rebuild")
    ]
    rebuilt = await world.rebuild(moved, "# Rebuilt")
    assert not (await content_module.maintained_items.blocks_now(rebuilt.record.change_set_id)).any


@pytest.mark.asyncio
async def test_the_conflict_check_names_an_unkept_artifact_built_from_what_changes(
    content_module: ContentModule,
) -> None:
    """Brief, 3 Nov: an artifact whose producer needs an agent isn't rebuilt by itself; it's
    flagged instead. The maintained item is not flagged: the merge waits for its rebuild."""
    world = await fictional_world(content_module)
    main = await content_module.project_content.latest_version(world.project)
    labels = await content_module.process_items.find_item(main, world.items["label list"])
    notes = artifact("Notes from the labels", "# Written by an agent").model_copy(
        update={"derived_from": (str(labels),)}
    )
    setup = await world.propose([CreateItem(notes)])
    await world.merge(setup)
    notes_id = next(item.item_id for item in setup.diff.items if item.name == notes.name)

    moved = await world.propose([_labels_changed(world.items)])
    run = await content_module.project_change_sets.run_conflict_check(moved.record.change_set_id)
    flagged = [
        finding.item.item_id
        for finding in run.outcome.findings
        if finding.kind.value == "derived_source_changed" and finding.item is not None
    ]
    assert flagged == [notes_id]


@pytest.mark.asyncio
async def test_a_change_that_reads_nothing_it_is_built_from_merges_without_a_rebuild(
    content_module: ContentModule,
) -> None:
    world = await fictional_world(content_module)
    view = await world.propose([CreateItem(artifact("Unrelated notes", "# Notes"))])
    await world.merge(view)


@pytest.mark.asyncio
async def test_nothing_but_the_rebuild_writes_a_maintained_item(
    content_module: ContentModule,
) -> None:
    world = await fictional_world(content_module)
    with pytest.raises(DmwError) as refused:
        await world.propose(
            [ReplaceItem(world.items["guideline"], artifact("Fictional guideline", "# By hand"))]
        )
    assert refused.value.code is ErrorCode.MAINTAINED_ITEM_EDITED
    view = await world.propose([CreateItem(artifact("Unrelated notes", "# Notes"))])
    with pytest.raises(DmwError) as stray:
        await content_module.maintained_items.commit_rebuilt(
            view.record.change_set_id,
            expected_head=view.diff.head,
            built={world.items["guideline"]: built_artifact("# Not out of date")},
            actor=AUTHOR,
            client_key="stray",
        )
    assert stray.value.code is ErrorCode.INVALID_VALUE, "only an out-of-date item is rebuilt"


@pytest.mark.asyncio
async def test_a_change_fresh_at_its_head_but_not_on_main_is_sent_to_update_from_main(
    content_module: ContentModule,
) -> None:
    """Y starts keeping a second item up to date, built from the module as it was; X changes
    the module and merges first. Their items don't overlap, so Git would merge them."""
    world = await fictional_world(content_module)
    roles_before: dict[str, JsonValue] = {
        "label_list": str(world.items["label list"]),
        "term_properties": str(world.items["properties"]),
        "annotation_guideline": str(world.items["guideline"]),
    }
    declared: JsonValue = {
        "step": world.step,
        "output": "guideline",
        "parameters": {"language": "de"},
    }
    second = await world.propose([CreateItem(artifact("Second guideline", "# Not built"))])
    second_item = next(
        item.item_id for item in second.diff.items if item.name == "Second guideline"
    )
    second = await commit_edits(
        content_module,
        second,
        [
            ReplaceItem(
                world.items["bindings"],
                maintained_bindings(
                    {**roles_before, "second_guideline": str(second_item)},
                    {"annotation_guideline": declared, "second_guideline": declared},
                ),
            )
        ],
    )
    world.items["second"] = second_item
    second = await world.rebuild(second, "# Second, from the old module", item="second")

    first = await world.propose([_module_changed(world.items)])
    await world.merge(await world.rebuild(first, "# First, from the new module"))

    with pytest.raises(DmwError) as refused:
        await world.merge(second)
    assert refused.value.code is ErrorCode.MERGE_BLOCKED_BY_MAINTAINED_ITEMS
    fixes = {item["role"]: item["fix"] for item in blocked_items(refused.value)}
    assert fixes == {"second_guideline": "update_from_main"}

    # Update from main: the change set takes what landed, rebuilds there, and then merges.
    updated = await content_module.project_change_sets.update_from_main(
        second.record.change_set_id, expected_head=second.diff.head, actor=AUTHOR
    )
    assert updated.diff.head != second.diff.head
    due = await content_module.maintained_items.rebuilds_due(limit=50)
    assert [(d.change_set_id, [i.item_id for i in d.items]) for d in due] == [
        (second.record.change_set_id, [second_item])
    ]
    await world.merge(await world.rebuild(updated, "# Second, from the new module", item="second"))


@pytest.mark.asyncio
async def test_update_from_main_takes_mains_side_of_a_maintained_item_both_rebuilt(
    content_module: ContentModule,
) -> None:
    """Both change sets rebuilt the guideline. Its content is a function of what it reads, so
    the update takes main's and the change set rebuilds it from both changes; any other item
    both changed still conflicts. The merge names that fix (Sol round 1, S3: no dead end)."""
    world = await fictional_world(content_module)
    labels = await world.rebuild(
        await world.propose([_labels_changed(world.items)]), "# From the new labels"
    )
    module = await world.propose([_module_changed(world.items)])
    await world.merge(await world.rebuild(module, "# From the new module"))
    with pytest.raises(DmwError) as refused:
        await world.merge(labels)
    assert refused.value.code is ErrorCode.MERGE_BLOCKED_BY_MAINTAINED_ITEMS
    assert [item["fix"] for item in blocked_items(refused.value)] == ["update_from_main"]

    updated = await content_module.project_change_sets.update_from_main(
        labels.record.change_set_id, expected_head=labels.diff.head, actor=AUTHOR
    )
    (verdict,) = (await content_module.maintained_items.at(await world.head(updated))).verdicts
    assert verdict.state is MaintainedState.STALE, "built from one side only, so rebuilt anew"
    await world.merge(await world.rebuild(updated, "# From both"))
