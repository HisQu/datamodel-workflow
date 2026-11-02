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
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Query, Request
from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.dmw_library import installed_dmw_library
from dmw.api.resources import resources_of
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    Caller,
    RequestLanguage,
)
from dmw.api.routes.content.project_content.declaration_bodies import (
    AskedInputBody,
    Body,
    DeclaredInputBody,
    DeclaredOutputBody,
    DeclaredWorkflowInputBody,
    DisabledReasonBody,
    StepPlanBody,
    TypeLineageBody,
)
from dmw.content.public.process import (
    DMWP,
    GivenType,
    PreparedInput,
    StepKind,
    Translation,
    TypeRef,
    ValueSource,
    WiringFacts,
    WorkflowPurpose,
    titled_form_schema,
    translated,
    translated_label,
    translated_name,
)
from dmw.content.public.project import ProjectItemKind
from dmw.content.public.services import (
    Preparation,
    PreparedWorkflow,
    PrepareIntent,
    StepListing,
    WorkflowListing,
    WorkflowListingEntry,
    search_texts,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef

process_contracts_router = APIRouter(tags=["project content"])

VersionQuery = Annotated[str | None, Query(description="Commit ID of the model version.")]
TextQuery = Annotated[str | None, Query(description="Text in the name or description.")]


class StepListingEntryBody(Body):
    reference: str
    name: str
    description: str
    step_kind: StepKind
    library: str | None = Field(
        description="The library project the step comes from; `null` for the project's own."
    )
    inputs: list[DeclaredInputBody]
    outputs: list[DeclaredOutputBody]
    search_text: str = Field(
        description="Its name and description in every language, and its input labels (P-21)."
    )


class StepListingBody(Body):
    version: str
    steps: list[StepListingEntryBody]

    @classmethod
    def of(cls, listing: StepListing, language: str | None = None) -> Self:
        return cls(
            version=str(listing.version),
            steps=[
                StepListingEntryBody(
                    reference=str(entry.reference),
                    name=translated_name(entry.name, entry.definition.translations, language),
                    description=translated(
                        entry.name, entry.description, entry.definition.translations, language
                    )[1],
                    step_kind=entry.definition.kind,
                    library=None if entry.library is None else str(entry.library),
                    inputs=[
                        DeclaredInputBody.of(item).model_copy(
                            update={
                                "label": translated_label(
                                    item.name, item.label, entry.definition.translations, language
                                )
                            }
                        )
                        for item in entry.declarations.inputs
                    ],
                    outputs=[DeclaredOutputBody.of(item) for item in entry.declarations.outputs],
                    search_text="\n".join(search_texts(entry)),
                )
                for entry in listing.steps
            ],
        )


class ParentWorkflowBody(Body):
    reference: str
    name: str


class GeneralItemBody(Body):
    reference: str = Field(description="The exact version of the more general item.")
    name: str | None = Field(
        description="Its name at that version; none where the pin does not resolve."
    )


class WorkflowListingEntryBody(Body):
    reference: str
    name: str
    description: str
    step_count: int = Field(
        description="The steps a run takes, those of its sub-workflows included, as a start's "
        "plan lists them."
    )
    library: str | None = Field(
        default=None,
        description="The library project the Workflow comes from; `null` for the project's own.",
    )
    from_basis: bool = Field(
        default=False,
        description="It comes from the DMW library the server installs, the DMW basis every "
        "project inherits (F63, F97); otherwise it is the project's, its own or a library's it "
        "pins.",
    )
    part_of: list[ParentWorkflowBody] = Field(
        default_factory=list,
        description="The listed Workflows with a step that runs this one: it is a part of them "
        "(F97).",
    )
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
        "name or ID: `edit_item`, `keep_memory`, `review_memories`, `draft_questions`, "
        "`accept_results` or `present_documents` (ADR-0031 D3, built provisionally); none for "
        "every other Workflow.",
    )
    kind_class: str = Field(
        description="The IRI of its most specific DMW class: `dmwp:Workflow`, or the class of "
        "its purpose (`dmwp:EditItemWorkflow` …). The process terms name it (processes.md P-19)."
    )
    kind_of: GeneralItemBody | None = Field(
        default=None,
        description="The more general Workflow it is a more specific kind of (`kind_of`, "
        "processes.md P-19); none for none.",
    )
    search_text: str = Field(
        description="What a list's search finds it by: its name and description in every "
        "language it has and its inputs' labels, one per line (processes.md P-21)."
    )
    theme: str | None = Field(
        default=None,
        description="What it is for: the IRI of the work area it serves (a `dmwp:WorkArea`), "
        "by which Workflow lists group it (processes.md P-20); none for none.",
    )
    abstract: bool = Field(
        default=False,
        description="It leaves a required step abstract, which a Workflow nesting it binds: it "
        "never starts a run, so no entry point offers it; a list shows it under the Workflows "
        "that use it (`part_of`; ADR-0043 D1, built provisionally).",
    )

    @classmethod
    def of(cls, entry: WorkflowListingEntry, basis: ProjectId | None, language: str | None) -> Self:
        """`language`: the name and description in it where the Workflow has them (P-21)."""
        name, description, _, _, _ = translated(
            entry.name, entry.description, dict(entry.translations), language
        )
        return cls(
            reference=str(entry.reference),
            name=name,
            description=description,
            step_count=entry.step_count,
            library=None if entry.library is None else str(entry.library),
            from_basis=basis is not None and entry.library == basis,
            part_of=[
                ParentWorkflowBody(
                    reference=str(parent.reference),
                    name=translated_name(parent.name, parent.translations, language),
                )
                for parent in entry.part_of
            ],
            reads_source_version=entry.reads_source_version,
            runs_in_project=entry.runs_in_project,
            inputs=[
                DeclaredWorkflowInputBody.of_workflow(item).model_copy(
                    update={
                        "label": translated_label(
                            item.name, item.label, dict(entry.translations), language
                        )
                    }
                )
                for item in entry.declarations.inputs
            ],
            outputs=[DeclaredOutputBody.of(item) for item in entry.declarations.outputs],
            purpose=entry.purpose,
            kind_class=entry.kind_class,
            kind_of=(
                None
                if entry.kind_of is None
                else GeneralItemBody(
                    reference=str(entry.kind_of.reference),
                    name=(
                        None
                        if entry.kind_of.name is None
                        else translated_name(
                            entry.kind_of.name, entry.kind_of.translations, language
                        )
                    ),
                )
            ),
            theme=entry.theme,
            abstract=entry.abstract,
            search_text="\n".join(search_texts(entry)),
        )


