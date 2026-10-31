"""What a definition depends on is read from its format, not from a string's shape (C1-01,
ADR-0032 D7 and D8, FR-WF-7): a declared input's default names an item version only where the
input takes an item, as the runtime reads it (`declarations/item_references.py`). A text a
person typed stays that text, whatever it looks like: discovery doesn't count it, a derivation
doesn't move it, and a malformed look-alike doesn't break a run or the process graph. A real
item default still moves. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.public.process import StepContent, StepUse
from dmw.content.public.project import CreateItem, DeriveItem, ProjectItemKind
from dmw.content.public.services import RunScope
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.library_derivation_support import (
    by_kind,
    changed_step,
    merged,
    proposed,
    sequence,
)
from tests.content.process.test_project_libraries import bindings_artifact

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef

LOOK_ALIKE: Final = "-" * 36 + "@" + "a" * 40
"""Text the old shape check took for a version reference, and `VersionRef.parse` refuses."""
CHECK_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Check the entry",
            "description": "A participant checks the entry.",
            "instructions": "Check the entry.",
            "inputs": {},
            "response": {"kind": "text"},
        },
    }
)
"""The step a project derives: it takes no inputs, so a Workflow runs it unbound."""


def _with_default(step: StepContent, name: str, default: JsonValue) -> StepContent:
    """`step` declaring its input `name` with `default`, the rest as derived (ADR-0032 D4)."""
    declared = tuple(
        declaration.model_copy(update={"default": default})
        if declaration.name == name
        else declaration
        for declaration in step_declarations(step.definition, None).inputs
    )
    return step.model_copy(
        update={"definition": step.definition.model_copy(update={"declared_inputs": declared})}
    )


def _note_step(name: str, accepts: str, default: JsonValue) -> StepContent:
    """A person step with one optional input `note` of `accepts`, declared with `default`."""
    step = StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": name,
                "description": "A participant reads the note.",
                "instructions": "Read the note.",
                "inputs": {"note": {"accepts": [accepts], "required": False}},
                "response": {"kind": "text"},
            },
        }
    )
    return _with_default(step, "note", default)


async def _library_with(
    content: ContentModule, library: ProjectId, source: VersionRef, extra: StepContent
) -> tuple[ProjectId, CollectionVersionRef, VersionRef, VersionRef, VersionRef, VersionRef]:
    view = await merged(content, library, [CreateItem(extra)])
    other = VersionRef.parse(new_reference(view, ProjectItemKind.STEP, extra.name))
    flow_content = sequence(
        "Check and note", {"key": "check", "step": str(source)}, {"key": "note", "step": str(other)}
    )
    view = await merged(content, library, [CreateItem(flow_content)])
    flow = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Check and note"))
    view = await merged(
        content, library, [CreateItem(sequence("Root", {"key": "inner", "workflow": str(flow)}))]
    )
    root = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Root"))
    version = await content.project_content.latest_version(library)
    return library, version, source, other, flow, root


async def _pinning(
    content: ContentModule, library: ProjectId, version: CollectionVersionRef
) -> ProjectId:
    project = ProjectId.generate()
    await merged(
        content,
        project,
        [CreateItem(bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)}))],
    )
    return project


@pytest.mark.asyncio
async def test_a_text_default_shaped_like_a_version_is_no_dependency(
    content_module: ContentModule,
) -> None:
    """Spec: C1-01, ADR-0032 D8: a person step's text input whose default the person typed as
    the exact version of another step is text. Discovery doesn't count it as a use of that step,
    and deriving that step copies the Workflows that run it but not the step whose default merely
    looks like it; that step keeps its exact pin and its text."""
    library = ProjectId.generate()
    await merged(content_module, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    view = await merged(content_module, library, [CreateItem(CHECK_STEP)])
    source = VersionRef.parse(new_reference(view, ProjectItemKind.STEP, CHECK_STEP.name))
    typed = _note_step(
        "Note the version",
        "text",
        str(source),
    )
    _, version, _, other, flow, root = await _library_with(content_module, library, source, typed)

    usages = await content_module.process_discovery.usages(version, str(source.item_id))
    project = await _pinning(content_module, library, version)
    view = await proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=source,
                content=await changed_step(content_module, source),
                within=root,
            )
        ],
    )

    assert {usage.item.reference for usage in usages} == {flow}
    ((added, copy),) = by_kind(view, ProjectItemKind.STEP)
    assert added is FileChangeKind.ADDED
    assert copy.item_id != other.item_id
    (flow_copy,) = [
        new
        for _change, new in by_kind(view, ProjectItemKind.WORKFLOW)
        if (await content_module.process_items.open_workflow(new)).name == "Check and note"
    ]
    _check, note = (await content_module.process_items.open_workflow(flow_copy)).steps
    assert isinstance(note, StepUse)
    assert note.step == str(other)
    stored = await content_module.process_items.open_step(other)
    assert stored.definition.declared_inputs is not None
    assert stored.definition.declared_inputs[0].default == str(source)


@pytest.mark.asyncio
async def test_a_malformed_look_alike_default_neither_fails_a_run_nor_the_graph(
    content_module: ContentModule,
) -> None:
    """Spec: C1-01: a text default the old shape check took for a reference, which isn't one,
    no longer breaks what reads a definition's pins: proposing the step checks its process
    graph, and starting its Workflow reads what a run reads."""
    project = ProjectId.generate()
    await merged(content_module, project, [CreateItem(bindings_artifact(ModuleKind.PROJECT))])
    step = _note_step("Note a look-alike", "text", LOOK_ALIKE)
    view = await merged(content_module, project, [CreateItem(step)])
    pinned = new_reference(view, ProjectItemKind.STEP, step.name)
    view = await merged(
        content_module,
        project,
        [CreateItem(sequence("Look-alike", {"key": "note", "step": pinned}))],
    )
    flow = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Look-alike"))
    latest = await content_module.project_content.latest_version(project)

    states = await content_module.process_lifecycles.require_workflow_startable(
        flow, latest, scope=RunScope.NEW_WORK
    )

    assert {state.reference for state in states} == {flow, VersionRef.parse(pinned)}


@pytest.mark.asyncio
async def test_a_default_naming_an_item_version_still_moves_with_a_derivation(
    content_module: ContentModule,
) -> None:
    """Spec: C1-01, ADR-0032 D7: an input that takes an item, whose default names a label list
    version, depends on that version. Deriving the label list within the root copies the step
    and its Workflows, and the copy's default names the label list's copy."""
    library = ProjectId.generate()
    await merged(content_module, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    view = await merged(content_module, library, [CreateItem(LABELS)])
    labels = VersionRef.parse(new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name))
    reader = _note_step("Read the labels", "item", str(labels))
    view = await merged(content_module, library, [CreateItem(reader)])
    other = VersionRef.parse(new_reference(view, ProjectItemKind.STEP, reader.name))
    view = await merged(
        content_module,
        library,
        [CreateItem(sequence("Read labels", {"key": "read", "step": str(other)}))],
    )
    flow = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Read labels"))
    version = await content_module.project_content.latest_version(library)
    project = await _pinning(content_module, library, version)
    changed = LABELS.model_copy(update={"description": "The fictional entities, revised."})

    view = await proposed(
        content_module, project, [DeriveItem(source=labels, content=changed, within=flow)]
    )

    ((_added, labels_copy),) = by_kind(view, ProjectItemKind.LABEL_LIST)
    ((_step_added, step_copy),) = by_kind(view, ProjectItemKind.STEP)
    copied = await content_module.process_items.open_step(step_copy)
    assert copied.definition.declared_inputs is not None
    assert copied.definition.declared_inputs[0].default == str(labels_copy)
    ((_flow_added, flow_copy),) = by_kind(view, ProjectItemKind.WORKFLOW)
    (read,) = (await content_module.process_items.open_workflow(flow_copy)).steps
    assert isinstance(read, StepUse)
    assert read.step == str(step_copy)
