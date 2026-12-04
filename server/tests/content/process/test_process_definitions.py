"""Prompts, label lists, steps and Workflows (workflows.md W-1 to W-12): the W-8
configurations round-trip deterministically, and invalid pinning and selectors are
refused with every problem listed."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState
from dmw.content.process.skills import SkillContent
from dmw.content.process.tools import parse_tool
from dmw.content.public.process import (
    AgentStepDefinition,
    FloatingItemSelector,
    PinnedItemSelector,
    PromptTemplate,
    StepContent,
    StepUse,
    WorkflowContent,
)
from dmw.content.public.project import ChangeSetView, CreateItem, ProjectItemKind, ReplaceItem
from dmw.content.services.process.process_lifecycles import RunScope
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_definitions import (
    ANNOTATION_PROMPT,
    LABELS,
    PROPOSAL_PROMPT,
    annotation_step,
    new_reference,
    propose_annotation_workflow,
    workflow,
)
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.content.process.test_project_libraries import merged
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

AUTHOR: Final = UserId.generate()


@pytest.mark.asyncio
@pytest.mark.parametrize("state", [LifecycleState.RETIRED, LifecycleState.WITHDRAWN])
async def test_workflow_lifecycle_includes_tools_bundled_in_agent_skills(
    content_module: ContentModule, state: LifecycleState
) -> None:
    # Spec: PG-6 / CONS-F1: new work refuses a retired or withdrawn bundled tool;
    # running work may continue after retirement, but not withdrawal.
    project = ProjectId.generate()
    base = await propose_annotation_workflow(content_module, project_id=project, actor=AUTHOR)
    await content_module.change_sets.merge_change_set(
        base.record.change_set_id, reviewed_head=base.diff.head, actor=AUTHOR, reason="Fictional."
    )
    tool = parse_tool(TOOL_FILE.encode()).content
    added = await merged(content_module, project, [CreateItem(tool)])
    tool_ref = VersionRef.parse(new_reference(added, ProjectItemKind.TOOL, tool.name))
    skill = SkillContent.model_validate(
        {
            "kind": "skill",
            "name": "fictional-tools",
            "description": "Fictional tools.",
            "files": [{"path": "scripts/expand.mjs", "tool": str(tool_ref)}],
            "body": "Use it.",
        }
    )
    added = await merged(content_module, project, [CreateItem(skill)])
    skill_ref = new_reference(added, ProjectItemKind.SKILL, skill.name)
    step_ref = VersionRef.parse(new_reference(base, ProjectItemKind.STEP, "Annotate entities"))
    step = await content_module.process_items.open_step(step_ref)
    definition = step.definition.model_dump(mode="json")
    definition["skills"] = [{"skill": skill_ref, "use": "offered"}]
    step = StepContent.model_validate({"kind": "step", "definition": definition})
    added = await merged(content_module, project, [CreateItem(step)])
    pinned_step = new_reference(added, ProjectItemKind.STEP, "Annotate entities")
    pipeline = WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": "Bundled tools",
            "description": "Fictional.",
            "structure": {"kind": "sequence"},
            "derived_from": None,
            "exports": {},
            "steps": [
                {
                    "key": "annotate",
                    "step": pinned_step,
                    "role": "main",
                    "start": "automatic",
                    "input_bindings": {},
                }
            ],
        }
    )
    added = await merged(content_module, project, [CreateItem(pipeline)])
    workflow_ref = VersionRef.parse(new_reference(added, ProjectItemKind.WORKFLOW, pipeline.name))
    version = await content_module.project_content.latest_version(project)
    lifecycles = content_module.process_lifecycles
    await lifecycles.require_workflow_startable(workflow_ref, version, scope=RunScope.NEW_WORK)
    if state is LifecycleState.RETIRED:
        deprecated = ItemLifecycle(
            state=LifecycleState.DEPRECATED, reason="Fictional.", replaced_by="none"
        )
        await merged(
            content_module,
            project,
            [ReplaceItem(tool_ref.item_id, tool.model_copy(update={"lifecycle": deprecated}))],
        )
    ended = tool.model_copy(update={"lifecycle": ItemLifecycle(state=state, reason="Fictional.")})
    await merged(content_module, project, [ReplaceItem(tool_ref.item_id, ended)])
    with pytest.raises(DmwError) as refused:
        await lifecycles.require_workflow_startable(workflow_ref, version, scope=RunScope.NEW_WORK)
    expected = (
        ErrorCode.ITEM_RETIRED if state is LifecycleState.RETIRED else ErrorCode.ITEM_WITHDRAWN
    )
    assert refused.value.code is expected
    assert refused.value.details["items"] == [str(tool_ref)]
    if state is LifecycleState.RETIRED:
        states = await lifecycles.require_workflow_startable(
            workflow_ref, version, scope=RunScope.RUNNING_WORK
        )
        assert next(s for s in states if s.reference == tool_ref).lifecycle.state is state
    else:
        with pytest.raises(DmwError) as stopped:
            await lifecycles.require_workflow_startable(
                workflow_ref, version, scope=RunScope.RUNNING_WORK
            )
        assert stopped.value.code is ErrorCode.ITEM_WITHDRAWN


async def _definitions(content_module: ContentModule) -> ChangeSetView:
    return await propose_annotation_workflow(
        content_module, project_id=ProjectId.generate(), actor=AUTHOR
    )


def test_placeholders_are_names_in_braces_and_double_braces_escape() -> None:
    template = ANNOTATION_PROMPT.template()

    assert template.placeholder_names == {"labels", "document"}
    rendered = template.render({"labels": "L", "document": "D"})
    assert '{"label": "person"}' in rendered
    assert "write {labels} literally" in rendered
    assert PromptTemplate.parse("{Not_a_name} {1x} {a-b}").placeholder_names == frozenset()


@pytest.mark.asyncio
async def test_w8_configurations_round_trip_and_open_as_typed_items(
    content_module: ContentModule,
) -> None:
    view = await _definitions(content_module)
    items = content_module.process_items
    workflow_reference = VersionRef.parse(
        new_reference(view, ProjectItemKind.WORKFLOW, "Annotate and model")
    )

    opened = await items.open_workflow(workflow_reference)
    uses = [step for step in opened.steps if isinstance(step, StepUse)]
    annotate = await items.open_step(VersionRef.parse(uses[0].step))
    assert isinstance(annotate.definition, AgentStepDefinition)
    prompt = await items.open_prompt(VersionRef.parse(annotate.definition.prompt))

    assert opened == workflow(*(step.step for step in uses))
    assert prompt == ANNOTATION_PROMPT
    assert [item.kind for item in view.diff.items].count(ProjectItemKind.STEP) == 3
    with pytest.raises(DmwError) as wrong_kind:
        await items.open_prompt(workflow_reference)
    assert wrong_kind.value.code is ErrorCode.RESOURCE_NOT_FOUND


@pytest.mark.asyncio
async def test_resending_a_definition_unchanged_makes_no_commit(
    content_module: ContentModule,
) -> None:
    view = await _definitions(content_module)
    reference = VersionRef.parse(
        new_reference(view, ProjectItemKind.WORKFLOW, "Annotate and model")
    )
    stored = await content_module.process_items.open_workflow(reference)

    again = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[ReplaceItem(item_id=reference.item_id, content=stored)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    assert again.diff.head == view.diff.head


@pytest.mark.asyncio
async def test_floating_and_pinned_selectors_resolve_at_a_model_version(
    content_module: ContentModule,
) -> None:
    view = await _definitions(content_module)
    version = CollectionVersionRef(collection_id=view.record.collection_id, commit=view.diff.head)
    label_list = VersionRef.parse(new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name))
    items = content_module.process_items

    floating = await items.resolve_item(
        version, FloatingItemSelector(item=str(label_list.item_id)), ProjectItemKind.LABEL_LIST
    )
    pinned = await items.resolve_item(
        version, PinnedItemSelector(version=str(label_list)), ProjectItemKind.LABEL_LIST
    )

    assert floating == pinned == label_list
    with pytest.raises(DmwError) as wrong_kind:
        await items.resolve_item(
            version, PinnedItemSelector(version=str(label_list)), ProjectItemKind.PROMPT
        )
    assert wrong_kind.value.code is ErrorCode.RESOURCE_NOT_FOUND


@pytest.mark.asyncio
async def test_step_pinning_the_wrong_kind_or_mismatching_its_prompt_is_refused(
    content_module: ContentModule,
) -> None:
    view = await _definitions(content_module)
    label_list = new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name)
    proposal_prompt = new_reference(view, ProjectItemKind.PROMPT, PROPOSAL_PROMPT.name)
    pins_a_label_list = annotation_step(label_list, label_list.split("@")[0])
    misses_placeholders = annotation_step(proposal_prompt, label_list.split("@")[0])

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[CreateItem(pins_a_label_list), CreateItem(misses_placeholders)],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    problems = refused.value.details["problems"]
    assert isinstance(problems, list)
    paths = {str(problem["path"]) for problem in problems if isinstance(problem, dict)}
    assert "edits.0.content.definition.prompt" in paths
    assert "edits.1.content.definition.placeholders.document" in paths
    assert "edits.1.content.definition.placeholders" in paths  # {annotations} has no source


@pytest.mark.asyncio
async def test_a_tool_only_selector_is_refused_in_an_agent_prompt_placeholder(
    content_module: ContentModule,
) -> None:
    """Spec: S2 eligibility design rejects the live accepted_instance_data@1 witness."""
    view = await _definitions(content_module)
    step = annotation_step(
        new_reference(view, ProjectItemKind.PROMPT, ANNOTATION_PROMPT.name),
        new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name).split("@")[0],
    ).model_dump(mode="json")
    step["definition"]["placeholders"]["document"]["selector"] = {
        "kind": "accepted_instance_data",
        "version": 1,
    }
    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[CreateItem(StepContent.model_validate(step))],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )
    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    assert refused.value.details["problems"] == [
        {
            "path": "edits.0.content.definition.placeholders.document.selector",
            "message": "'accepted_instance_data' is a tool input, not an agent prompt placeholder.",
        }
    ]


@pytest.mark.asyncio
async def test_unknown_selector_version_and_mistyped_binding_are_refused(
    content_module: ContentModule,
) -> None:
    view = await _definitions(content_module)
    annotate = new_reference(view, ProjectItemKind.STEP, "Annotate entities")
    future_selector = annotation_step(
        new_reference(view, ProjectItemKind.PROMPT, ANNOTATION_PROMPT.name),
        new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name).split("@")[0],
    ).model_dump(mode="json")
    future_selector["definition"]["placeholders"]["document"]["selector"]["version"] = 9
    # The proposal step's annotations input does not accept the annotation step's text answer.
    mistyped = workflow(
        annotate,
        new_reference(view, ProjectItemKind.STEP, "Review annotations"),
        new_reference(view, ProjectItemKind.STEP, "Propose classes"),
    )
    mistyped_steps = mistyped.model_dump(mode="json")
    mistyped_steps["steps"][2]["input_bindings"]["annotations"] = {
        "from_step": "annotate",
        "part": "answer",
    }

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[
                CreateItem(StepContent.model_validate(future_selector)),
                CreateItem(WorkflowContent.model_validate(mistyped_steps)),
            ],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    problems = refused.value.details["problems"]
    assert isinstance(problems, list)
    paths = {str(problem["path"]) for problem in problems if isinstance(problem, dict)}
    assert paths == {
        "edits.0.content.definition.placeholders.document.selector.version",
        "edits.1.content.steps.2.input_bindings.annotations.part",
    }


def test_rules_within_one_definition_are_checked_on_validation() -> None:
    annotate = annotation_step(
        "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@3b18e512dba79e4c8300dd08aeb37f8e728b8dad",
        "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b",
    ).model_dump(mode="json")
    annotate["definition"]["requirements"] = [{"capability": "text", "equals": True}]

    with pytest.raises(ValidationError, match="requires the capability 'tools'"):
        StepContent.model_validate(annotate)
    with pytest.raises(ValidationError, match="not an earlier step"):
        WorkflowContent.model_validate(
            {
                "kind": "workflow",
                "name": "Backwards",
                "description": "",
                "structure": {"kind": "sequence"},
                "exports": {},
                "steps": [
                    {
                        "key": "first",
                        "step": "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@"
                        "3b18e512dba79e4c8300dd08aeb37f8e728b8dad",
                        "role": "main",
                        "start": "automatic",
                        "input_bindings": {"x": {"from_step": "first", "part": "answer"}},
                    }
                ],
                "derived_from": None,
            }
        )
