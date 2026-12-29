"""Spec: Q1 option A as Johannes ordered it (3 Nov, 09:40: "Defaults don't overrule project
settings. Defaults can be that it is a project setting"; ADR-0032 amendment 2). For a part a step
reads through a project role, here its guideline: the value picked for this Run comes first, then
the project's setting (the item its bindings assign to the role), then a fixed default, the
Workflow's, used only where the project assigns nothing to the role. Through the real path over
a disposable MongoDB; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import (
    ArtifactContent,
    PromptContent,
    StepContent,
    ValueSource,
    WorkflowInputDeclaration,
    step_declarations,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.threads.fictional_threads import LABELS, annotation_step
from tests.threads.process_support import Proposal, use, workflow

if TYPE_CHECKING:
    from dmw.threads import LoadedThread, ThreadBindings
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PROJECTS: Final = "Mark the invented register's people."
"""The guideline the project's bindings assign to the role."""
FIXED: Final = "Mark the invented register's places."
"""The guideline the Workflow names as its fixed default."""
PICKED: Final = "Mark the invented register's ships."
"""Another guideline, picked for one Run."""


@pytest.mark.parametrize(
    ("binds_role", "picks", "guideline"),
    [
        (True, False, PROJECTS),
        (False, False, FIXED),  # the fixed default applies where the project assigns nothing
        (True, True, PICKED),  # a value picked for the Run comes before both
    ],
    ids=["the project's setting", "the fixed default", "picked for the Run"],
)
async def test_the_projects_setting_comes_before_the_workflows_fixed_default(
    world: World, *, binds_role: bool, picks: bool, guideline: str
) -> None:
    loaded, picked = await _start(world, binds_role=binds_role)
    values = {"guideline": picked} if picks else None
    assert await _guideline(world, loaded, values) == guideline


async def test_a_fixed_default_naming_an_item_the_project_may_not_name_is_refused(
    world: World,
) -> None:
    """Sol r1 S1: a Workflow's fixed default for a part read from the project names only a
    version the project may name. Its write is refused otherwise (`pin_admission`), so a Run
    never reads an item from outside the project through it."""
    elsewhere = f"{ItemId.generate()}@{'c' * 40}"
    with pytest.raises(DmwError) as refused:
        await _start(world, binds_role=False, fixed_default=elsewhere)
    assert refused.value.code is ErrorCode.DEFINITION_INVALID


async def _guideline(
    world: World, loaded: LoadedThread, values: dict[str, str] | None = None
) -> str | None:
    """The text the step's guideline part reads now, with `values` given for the Run."""
    parts = await world.threads.reads.prompt_parts(
        loaded.thread.thread_id, "annotate", reader=world.host, values=values
    )
    (guideline,) = [part for part in parts.parts if part.use.placeholder == "guideline"]
    return guideline.text


@pytest.mark.parametrize(
    ("binds_role", "source"),
    [(True, ValueSource.PROJECT_ITEM), (False, ValueSource.WORKFLOW_DEFAULT)],
)
async def test_preparing_a_start_reads_the_guideline_in_the_same_order(
    world: World, *, binds_role: bool, source: ValueSource
) -> None:
    """Sol r2 N1: the start form and each step's plan give the Workflow input that exposes
    the guideline the source a run gives it: the project's setting where the project assigns
    the role, else the fixed default. Neither keeps the Run from starting."""
    pipeline, bindings, _ = await _proposed(world, binds_role=binds_role)
    prepared = await world.threads.starts.prepare_start(
        world.project_id, pipeline, bindings, {}, reader=world.host
    )
    (exposed,) = [
        item for item in prepared.readiness.inputs if item.declaration.name == "guideline"
    ]
    (step,) = prepared.steps
    (planned,) = [item for item in step.inputs if item.declaration.name == "guideline"]
    assert (exposed.source, planned.source) == (source, source)
    assert [reason for reason in prepared.readiness.reasons if reason.input == "guideline"] == []


async def _start(
    world: World, *, binds_role: bool, fixed_default: str | None = None
) -> tuple[LoadedThread, str]:
    """A Run whose step reads its guideline through the role `annotation_guideline`, in a
    Workflow whose fixed default is another guideline; the project's bindings assign the role
    (`binds_role`) or nothing. Returns the Run and a third guideline's version, to pick."""
    pipeline, bindings, picked = await _proposed(
        world, binds_role=binds_role, fixed_default=fixed_default
    )
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate a fictional entry by the project's guideline",
        workflow=pipeline,
        bindings=bindings,
        settings=world.settings(),
        actor=world.host,
        client_key=f"start-{binds_role}",
    )
    return loaded, picked


async def _proposed(
    world: World, *, binds_role: bool, fixed_default: str | None = None
) -> tuple[VersionRef, ThreadBindings, str]:
    """`_start`'s Workflow, merged: the Workflow, the bindings a start takes at the merged
    content version, and the version of a third guideline, to pick."""
    proposal = Proposal(world)
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Annotate", text="{guideline}\n{labels}\n{document}")
    )
    labels = (await proposal.add(LABELS)).split("@")[0]
    projects = await proposal.add(_guideline_artifact("The project's guideline", PROJECTS))
    fixed = await proposal.add(_guideline_artifact("A fixed guideline", FIXED))
    picked = await proposal.add(_guideline_artifact("Another guideline", PICKED))
    if binds_role:
        await proposal.add(_bindings({"annotation_guideline": projects.split("@")[0]}))
    step_content = _guided_step(prompt, labels)
    step = await proposal.add(step_content)
    (guideline,) = [
        declaration
        for declaration in step_declarations(step_content.definition, None).inputs
        if declaration.name == "guideline"
    ]
    declared = WorkflowInputDeclaration(
        **{**guideline.model_dump(), "default": fixed_default or fixed},
        destination="annotate.guideline",
    )
    pipeline = await proposal.add(
        workflow([use("annotate", step, start="on_request")]).model_copy(
            update={"declared_inputs": (declared,)}
        )
    )
    version = await proposal.merge()
    bindings = world.bindings.model_copy(update={"content_version": str(version)})
    return VersionRef.parse(pipeline), bindings, picked


def _guided_step(prompt: str, labels: str) -> StepContent:
    step = annotation_step(prompt, labels, required=False).model_dump(mode="json")
    definition = step["definition"]
    assert isinstance(definition, dict)
    placeholders = definition["placeholders"]
    assert isinstance(placeholders, dict)
    placeholders["guideline"] = {
        "source": "selector",
        "selector": {"kind": "item", "version": 1, "item": {"role": "annotation_guideline"}},
    }
    return StepContent.model_validate(step)


def _guideline_artifact(name: str, text: str) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": name,
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": text,
        }
    )


def _bindings(roles: dict[str, str]) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional bindings",
            "media_type": "application/json",
            "schema": "dmw-bindings/1",
            "derived_from": [],
            "content": {"module": "project", "libraries": {}, "roles": roles},
        }
    )
