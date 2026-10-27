"""The steps and Workflows a project can use, with what they take and give, and which fit
(ADR-0032 D2, D3, D7; F28, F36; built provisionally, awaiting acceptance). Each needs
`read_project` in the project.

Each reads the project's own items and those of the libraries it pins, at a model version
(the latest if none is named). An input lists its kinds, one or more, so a union reads
"Text or Annotations" (R-10). `prepare` answers what can start from what is at hand, with
the start form; its reasons are codes the web app words in each language.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Literal, Self

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content.public.process import (
    AvailableKind,
    DataKind,
    DisabledCode,
    InputDeclaration,
    OutputDeclaration,
    PreparedInput,
    ValueSource,
    WantedOutput,
    WorkflowInputDeclaration,
    WorkflowPurpose,
)
from dmw.content.public.services import (
    Preparation,
    PrepareIntent,
    StepListing,
    WorkflowListing,
    WorkflowListingEntry,
)
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef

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


class DeclaredWorkflowInputBody(DeclaredInputBody):
    destination: str = Field(
        description="`<flat step key>.<step input>`: the step input it fills; the input "
        "name is after the last dot."
    )

    @classmethod
    def of_workflow(cls, declaration: WorkflowInputDeclaration) -> Self:
        return cls(
            **DeclaredInputBody.of(declaration).model_dump(), destination=declaration.destination
        )


class DeclaredOutputBody(_Body):
    name: str
    kind: DataKind
    item_kinds: list[str] = Field(
        default_factory=list,
        description="With `item` or `change_set`: the item kinds it may hold; empty: any.",
    )

    @classmethod
    def of(cls, declaration: OutputDeclaration) -> Self:
        return cls(
            name=declaration.name,
            kind=declaration.kind,
            item_kinds=[kind.value for kind in declaration.item_kinds],
        )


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
    inputs: list[DeclaredWorkflowInputBody] = Field(
        description="What it takes to start: declared, or derived from its steps."
    )
    outputs: list[DeclaredOutputBody] = Field(description="Its exports.")
    purpose: WorkflowPurpose | None = Field(
        default=None,
        description="The job a shipped Workflow does, so the web app finds it without its "
        "name or ID: `edit_item`, `keep_memory` or `review_memories` (ADR-0031 D3, built "
        "provisionally); none for every other Workflow.",
    )

    @classmethod
    def of(cls, entry: WorkflowListingEntry) -> Self:
        return cls(
            reference=str(entry.reference),
            name=entry.name,
            description=entry.description,
            step_count=entry.step_count,
            reads_source_version=entry.reads_source_version,
            runs_in_project=entry.runs_in_project,
            inputs=[
                DeclaredWorkflowInputBody.of_workflow(item) for item in entry.declarations.inputs
            ],
            outputs=[DeclaredOutputBody.of(item) for item in entry.declarations.outputs],
            purpose=entry.purpose,
        )


class WorkflowListingBody(_Body):
    version: str
    workflows: list[WorkflowListingEntryBody]

    @classmethod
    def of(cls, listing: WorkflowListing) -> Self:
        return cls(
            version=str(listing.version),
            workflows=[WorkflowListingEntryBody.of(entry) for entry in listing.workflows],
        )


class PrepareBody(_Body):
    version: str | None = Field(
        default=None, description="Commit ID of the model version; the latest if none."
    )
    available: list[AvailableKind] = Field(
        default_factory=list,
        description="What it starts from, such as `[{kind: document}]`; empty: nothing.",
    )
    wanted_output: WantedOutput | None = Field(
        default=None, description="What it wants made, such as `{kind: corpus_import}`."
    )
    workflow: str | None = Field(
        default=None,
        description="The Workflow version picked first; it is prepared even if it is not "
        "eligible, so its reasons show why.",
    )
    values: dict[str, JsonValue] = Field(
        default_factory=dict, description="This run's values, by exposed input name."
    )


class DisabledReasonBody(_Body):
    code: DisabledCode
    input: str | None
    kinds: list[DataKind]


class PreparedInputBody(DeclaredWorkflowInputBody):
    value_source: ValueSource
    value: JsonValue = Field(description="The value from its source; `null` from the context.")

    @classmethod
    def of_prepared(cls, prepared: PreparedInput) -> Self:
        fields = DeclaredWorkflowInputBody.of_workflow(prepared.declaration).model_dump()
        return cls(
            **{**fields, "default": prepared.default},
            value_source=prepared.source,
            value=prepared.value,
        )


class PreparedWorkflowBody(_Body):
    reference: str
    name: str
    description: str
    library: str | None
    ready: bool
    disabled_reasons: list[DisabledReasonBody]
    inputs: list[PreparedInputBody]
    form_schema: dict[str, JsonValue] = Field(
        description="The start form as JSON Schema 2020-12; DMW's kinds are `x-dmw-kinds`."
    )


class PreparationBody(_Body):
    version: str
    workflows: list[PreparedWorkflowBody]

    @classmethod
    def of(cls, preparation: Preparation) -> Self:
        return cls(
            version=str(preparation.version),
            workflows=[
                PreparedWorkflowBody(
                    reference=str(prepared.entry.reference),
                    name=prepared.entry.name,
                    description=prepared.entry.description,
                    library=None if prepared.entry.library is None else str(prepared.entry.library),
                    ready=prepared.readiness.ready,
                    disabled_reasons=[
                        DisabledReasonBody(
                            code=reason.code, input=reason.input, kinds=list(reason.kinds)
                        )
                        for reason in prepared.readiness.reasons
                    ],
                    inputs=[
                        PreparedInputBody.of_prepared(item) for item in prepared.readiness.inputs
                    ],
                    form_schema=prepared.form_schema,
                )
                for prepared in preparation.workflows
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


@process_contracts_router.post(
    "/projects/{project_id}/content/prepare",
    summary="The Workflows that can start from what is at hand, with their inputs, values, "
    "readiness and start form; writes nothing",
    responses=CONTENT_READ_RESPONSES,
)
async def prepare(project_id: str, body: PrepareBody, caller: Caller) -> PreparationBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, body.version)
    preparation = await caller.content.process_contracts.prepare(
        PrepareIntent(
            version=model_version,
            available=tuple(body.available),
            wanted_output=body.wanted_output,
            workflow=None if body.workflow is None else VersionRef.parse(body.workflow),
            values=dict(body.values),
        )
    )
    return PreparationBody.of(preparation)
