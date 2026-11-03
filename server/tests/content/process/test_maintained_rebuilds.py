"""Spec: ADR-0044 and Johannes, 3 Nov 09:42 ("update all the parts that depend on ontology
together"). A change set that moves what a maintained item is built from waits for its rebuild,
which joins the same change set; the rebuild records what it read, exactly what the step's own
reading reads; a merge is judged on the tree it lands, so a change that is fresh at its head but
not on top of `main` is sent to "update from main"; nothing but the rebuild writes the item.
Fictional content."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import parse_tool
from dmw.content.public.process import ArtifactContent, ArtifactMediaType, StepContent
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    ReplaceItem,
)
from dmw.content.services.process.maintained_verdicts import MaintainedState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.settings import ThreadBindings
from dmw.threads.preparation.selector_values import SelectorValueReader
from tests.content.fictional_definitions import LABELS
from tests.fictional_ontologies import CORE_TURTLE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemEdit

AUTHOR: Final = UserId.generate()
TOOL_FILE: Final = """// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9b"
// name = "build_fictional_guideline"
// description = "Builds a fictional guideline from labels, properties and terms."
// runtime = "node"
// model_use = "none"
//
// [inputs.label_list]
// accepts = ["item"]
// required = true
//
// [inputs.terms]
// accepts = ["term_cards"]
// required = true
//
// [parameters.language]
// type = "string"
// default = "en"
//
// [outputs.guideline]
// kind = "item"
//
// [limits]
// timeout_seconds = 120
// memory_megabytes = 256
// output_megabytes = 64
// ///
import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";
"""
EXTRA_MODULE: Final = PREFIXES + 'ex:Abbey a owl:Class ; rdfs:label "Abbey"@en .\n'


def _step(tool: str) -> StepContent:
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "tool",
                "name": "Build the fictional guideline",
                "description": "",
                "tool": tool,
                "inputs": {
                    "label_list": {
                        "source": "selector",
                        "selector": {
                            "kind": "label_list",
                            "version": 1,
                            "label_list": {"role": "label_list"},
                            "include_examples": "all",
                            "include_guidelines": True,
                        },
                    },
                    "terms": {
                        "source": "selector",
                        "selector": {
                            "kind": "ontology_terms",
                            "version": 3,
                            "filter": "all",
                            "modules": [],
                            "term_kinds": ["class", "object_property"],
                            "render": "term_cards",
                            "annotation_properties": [],
                            "annotation_properties_from": {"role": "term_properties"},
                        },
                    },
                },
                "input_slots": {},
                "parameters": {},
                "propose": None,
                "requirements": [],
                "limits": None,
            },
        }
    )


def _artifact(name: str, content: JsonValue, schema: str = "markdown") -> ArtifactContent:
    markdown = schema == "markdown"
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": name,
            "media_type": ArtifactMediaType.MARKDOWN if markdown else ArtifactMediaType.JSON,
            "schema": schema,
            "derived_from": [],
            "content": content,
        }
    )


def _properties(*iris: str) -> ArtifactContent:
    return _artifact(
        "Fictional term properties",
        {"roles": {"trigger": list(iris)}},
        "dmw-term-properties/1",
    )


def _bindings(roles: dict[str, JsonValue], maintained: dict[str, JsonValue]) -> ArtifactContent:
    return _artifact(
        "Fictional bindings",
        {"module": "project", "libraries": {}, "roles": roles, "maintained": maintained},
        "dmw-bindings/1",
    )


def _blocked_items(error: DmwError) -> list[dict[str, JsonValue]]:
    """The items a `merge_blocked_by_maintained_items` refusal names."""
    items = error.details["items"]
    assert isinstance(items, list)
    return [item for item in items if isinstance(item, dict)]


def _built(text: str) -> ArtifactContent:
    """What the fictional tool would give: the rebuild keeps the item's own name."""
    return _artifact("Whatever the tool calls it", text)


