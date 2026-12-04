"""A fictional project whose bindings keep an item up to date (ADR-0044), for the tests of
module B's maintained items and module C's rebuild runner: a reviewed tool and the step that
runs it, a label list, one ontology module, term properties, and a guideline the bindings
declare maintained by that step. Fictional content."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.tools import parse_tool
from dmw.content.public.process import ArtifactContent, ArtifactMediaType, StepContent
from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef
from tests.content.fictional_definitions import LABELS
from tests.fictional_ontologies import CORE_TURTLE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ItemEdit
    from dmw.kernel.errors import DmwError
    from dmw.kernel.refs import VersionRef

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


def build_step(tool: str) -> StepContent:
    """The step that builds the fictional guideline with the tool version `tool`."""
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
                # As the library's render step: run in a Thread, it proposes what it built.
                "propose": {
                    "as": {
                        "item": {"role": "annotation_guideline"},
                        "kind": "artifact",
                        "name": "Fictional guideline",
                    },
                    "output": "guideline",
                    "title": "The fictional guideline from the current label list",
                },
                "requirements": [],
                "limits": None,
            },
        }
    )


def artifact(name: str, content: JsonValue, schema: str = "markdown") -> ArtifactContent:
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


def properties_artifact(*iris: str) -> ArtifactContent:
    return artifact(
        "Fictional term properties", {"roles": {"trigger": list(iris)}}, "dmw-term-properties/1"
    )


def maintained_bindings(
    roles: dict[str, JsonValue], maintained: dict[str, JsonValue]
) -> ArtifactContent:
    return artifact(
        "Fictional bindings",
        {"module": "project", "libraries": {}, "roles": roles, "maintained": maintained},
        "dmw-bindings/1",
    )


def blocked_items(error: DmwError) -> list[dict[str, JsonValue]]:
    """The items a `merge_blocked_by_maintained_items` refusal names."""
    items = error.details["items"]
    assert isinstance(items, list)
    return [item for item in items if isinstance(item, dict)]


def built_artifact(text: str) -> ArtifactContent:
    """What the fictional tool would give: the rebuild keeps the item's own name."""
    return artifact("Whatever the tool calls it", text)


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
            built={self.items[item]: built_artifact(text)},
            actor=AUTHOR,
            client_key=f"rebuild-{view.diff.head}-{item}",
        )

    async def merge(self, view: ChangeSetView) -> None:
        await self.content.change_sets.merge_change_set(
            view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Ok."
        )

    async def head(self, view: ChangeSetView) -> CollectionVersionRef:
        return CollectionVersionRef(view.record.collection_id, view.diff.head)


async def commit_edits(
    content: ContentModule, view: ChangeSetView, edits: Sequence[ItemEdit]
) -> ChangeSetView:
    return await content.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


def new_version(view: ChangeSetView, name: str) -> VersionRef:
    (reference,) = (item.new for item in view.diff.items if item.name == name)
    assert reference is not None
    return reference


async def producer(content: ContentModule, project: ProjectId) -> tuple[ChangeSetView, str]:
    """The fictional tool and the step that runs it, in a change set; and the step's version."""
    tool = parse_tool(TOOL_FILE.encode()).content
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional process",
        edits=[CreateItem(tool)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    view = await commit_edits(
        content, view, [CreateItem(build_step(str(new_version(view, tool.name))))]
    )
    return view, str(new_version(view, "Build the fictional guideline"))


async def fictional_world(
    content: ContentModule,
    *,
    rebuilt: bool = True,
    producer_merged: bool = True,
    maintained: bool = True,
    project: ProjectId | None = None,
) -> World:
    """`main` holds the reviewed tool and its step (P-5), then the label list, one module,
    the term properties and a guideline the bindings keep up to date with that step; rebuilt,
    so fresh. Without `producer_merged`, the producer and the rest are one change set. Without
    `maintained`, the bindings keep nothing up to date and `rebuilt` merges as it is. `project`
    is an existing project's (a staged walk's); a new one's by default."""
    project = project or ProjectId.generate()
    view, step = await producer(content, project)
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
        view = await commit_edits(content, view, [CreateItem(LABELS)])
    view = await commit_edits(
        content,
        view,
        [
            CreateItem(
                OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE_TURTLE)
            ),
            CreateItem(properties_artifact("http://www.w3.org/2004/02/skos/core#altLabel")),
            CreateItem(artifact("Fictional guideline", "# Not built yet")),
        ],
    )
    items = {item.name: item.item_id for item in view.diff.items}
    roles: dict[str, JsonValue] = {
        "label_list": str(items[LABELS.name]),
        "term_properties": str(items["Fictional term properties"]),
        "annotation_guideline": str(items["Fictional guideline"]),
    }
    declared: dict[str, JsonValue] = (
        {}
        if not maintained
        else {
            "annotation_guideline": {
                "step": step,
                "output": "guideline",
                "parameters": {"language": "de"},
            }
        }
    )
    view = await commit_edits(content, view, [CreateItem(maintained_bindings(roles, declared))])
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
        if maintained:
            view = await world.rebuild(view, "# Built from the first label list")
        await world.merge(view)
    return world
