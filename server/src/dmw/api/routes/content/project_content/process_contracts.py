"""The steps and Workflows a project can use, with what they take and give, and which fit
(ADR-0032 D2, D3, D7; F28, F36; built provisionally, awaiting acceptance). Each needs
`read_project` in the project.

Each reads the project's own items and those of the libraries it pins, at a model version
(the latest if none is named). An input lists the data types it accepts, one or more, so
a union reads "Text or Annotations" (R-10); a type is a class IRI with its cardinality and
facets (ADR-0032 D1). `prepare` answers what can start from what is at hand, with
the start form; its reasons are codes the web app words in each language. A Workflow
version's step plans before anything ran are what its graph shows, for any version the
project can read, not only one it lists (WD-1+3).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Mapping
from typing import Annotated, Final, Literal, Self

from fastapi import APIRouter, Query, Response
from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    Caller,
    RequestLanguage,
)
from dmw.api.routes.content.project_content.declaration_bodies import (
    AskedInputBody,
    Body,
    DeclaredWorkflowInputBody,
    DisabledReasonBody,
    StepPlanBody,
    TypeLineageBody,
)
from dmw.api.routes.content.project_content.process_listing_bodies import (
    StepListingBody,
    WorkflowListingBody,
)
from dmw.content.public.form_schema import titled_form_schema
from dmw.content.public.process import (
    DMWP,
    GivenType,
    PreparedInput,
    StepKind,
    Translation,
    TypeRef,
    ValueSource,
    WiringFacts,
    translated_label,
)
from dmw.content.public.project import ProjectItemKind
from dmw.content.public.services import (
    Preparation,
    PreparedWorkflow,
    PrepareIntent,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef

process_contracts_router = APIRouter(tags=["project content"])

ZIP: Final = "application/zip"
VersionQuery = Annotated[str | None, Query(description="Commit ID of the model version.")]
TextQuery = Annotated[str | None, Query(description="Text in the name or description.")]


class PrepareBody(Body):
    version: str | None = Field(
        default=None, description="Commit ID of the model version; the latest if none."
    )
    available: list[GivenType] = Field(
        default_factory=list,
        description="What it starts from, each with its classes, such as "
        f"`[{{types: ['{DMWP.term('Document').value}']}}]`; empty: nothing.",
    )
    wanted_output: TypeRef | None = Field(
        default=None,
        description=f"What it wants made, such as `{{type: '{DMWP.term('CorpusImport').value}'}}`.",
    )
    workflow: str | None = Field(
        default=None,
        description="The Workflow version picked first; it is prepared even if it is not "
        "eligible, so its reasons show why.",
    )
    values: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="This run's values, by exposed input name, or by destination "
        "(`<flat step key>.<input>`) for a step input the start asks for (`asked`).",
    )


class PreparedInputBody(DeclaredWorkflowInputBody):
    value_source: ValueSource
    value: JsonValue = Field(description="The value from its source; `null` from the context.")
    lineages: list[TypeLineageBody] = Field(
        default_factory=list,
        description="Each accepted type's lineage, in the order of `accepts`.",
    )
    takes_annotation_set: bool = Field(
        default=False,
        description="A picked annotation set's version reference fills it, and the server "
        "reads its annotations if the set fits (#230).",
    )
    binding: Literal["subject", "corpus", "source_version"] | None = Field(
        default=None,
        description="A context input's Thread binding: what the start binds to fill it, "
        "such as `subject`, the entries it works on (F99); `null` for an input a value fills.",
    )

    @classmethod
    def of_prepared(
        cls,
        prepared: PreparedInput,
        translations: Mapping[str, Translation] | None,
        language: str | None,
        filled: tuple[str, str, Mapping[str, Translation] | None] | None = None,
    ) -> Self:
        """`translations`: the Workflow's, whose input this is; its label in `language`, else
        the label of the step input it fills (`filled`, as `translated_label` takes it)."""
        declaration = prepared.declaration
        fields = DeclaredWorkflowInputBody.of_workflow(declaration).model_dump()
        label = translated_label(
            declaration.name, declaration.label, translations, language, filled
        )
        return cls(
            **{**fields, "default": prepared.default, "label": label},
            value_source=prepared.source,
            value=prepared.value,
            lineages=[TypeLineageBody.of(lineage) for lineage in prepared.lineages],
            takes_annotation_set=prepared.takes_annotation_set,
            binding=prepared.binding,
        )


class PreparedWorkflowBody(Body):
    reference: str
    name: str
    description: str
    library: str | None
    ready: bool
    disabled_reasons: list[DisabledReasonBody]
    inputs: list[PreparedInputBody]
    steps: list[StepPlanBody] = Field(
        description="Each step's plan before anything ran: which step fills which input, "
        "what it waits for, and what it asks for on their behalf."
    )
    asked: list[AskedInputBody] = Field(
        description="The step inputs no exposed input fills that the start asks for, by "
        "destination: a required one nothing fills, or one given a value."
    )
    form_schema: dict[str, JsonValue] = Field(
        description="The start form as JSON Schema 2020-12; DMW's data types are `x-dmw-types`."
    )

    @classmethod
    def of(cls, prepared: PreparedWorkflow, language: str | None) -> Self:
        """`language`: the inputs' labels in it, where their Workflow or step has them."""
        entry = prepared.entry
        translations = dict(entry.translations)
        inputs = [
            PreparedInputBody.of_prepared(
                item, translations, language, entry.filled_input(item.declaration)
            )
            for item in prepared.readiness.inputs
        ]
        asked = [AskedInputBody.of_asked(item, language) for item in prepared.asked]
        # The form's titles are these labels, so the form and the bodies say the same (Sol r10).
        titles = {i.name: i.label for i in inputs} | {a.destination: a.label for a in asked}
        return cls(
            reference=str(entry.reference),
            name=entry.name,
            description=entry.description,
            library=None if entry.library is None else str(entry.library),
            ready=prepared.readiness.ready,
            disabled_reasons=[DisabledReasonBody.of(item) for item in prepared.readiness.reasons],
            inputs=inputs,
            steps=[StepPlanBody.of(plan, language) for plan in prepared.steps],
            asked=asked,
            form_schema=titled_form_schema(prepared.form_schema, titles),
        )


