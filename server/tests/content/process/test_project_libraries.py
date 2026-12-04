"""Libraries and role bindings (process-governance.md PG-5, GW-5, GW-7): a fictional library
whose step reads its label list by role, and projects that pin it and bind the role to
their own data. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import BINDINGS_SCHEMA, ModuleKind
from dmw.content.process.tools import ToolContent, parse_tool
from dmw.content.public.process import ArtifactContent, RoleItemSelector, SkillContent, StepContent
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_definitions import (
    ANNOTATION_PROMPT,
    LABELS,
    PROPOSAL_PROMPT,
    REVIEW_STEP,
    annotation_step,
    new_reference,
    proposal_step,
    workflow,
)
from tests.content.process.test_process_item_formats import TOOL_FILE, embedding_tool_file
from tests.support import admit_any_pins
from tests.threads.process_support import guideline_tool

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.public.project import ChangeSetView

AUTHOR: Final = UserId.generate()
ROLE: Final = "label_list"


def bindings_artifact(
    module: ModuleKind,
    *,
    libraries: Mapping[str, str] | None = None,
    roles: Mapping[str, str] | None = None,
) -> ArtifactContent:
    pins: dict[str, JsonValue] = {**(libraries or {})}
    bound: dict[str, JsonValue] = {**(roles or {})}
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional bindings",
            "description": "Binds the fictional roles to this project's own items.",
            "media_type": "application/json",
            "schema": BINDINGS_SCHEMA,
            "derived_from": [],
            "content": {
                "module": module.value,
                "libraries": pins,
                "roles": bound,
            },
        }
    )


def _by_role(step: StepContent) -> StepContent:
    """The fictional annotation step reading its label list by role, as a library's would."""
    dumped: JsonValue = step.model_dump(mode="json")
    assert isinstance(dumped, dict)
    definition = dumped["definition"]
    assert isinstance(definition, dict)
    placeholders = definition["placeholders"]
    assert isinstance(placeholders, dict)
    labels = placeholders["labels"]
    assert isinstance(labels, dict)
    selector = labels["selector"]
    assert isinstance(selector, dict)
    selector["label_list"] = {"role": ROLE}
    return StepContent.model_validate(dumped)


async def merged(
    content: ContentModule, project: ProjectId, edits: list[ItemEdit]
) -> ChangeSetView:
    view = await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional change",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )
    return view


async def fictional_library(
    content: ContentModule,
) -> tuple[ProjectId, CollectionVersionRef, str, str]:
    """A library: its bindings, a prompt, a step reading the label list by role, a review
    step and the Workflow wiring them. Returns its project, version, step and Workflow."""
    library = ProjectId.generate()
    await merged(content, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    view = await merged(
        content,
        library,
        [CreateItem(ANNOTATION_PROMPT), CreateItem(PROPOSAL_PROMPT), CreateItem(REVIEW_STEP)],
    )
    prompt = new_reference(view, ProjectItemKind.PROMPT, ANNOTATION_PROMPT.name)
    review = new_reference(view, ProjectItemKind.STEP, "Review annotations")
    proposal = proposal_step(new_reference(view, ProjectItemKind.PROMPT, PROPOSAL_PROMPT.name))
    by_role = _by_role(annotation_step(prompt, str(ItemId.generate())))
    view = await merged(content, library, [CreateItem(by_role), CreateItem(proposal)])
    step = new_reference(view, ProjectItemKind.STEP, "Annotate entities")
    propose = new_reference(view, ProjectItemKind.STEP, "Propose classes")
    view = await merged(content, library, [CreateItem(workflow(step, review, propose))])
    flow = new_reference(view, ProjectItemKind.WORKFLOW, "Annotate and model")
    return library, await content.project_content.latest_version(library), step, flow


async def pinning_project(
    content: ContentModule, library: ProjectId, version: CollectionVersionRef
) -> tuple[ProjectId, str]:
    """A project with its own label list, pinning the library and binding the role."""
    project = ProjectId.generate()
    view = await merged(content, project, [CreateItem(LABELS)])
    labels = new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name)
    bindings = bindings_artifact(
        ModuleKind.PROJECT,
        libraries={str(library): str(version)},
        roles={ROLE: labels.split("@")[0]},
    )
    await merged(content, project, [CreateItem(bindings)])
    return project, labels