class WorkflowListingBody(Body):
    version: str
    workflows: list[WorkflowListingEntryBody]

    @classmethod
    def of(cls, listing: WorkflowListing, basis: ProjectId | None, language: str | None) -> Self:
        """`basis`: the installed DMW library's project, `None` while it loads."""
        return cls(
            version=str(listing.version),
            workflows=[
                WorkflowListingEntryBody.of(entry, basis, language) for entry in listing.workflows
            ],
        )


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
    ) -> Self:
        """`translations`: the Workflow's, whose input this is; its label in `language`."""
        declaration = prepared.declaration
        fields = DeclaredWorkflowInputBody.of_workflow(declaration).model_dump()
        label = translated_label(declaration.name, declaration.label, translations, language)
        return cls(
            **{**fields, "default": prepared.default, "label": label},
            value_source=prepared.source,
            value=prepared.value,
            lineages=[TypeLineageBody.of(lineage) for lineage in prepared.lineages],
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
            PreparedInputBody.of_prepared(item, translations, language)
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
async def list_workflows(  # noqa: PLR0913, PLR0917 - the route and its query filters
    project_id: str,
    caller: Caller,
    request: Request,
    language: RequestLanguage,
    version: VersionQuery = None,
    query: TextQuery = None,
) -> WorkflowListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.process_contracts.list_workflows(
        model_version, text_filter=query
    )
    basis = installed_dmw_library(resources_of(request))
    return WorkflowListingBody.of(listing, basis, language)


@process_contracts_router.get(
    "/projects/{project_id}/content/steps",
    summary="The steps a project can use at a model version (the latest if none is named), "
    "its libraries' included, with their inputs and outputs",
    responses=CONTENT_READ_RESPONSES,
)
async def list_steps(
    project_id: str,
    caller: Caller,
    language: RequestLanguage,
    version: VersionQuery = None,
    query: TextQuery = None,
) -> StepListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.process_contracts.list_steps(model_version, text_filter=query)
    return StepListingBody.of(listing, language)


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
    model_version = await caller.model_version(project, version)
    plans = await caller.content.process_contracts.step_plans(
        model_version, reference, WiringFacts()
    )
    return WorkflowStepPlansBody(
        version=str(model_version), steps=[StepPlanBody.of(plan, language) for plan in plans]
    )