class PreparationBody(Body):
    version: str
    workflows: list[PreparedWorkflowBody]

    @classmethod
    def of(cls, preparation: Preparation, language: str | None) -> Self:
        return cls(
            version=str(preparation.version),
            workflows=[
                PreparedWorkflowBody.of(prepared, language) for prepared in preparation.workflows
            ],
        )


@process_contracts_router.get(
    "/projects/{project_id}/content/workflows",
    summary="The Workflows of a model version (the latest if none is named): the library",
    responses=CONTENT_READ_RESPONSES,
)
async def list_workflows(  # noqa: PLR0913, PLR0917 - the route, its version, filters and language
    project_id: str,
    caller: Caller,
    language: RequestLanguage,
    version: VersionQuery = None,
    query: TextQuery = None,
    named: Annotated[
        str | None,
        Query(
            max_length=200,
            description="Only the Workflow offered under this name, compared as DMW compares "
            "Workflow names: the one a new Workflow saved under it continues.",
        ),
    ] = None,
) -> WorkflowListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listed = await caller.content.process_contracts.list_workflows(
        model_version, text_filter=query, named=named
    )
    # Each one's lifecycle is the current word, at its own project's `main` (PG-6, #251).
    listing = await caller.content.process_lifecycles.current_workflows(listed)
    # DMW's own project, which holds the library: known from its first install, also while
    # a later start reloads the library.
    basis = await caller.accounts.installation.dmw_project()
    return WorkflowListingBody.of(listing, basis, language)


@process_contracts_router.get(
    "/projects/{project_id}/content/workflows-giving",
    summary="The Workflows of a model version (the latest if none is named) whose outputs may "
    "give a data type or a kind of it, whatever they start from",
    responses=CONTENT_READ_RESPONSES,
)
async def list_workflows_giving(
    project_id: str,
    caller: Caller,
    gives: Annotated[
        str, Query(min_length=1, max_length=2000, description="The data type's class IRI.")
    ],
    version: VersionQuery = None,
) -> list[str]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    giving = await caller.content.type_contracts.workflows_giving(model_version, gives)
    return [str(reference) for reference in giving]