@pytest.mark.asyncio
async def test_a_project_runs_a_library_step_with_its_own_bound_data(
    content_module: ContentModule,
) -> None:
    library, version, step, flow = await fictional_library(content_module)
    project, labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)

    resolved = await content_module.process_items.resolve_item(
        latest, RoleItemSelector(role=ROLE), ProjectItemKind.LABEL_LIST
    )
    assert str(resolved) == labels
    listing = await content_module.process_contracts.list_workflows(latest, text_filter=None)
    (entry,) = listing.workflows
    assert (str(entry.reference), entry.library) == (flow, library)
    found = await content_module.process_items.find_item(latest, VersionRef.parse(step).item_id)
    assert str(found) == step


@pytest.mark.asyncio
async def test_a_role_the_project_does_not_bind_is_not_found(
    content_module: ContentModule,
) -> None:
    library, version, _step, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)
    with pytest.raises(DmwError) as raised:
        await content_module.process_items.resolve_item(
            latest, RoleItemSelector(role="guideline"), ProjectItemKind.ARTIFACT
        )
    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert raised.value.details == {"resource_kind": "role", "role": "guideline"}


@pytest.mark.asyncio
async def test_library_references_pass_only_in_projects_that_pin_the_library(
    content_module: ContentModule,
) -> None:
    library, version, step, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    other = ProjectId.generate()
    await merged(content_module, other, [CreateItem(LABELS)])
    guard = content_module.collection_versions.require_in_project
    for reference in (VersionRef.parse(step), VersionRef.parse(flow)):
        await guard(project, reference)
        await guard(library, reference)
        with pytest.raises(DmwError) as raised:
            await guard(other, reference)
        assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND


