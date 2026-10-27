"""The steps and Workflows a project can use, with what they take and give (ADR-0032 D2,
D3; F36; built provisionally, awaiting acceptance). Reading needs `read_project` in the
project.

Each lists the project's own items and those of the libraries it pins, at a model version
(the latest if none is named). An input lists its kinds, one or more, so a union reads
"Text or Annotations" (R-10).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Literal, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content.public.process import DataKind, InputDeclaration, OutputDeclaration
from dmw.content.public.services import StepListing, WorkflowListing
from dmw.kernel.ids import ProjectId

process_contracts_router = APIRouter(tags=["project content"])

VersionQuery = Annotated[str | None, Query(description="Commit ID of the model version.")]
TextQuery = Annotated[str | None, Query(description="Text in the name or description.")]


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DeclaredInputBody(_Body):
    name: str
    kinds: list[DataKind] = Field(description="One or more: it takes a value of any of them.")
    required: bool
    default: JsonValue = Field(description="The step's default; `null` if it has none.")
    label: str
    description: str
    segment_type: str | None = Field(
        default=None, description="With `segment`: the segment type it takes; `null`: any."
    )
    item_kind: str | None = Field(
        default=None, description="With `item`: the item kind it takes; `null`: any."
    )

    @classmethod
    def of(cls, declaration: InputDeclaration) -> Self:
        return cls(
            name=declaration.name,
            kinds=list(declaration.kinds),
            required=declaration.required,
            default=declaration.default,
            label=declaration.label,
            description=declaration.description,
            segment_type=declaration.segment_type,
            item_kind=None if declaration.item_kind is None else declaration.item_kind.value,
        )


class DeclaredOutputBody(_Body):
    name: str
    kind: DataKind

    @classmethod
    def of(cls, declaration: OutputDeclaration) -> Self:
        return cls(name=declaration.name, kind=declaration.kind)


class StepListingEntryBody(_Body):
    reference: str
    name: str
    description: str
    step_kind: Literal["agent", "human", "tool"]
    library: str | None = Field(
        description="The library project the step comes from; `null` for the project's own."
    )
    inputs: list[DeclaredInputBody]
    outputs: list[DeclaredOutputBody]


class StepListingBody(_Body):
    version: str
    steps: list[StepListingEntryBody]

    @classmethod
    def of(cls, listing: StepListing) -> Self:
        return cls(
            version=str(listing.version),
            steps=[
                StepListingEntryBody(
                    reference=str(entry.reference),
                    name=entry.name,
                    description=entry.description,
                    step_kind=entry.definition.kind,
                    library=None if entry.library is None else str(entry.library),
                    inputs=[DeclaredInputBody.of(item) for item in entry.declarations.inputs],
                    outputs=[DeclaredOutputBody.of(item) for item in entry.declarations.outputs],
                )
                for entry in listing.steps
            ],
        )


class WorkflowListingEntryBody(_Body):
    reference: str
    name: str
    description: str
    step_count: int
    reads_source_version: bool = Field(
        description="A step reads the Thread's bound source version: the Workflow can "
        "update a corpus from a hosted source."
    )
    runs_in_project: bool = Field(
        description="The project runs it: one of its own, or a library Workflow its bindings "
        "name. Pickers offer these first."
    )


class WorkflowListingBody(_Body):
    version: str
    workflows: list[WorkflowListingEntryBody]

    @classmethod
    def of(cls, listing: WorkflowListing) -> Self:
        return cls(
            version=str(listing.version),
            workflows=[
                WorkflowListingEntryBody(
                    reference=str(entry.reference),
                    name=entry.name,
                    description=entry.description,
                    step_count=entry.step_count,
                    reads_source_version=entry.reads_source_version,
                    runs_in_project=entry.runs_in_project,
                )
                for entry in listing.workflows
            ],
        )


@process_contracts_router.get(
    "/projects/{project_id}/content/workflows",
    summary="The Workflows of a model version (the latest if none is named): the library",
    responses=CONTENT_READ_RESPONSES,
)
async def list_workflows(
    project_id: str, caller: Caller, version: VersionQuery = None, query: TextQuery = None
) -> WorkflowListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.process_contracts.list_workflows(
        model_version, text_filter=query
    )
    return WorkflowListingBody.of(listing)


@process_contracts_router.get(
    "/projects/{project_id}/content/steps",
    summary="The steps a project can use at a model version (the latest if none is named), "
    "its libraries' included, with their inputs and outputs",
    responses=CONTENT_READ_RESPONSES,
)
async def list_steps(
    project_id: str, caller: Caller, version: VersionQuery = None, query: TextQuery = None
) -> StepListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.process_contracts.list_steps(model_version, text_filter=query)
    return StepListingBody.of(listing)