@process_contracts_router.get(
    "/projects/{project_id}/content/steps",
    summary="The steps a project can use at a model version (the latest if none is named), "
    "its libraries' included, with their inputs and outputs",
    responses=CONTENT_READ_RESPONSES,
)
async def list_steps(  # noqa: PLR0913, PLR0917 - the route, its version, filters and language
    project_id: str,
    caller: Caller,
    language: RequestLanguage,
    version: VersionQuery = None,
    query: TextQuery = None,
    kind: Annotated[
        StepKind | None,
        Query(
            description="Only the steps of this kind; without it, the kinds a Workflow places. "
            "Talk steps, which a review offers (F105), are listed only so."
        ),
    ] = None,
) -> StepListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.process_contracts.list_steps(
        model_version, text_filter=query, kind=kind
    )
    basis = await caller.accounts.installation.dmw_project()
    return StepListingBody.of(listing, language, basis)


@process_contracts_router.post(
    "/projects/{project_id}/content/prepare",
    summary="The Workflows that can start from what is at hand, with their inputs, values, "
    "readiness and start form; writes nothing",
    responses=CONTENT_READ_RESPONSES,
)
async def prepare(
    project_id: str, body: PrepareBody, caller: Caller, language: RequestLanguage
) -> PreparationBody:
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
    return PreparationBody.of(preparation, language)


class WorkflowStepPlansBody(Body):
    version: str = Field(description="The model version the Workflow's pins resolved at.")
    steps: list[StepPlanBody] = Field(
        description="Each step's plan before anything ran: what a person gives, what an earlier "
        "step fills, and the step's two axes (WD-1+3)."
    )


@process_contracts_router.get(
    "/projects/{project_id}/content/workflows/{workflow}/step-plans",
    summary="One exact Workflow version's step plans before anything ran, pins resolved at a "
    "model version (the latest if none is named): what its graph shows; writes nothing",
    responses=CONTENT_READ_RESPONSES,
)
async def read_workflow_step_plans(
    project_id: str,
    workflow: str,
    caller: Caller,
    language: RequestLanguage,
    version: VersionQuery = None,
) -> WorkflowStepPlansBody:
    """Any reviewed Workflow version the project may name, an earlier one too, as module B plans
    a run's steps (`step_plans`), not only one the project lists (`prepare`). It may name its
    own versions and what a library version it pins holds in its reviewed history, never a
    library's drafts (`may_reference`, M-3, JD-2); and only a version merged into its
    project's `main` (`is_reviewed`, P-5), since only reviewed items' pins were admitted (M-3:
    "pins inside reviewed items are the project's own content or its libraries'"). A draft's
    plans are the editor's (WD-1+3 slice 4)."""
    project, reference = await _named_workflow(caller, project_id, workflow)
    model_version = await caller.model_version(project, version)
    plans = await caller.content.process_contracts.step_plans(
        model_version, reference, WiringFacts()
    )
    return WorkflowStepPlansBody(
        version=str(model_version), steps=[StepPlanBody.of(plan, language) for plan in plans]
    )


@process_contracts_router.get(
    "/projects/{project_id}/content/workflows/{workflow}/ro-crate",
    summary="One exact Workflow version as a draft Workflow RO-Crate 1.1 zip, its pins resolved "
    "at the project's latest reviewed model version; writes nothing",
    responses={
        **CONTENT_READ_RESPONSES,
        200: {"description": "The crate (GW-11).", "content": {ZIP: {}}},
    },
    response_class=Response,
)
async def read_workflow_crate(project_id: str, workflow: str, caller: Caller) -> Response:
    """The Workflow version the step plans read, packaged with their pinned closure: its
    item files, the data model it is checked against and the process graph. A draft: no
    licence chosen, no DOI. Only at the latest reviewed version: an unmerged commit's pins
    were never reviewed (Sol r1 P1)."""
    project, reference = await _named_workflow(caller, project_id, workflow)
    model_version = await caller.model_version(project, None)
    crate = await caller.content.process_graphs.workflow_crate(model_version, reference)
    name = f"{reference.item_id}-{str(reference.version)[:12]}.crate.zip"
    return Response(
        content=crate,
        media_type=ZIP,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


async def _named_workflow(
    caller: Caller, project_id: str, workflow: str
) -> tuple[ProjectId, VersionRef]:
    """A reviewed Workflow version the project may name, for a caller who may read it."""
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    reference = VersionRef.parse(workflow)
    content = caller.content
    if not (
        await content.project_libraries.may_reference(project, reference)
        and await content.process_items.is_reviewed(reference, ProjectItemKind.WORKFLOW)
    ):
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "No Workflow version this project can name matches this reference.",
            details={"resource_kind": "workflow", "reference": str(reference)},
        )
    return project, reference