@pytest.mark.asyncio
async def test_library_references_follow_the_pinned_version(
    content_module: ContentModule,
) -> None:
    """What is pinned is the project's (JD-2): the pinned library version and its history,
    older versions of its items included. The library's later versions and its drafts are
    not, so a project's references to them are not found (M-3)."""
    library, first, step, _flow = await fictional_library(content_module)
    created = await merged(content_module, library, [CreateItem(LABELS)])
    older = new_reference(created, ProjectItemKind.LABEL_LIST, LABELS.name)
    revised = LABELS.model_copy(update={"name": "Fictional labels, revised"})
    await merged(content_module, library, [ReplaceItem(VersionRef.parse(older).item_id, revised)])
    pinned = await content_module.project_content.latest_version(library)
    project, _labels = await pinning_project(content_module, library, pinned)
    later_prompt = ANNOTATION_PROMPT.model_copy(update={"name": "Fictional later prompt"})
    later = await merged(content_module, library, [CreateItem(later_prompt)])
    after_pin = new_reference(later, ProjectItemKind.PROMPT, later_prompt.name)
    newest = await content_module.project_content.latest_version(library)
    draft_prompt = PROPOSAL_PROMPT.model_copy(update={"name": "Fictional draft prompt"})
    draft = await content_module.project_change_sets.propose_change_set(
        project_id=library,
        title="Fictional draft",
        edits=[CreateItem(draft_prompt)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    drafted = new_reference(draft, ProjectItemKind.PROMPT, draft_prompt.name)
    guard = content_module.collection_versions.require_in_project

    for held in (VersionRef.parse(step), VersionRef.parse(older), first, pinned):
        await guard(project, held)
    for outside in (VersionRef.parse(after_pin), VersionRef.parse(drafted), newest):
        with pytest.raises(DmwError) as raised:
            await guard(project, outside)
        assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
        await guard(library, outside)


@pytest.mark.asyncio
async def test_bindings_pin_only_existing_libraries_and_bind_only_own_items(
    content_module: ContentModule,
) -> None:
    library, version, _step, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    project_version = await content_module.project_content.latest_version(project)
    cases = {
        "a project, not a library": {str(project): str(project_version)},
        "itself": {str(library): str(version)},
    }
    for case, libraries in cases.items():
        pinning = library if case == "itself" else ProjectId.generate()
        with pytest.raises(DmwError) as raised:
            await content_module.project_change_sets.propose_change_set(
                project_id=pinning,
                title=f"Pin {case}",
                edits=[CreateItem(bindings_artifact(ModuleKind.PROJECT, libraries=libraries))]
                if case != "itself"
                else [
                    ReplaceItem(
                        item_id=await _bindings_item(content_module, library),
                        content=bindings_artifact(ModuleKind.LIBRARY, libraries=libraries),
                    )
                ],
                actor=AUTHOR,
                admit_pins=admit_any_pins,
            )
        assert raised.value.code is ErrorCode.DEFINITION_INVALID, case
    with pytest.raises(DmwError) as raised:
        await content_module.project_change_sets.propose_change_set(
            project_id=ProjectId.generate(),
            title="Bind a role to nothing",
            edits=[
                CreateItem(
                    bindings_artifact(ModuleKind.PROJECT, roles={ROLE: str(ItemId.generate())})
                )
            ],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )
    assert raised.value.code is ErrorCode.DEFINITION_INVALID


@pytest.mark.asyncio
async def test_a_floating_artifact_must_exist_in_a_project_but_not_in_a_library(
    content_module: ContentModule,
) -> None:
    skill = SkillContent.model_validate(
        {
            "kind": "skill",
            "name": "fictional-places",
            "description": "Tell invented places apart.",
            "files": [
                {"path": "references/glossary.md", "artifact": {"item": str(ItemId.generate())}}
            ],
            "body": "# Fictional places\n\nRead the glossary first.\n",
        }
    )
    library, _version, _step, _flow = await fictional_library(content_module)
    await merged(content_module, library, [CreateItem(skill)])
    with pytest.raises(DmwError) as raised:
        await merged(content_module, ProjectId.generate(), [CreateItem(skill)])
    assert raised.value.code is ErrorCode.DEFINITION_INVALID


async def _bindings_item(content: ContentModule, project: ProjectId) -> ItemId:
    latest = await content.project_content.latest_version(project)
    found = await content.project_libraries.bindings(latest)
    assert found is not None
    return found.reference.item_id


@pytest.mark.asyncio
async def test_a_library_tool_comes_with_every_tool_of_its_library_version(
    content_module: ContentModule,
) -> None:
    """A PC owner may approve a library version's tools in one decision (connector.md TA-2):
    a tool from a pinned library version is sent with that version's tool files; a
    project's own tool is not."""
    library = ProjectId.generate()
    await merged(content_module, library, [CreateItem(bindings_artifact(ModuleKind.LIBRARY))])
    expand = parse_tool(TOOL_FILE.encode()).content
    guideline = guideline_tool()
    assert isinstance(guideline, ToolContent)
    view = await merged(content_module, library, [CreateItem(expand), CreateItem(guideline)])
    expand_ref = VersionRef.parse(new_reference(view, ProjectItemKind.TOOL, expand.name))
    version = await content_module.project_content.latest_version(library)
    project, _labels = await pinning_project(content_module, library, version)
    embed = parse_tool(embedding_tool_file("local").encode()).content
    own = await merged(content_module, project, [CreateItem(embed)])
    own_ref = VersionRef.parse(new_reference(own, ProjectItemKind.TOOL, embed.name))
    latest = await content_module.project_content.latest_version(project)

    found = await content_module.process_items.tool_library(latest, expand_ref)
    assert found is not None
    assert (found.project_id, found.version) == (library, version)
    assert sorted(tool.name for tool in found.tools) == sorted([expand.name, guideline.name])
    listed = next(tool for tool in found.tools if tool.reference == expand_ref)
    assert listed.text.encode() == await content_module.process_items.tool_file(expand_ref)
    assert await content_module.process_items.tool_library(latest, own_ref) is None