@dataclass(frozen=True, slots=True)
class World:
    content: ContentModule
    project: ProjectId
    step: str
    items: dict[str, ItemId]
    """By name: label list, module, properties, guideline, bindings."""
    setup: ChangeSetView
    """The change set that made it, merged where the world was rebuilt."""

    async def propose(self, edits: Sequence[ItemEdit]) -> ChangeSetView:
        return await self.content.project_change_sets.propose_change_set(
            project_id=self.project,
            title="A fictional change",
            edits=edits,
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    async def rebuild(
        self, view: ChangeSetView, text: str, item: str = "guideline"
    ) -> ChangeSetView:
        return await self.content.maintained_items.commit_rebuilt(
            view.record.change_set_id,
            expected_head=view.diff.head,
            built={self.items[item]: _built(text)},
            actor=AUTHOR,
            client_key=f"rebuild-{view.diff.head}-{item}",
        )

    async def merge(self, view: ChangeSetView) -> None:
        await self.content.change_sets.merge_change_set(
            view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Ok."
        )

    async def head(self, view: ChangeSetView) -> CollectionVersionRef:
        return CollectionVersionRef(view.record.collection_id, view.diff.head)


async def _commit(
    content: ContentModule, view: ChangeSetView, edits: Sequence[ItemEdit]
) -> ChangeSetView:
    return await content.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


def _new(view: ChangeSetView, name: str) -> VersionRef:
    (reference,) = (item.new for item in view.diff.items if item.name == name)
    assert reference is not None
    return reference


async def _producer(content: ContentModule, project: ProjectId) -> tuple[ChangeSetView, str]:
    """The fictional tool and the step that runs it, in a change set; and the step's version."""
    tool = parse_tool(TOOL_FILE.encode()).content
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional process",
        edits=[CreateItem(tool)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    view = await _commit(content, view, [CreateItem(_step(str(_new(view, tool.name))))])
    return view, str(_new(view, "Build the fictional guideline"))


async def _world(
    content: ContentModule, *, rebuilt: bool = True, producer_merged: bool = True
) -> World:
    """`main` holds the reviewed tool and its step (P-5), then the label list, one module,
    the term properties and a guideline the bindings keep up to date with that step; rebuilt,
    so fresh. Without `producer_merged`, the producer and the rest are one change set."""
    project = ProjectId.generate()
    view, step = await _producer(content, project)
    if producer_merged:
        await content.change_sets.merge_change_set(
            view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Ok."
        )
        view = await content.project_change_sets.propose_change_set(
            project_id=project,
            title="Fictional data",
            edits=[CreateItem(LABELS)],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )
    else:
        view = await _commit(content, view, [CreateItem(LABELS)])
    view = await _commit(
        content,
        view,
        [
            CreateItem(
                OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE_TURTLE)
            ),
            CreateItem(_properties("http://www.w3.org/2004/02/skos/core#altLabel")),
            CreateItem(_artifact("Fictional guideline", "# Not built yet")),
        ],
    )
    items = {item.name: item.item_id for item in view.diff.items}
    roles: dict[str, JsonValue] = {
        "label_list": str(items[LABELS.name]),
        "term_properties": str(items["Fictional term properties"]),
        "annotation_guideline": str(items["Fictional guideline"]),
    }
    declared: dict[str, JsonValue] = {
        "annotation_guideline": {
            "step": step,
            "output": "guideline",
            "parameters": {"language": "de"},
        }
    }
    view = await _commit(content, view, [CreateItem(_bindings(roles, declared))])
    names = {
        "label list": items[LABELS.name],
        "module": items["Core"],
        "properties": items["Fictional term properties"],
        "guideline": items["Fictional guideline"],
        "bindings": next(
            item.item_id for item in view.diff.items if item.name == "Fictional bindings"
        ),
    }
    world = World(content=content, project=project, step=step, items=names, setup=view)
    if rebuilt:
        view = await world.rebuild(view, "# Built from the first label list")
        await world.merge(view)
    return world


@pytest.mark.asyncio
async def test_a_step_not_merged_yet_cannot_keep_an_item_up_to_date(
    content_module: ContentModule,
) -> None:
    """P-5: only reviewed versions run, so a producer proposed with its declaration blocks
    the merge with the fix to merge the producer first."""
    world = await _world(content_module, rebuilt=False, producer_merged=False)
    (verdict,) = (await content_module.maintained_items.at(await world.head(world.setup))).verdicts
    assert verdict.state is MaintainedState.UNBUILDABLE
    assert verdict.problem is not None
    assert "not merged yet" in verdict.problem
    with pytest.raises(DmwError) as refused:
        await world.merge(world.setup)
    (item,) = _blocked_items(refused.value)
    assert item["fix"] == "change_declaration"


@pytest.mark.asyncio
async def test_a_declared_item_is_out_of_date_until_rebuilt_and_records_what_it_read(
    content_module: ContentModule,
) -> None:
    world = await _world(content_module, rebuilt=False)
    view = world.setup
    before = (await content_module.maintained_items.at(await world.head(view))).verdicts[0]
    assert before.state is MaintainedState.STALE

    rebuilt = await world.rebuild(view, "# Built")
    version = await world.head(rebuilt)
    after = (await content_module.maintained_items.at(version)).verdicts[0]
    assert after.state is MaintainedState.FRESH
    guideline = await content_module.process_items.open_artifact(
        _new(rebuilt, "Fictional guideline")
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
    world = await _world(content_module)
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


@pytest.mark.parametrize(
    "change",
    ["label list edited", "module added", "properties edited"],
)
@pytest.mark.asyncio
async def test_a_change_that_moves_what_it_reads_waits_for_its_rebuild_in_the_change(
    content_module: ContentModule, change: str
) -> None:
    world = await _world(content_module)
    edits: dict[str, ItemEdit] = {
        "label list edited": ReplaceItem(
            world.items["label list"], LABELS.model_copy(update={"description": "Changed."})
        ),
        "module added": CreateItem(
            OntologyModuleContent(kind="ontology_module", name="Extra", turtle=EXTRA_MODULE)
        ),
        "properties edited": ReplaceItem(
            world.items["properties"], _properties("http://www.w3.org/2000/01/rdf-schema#comment")
        ),
    }
    view = await world.propose([edits[change]])

    with pytest.raises(DmwError) as refused:
        await world.merge(view)
    assert refused.value.code is ErrorCode.MERGE_BLOCKED_BY_MAINTAINED_ITEMS
    (item,) = _blocked_items(refused.value)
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
    world = await _world(content_module)
    moved = await world.propose(
        [
            ReplaceItem(
                world.items["label list"], LABELS.model_copy(update={"description": "Changed."})
            )
        ]
    )
    unrelated = await world.propose([CreateItem(_artifact("Unrelated notes", "# Notes"))])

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
    world = await _world(content_module)
    moved = await world.propose(
        [
            ReplaceItem(
                world.items["label list"], LABELS.model_copy(update={"description": "Changed."})
            )
        ]
    )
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
    world = await _world(content_module)
    main = await content_module.project_content.latest_version(world.project)
    labels = await content_module.process_items.find_item(main, world.items["label list"])
    notes = _artifact("Notes from the labels", "# Written by an agent").model_copy(
        update={"derived_from": (str(labels),)}
    )
    setup = await world.propose([CreateItem(notes)])
    await world.merge(setup)
    notes_id = next(item.item_id for item in setup.diff.items if item.name == notes.name)

    moved = await world.propose(
        [
            ReplaceItem(
                world.items["label list"], LABELS.model_copy(update={"description": "Changed."})
            )
        ]
    )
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
    world = await _world(content_module)
    view = await world.propose([CreateItem(_artifact("Unrelated notes", "# Notes"))])
    await world.merge(view)


@pytest.mark.asyncio
async def test_nothing_but_the_rebuild_writes_a_maintained_item(
    content_module: ContentModule,
) -> None:
    world = await _world(content_module)
    with pytest.raises(DmwError) as refused:
        await world.propose(
            [ReplaceItem(world.items["guideline"], _artifact("Fictional guideline", "# By hand"))]
        )
    assert refused.value.code is ErrorCode.MAINTAINED_ITEM_EDITED
    view = await world.propose([CreateItem(_artifact("Unrelated notes", "# Notes"))])
    with pytest.raises(DmwError) as stray:
        await content_module.maintained_items.commit_rebuilt(
            view.record.change_set_id,
            expected_head=view.diff.head,
            built={world.items["guideline"]: _built("# Not out of date")},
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
    world = await _world(content_module)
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
    second = await world.propose([CreateItem(_artifact("Second guideline", "# Not built"))])
    second_item = next(
        item.item_id for item in second.diff.items if item.name == "Second guideline"
    )
    second = await _commit(
        content_module,
        second,
        [
            ReplaceItem(
                world.items["bindings"],
                _bindings(
                    {**roles_before, "second_guideline": str(second_item)},
                    {"annotation_guideline": declared, "second_guideline": declared},
                ),
            )
        ],
    )
    world.items["second"] = second_item
    second = await world.rebuild(second, "# Second, from the old module", item="second")

    first = await world.propose(
        [
            ReplaceItem(
                world.items["module"],
                OntologyModuleContent(
                    kind="ontology_module",
                    name="Core",
                    turtle=CORE_TURTLE + EXTRA_MODULE[len(PREFIXES) :],
                ),
            )
        ]
    )
    await world.merge(await world.rebuild(first, "# First, from the new module"))

    with pytest.raises(DmwError) as refused:
        await world.merge(second)
    assert refused.value.code is ErrorCode.MERGE_BLOCKED_BY_MAINTAINED_ITEMS
    fixes = {item["role"]: item["fix"] for item in _blocked_items(refused.value)}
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
    both changed still conflicts."""
    world = await _world(content_module)
    labels = await world.propose(
        [
            ReplaceItem(
                world.items["label list"], LABELS.model_copy(update={"description": "Changed."})
            )
        ]
    )
    labels = await world.rebuild(labels, "# From the new labels")
    module = await world.propose(
        [
            ReplaceItem(
                world.items["module"],
                OntologyModuleContent(
                    kind="ontology_module",
                    name="Core",
                    turtle=CORE_TURTLE + EXTRA_MODULE[len(PREFIXES) :],
                ),
            )
        ]
    )
    await world.merge(await world.rebuild(module, "# From the new module"))
    with pytest.raises(DmwError) as conflict:
        await world.merge(labels)
    assert conflict.value.code is ErrorCode.CHANGE_SET_MERGE_CONFLICT

    updated = await content_module.project_change_sets.update_from_main(
        labels.record.change_set_id, expected_head=labels.diff.head, actor=AUTHOR
    )
    (verdict,) = (await content_module.maintained_items.at(await world.head(updated))).verdicts
    assert verdict.state is MaintainedState.STALE, "built from one side only, so rebuilt anew"
    await world.merge(await world.rebuild(updated, "# From both"))
