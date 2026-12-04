"""Version labels (ADR-0033, built provisionally, awaiting acceptance): what a change set
proposes, the labels of exact versions, a subject's labels, the content versions that
changed what a Workflow reads or the data model, and F33's update or derive. Reading needs
`read_project`; a reference must be the project's own or a pinned library's (`require_in_project`).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller, ContentCaller
from dmw.api.routes.content.versions.version_bodies import (
    LabelledReferenceBody,
    VersionLabelBody,
    VersionPlanBody,
    WorkflowEditChoiceBody,
)
from dmw.content.public.project import ItemLocation, ProjectItemKind
from dmw.content.public.versions import (
    BumpProposal,
    ChangeReason,
    VersionBump,
    workflow_edit_choice,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ItemId, ProjectId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

DEFAULT_PAGE_SIZE: Final = 50
MAXIMUM_REFERENCES: Final = 100
_CORPUS: Final = "corpus"
_CHANGE_SET: Final = "change_set"

_PROMPT_EDIT: Final = BumpProposal(VersionBump.MINOR, (ChangeReason.STEP_VERSIONS_CHANGED,))
"""Before a draft exists, an edit of a step in a run is a prompt or method change: minor,
"major if it changes what the step does" (plan I-7, as corrected)."""

versions_router = APIRouter(tags=["versions"])


@versions_router.get(
    "/content/change-sets/{change_set_id}/version-plan",
    summary="What the change set proposes for each version label it changes",
    responses=CONTENT_READ_RESPONSES,
)
async def read_version_plan(change_set_id: str, caller: Caller) -> VersionPlanBody:
    change_set, _ = await caller.readable_change_set(change_set_id)
    return VersionPlanBody.of(await caller.content.version_labels.plan(change_set))


@versions_router.get(
    "/projects/{project_id}/version-labels",
    summary="The version labels of exact versions: item versions and collection versions",
    responses=CONTENT_READ_RESPONSES,
)
async def read_version_labels(
    project_id: str,
    caller: Caller,
    item_version: Annotated[list[str], Query(max_length=MAXIMUM_REFERENCES)] = [],  # noqa: B006
    collection_version: Annotated[list[str], Query(max_length=MAXIMUM_REFERENCES)] = [],  # noqa: B006
) -> list[LabelledReferenceBody]:
    """Item versions are `<item id>@<blob>`; collection versions (the project content, a
    corpus) are `<collection id>@<commit>`. Each must be the project's or a pinned
    library's."""
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    references: list[VersionRef | CollectionVersionRef] = [
        *(VersionRef.parse(text) for text in item_version),
        *(CollectionVersionRef.parse(text) for text in collection_version),
    ]
    labels: list[LabelledReferenceBody] = []
    for reference in references:
        await caller.content.collection_versions.require_in_project(project, reference)
        label = await caller.content.version_labels.label_of(reference)
        body = None
        if label is not None:
            body = VersionLabelBody.of(label, await _collection_of(caller, reference))
        labels.append(LabelledReferenceBody(reference=str(reference), label=body))
    return labels


@versions_router.get(
    "/projects/{project_id}/version-labels/history",
    summary="A subject's labels, newest first: an item, the project content, or a corpus",
    responses=CONTENT_READ_RESPONSES,
)
async def read_label_history(
    project_id: str,
    caller: Caller,
    item: str | None = None,
    corpus: str | None = None,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> list[VersionLabelBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    if corpus is not None:
        collection_id = CollectionId.parse(corpus)
        record = await caller.content.corpora.corpus(collection_id)
        if record.project_id != project:
            raise _not_in_project(_CORPUS, corpus)
    else:
        own = await caller.content.project_content.project_content(project)
        collection_id = own.collection_id
    item_id = ItemId.parse(item) if item is not None else None
    labels = await caller.content.version_labels.history(collection_id, item_id, limit=limit)
    return [VersionLabelBody.of(label, collection_id) for label in labels]


@versions_router.get(
    "/projects/{project_id}/content-versions",
    summary="The project content's versions that changed something the Workflow reads",
    responses=CONTENT_READ_RESPONSES,
)
async def read_content_versions(
    project_id: str,
    caller: Caller,
    workflow: str,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> list[VersionLabelBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    workflow_reference = VersionRef.parse(workflow)
    await caller.content.collection_versions.require_in_project(project, workflow_reference)
    latest = await caller.content.project_content.latest_version(project)
    labels = await caller.content.version_labels.content_versions(
        latest, workflow_reference, limit=limit
    )
    return [VersionLabelBody.of(label, latest.collection_id) for label in labels]


@versions_router.get(
    "/projects/{project_id}/data-model-changes",
    summary="The project content's versions that changed its ontology modules or shapes",
    responses=CONTENT_READ_RESPONSES,
)
async def read_data_model_changes(
    project_id: str,
    caller: Caller,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_PAGE_SIZE,
) -> list[VersionLabelBody]:
    """The content versions a release may be checked against (K-12); the first always counts."""
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    own = await caller.content.project_content.project_content(project)
    labels = await caller.content.version_labels.data_model_changes(own.collection_id, limit=limit)
    return [VersionLabelBody.of(label, own.collection_id) for label in labels]


@versions_router.get(
    "/projects/{project_id}/workflow-edits",
    summary='"Update <Workflow> to 1.3.0" or "Save as a new Workflow derived from it" (F33)',
    responses=CONTENT_READ_RESPONSES,
)
async def read_workflow_edit_choice(
    project_id: str,
    caller: Caller,
    workflow: str,
    change_set: str | None = None,
) -> WorkflowEditChoiceBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    workflow_reference = VersionRef.parse(workflow)
    await caller.content.collection_versions.require_in_project(project, workflow_reference)
    versions = caller.content.version_labels
    proposal = _PROMPT_EDIT
    if change_set is not None:
        change_set_id, change_set_project = await caller.readable_change_set(change_set)
        if change_set_project != project:
            raise _not_in_project(_CHANGE_SET, change_set)
        plan = await versions.plan(change_set_id)
        planned = next(
            (item for item in plan.items if item.item_id == workflow_reference.item_id), None
        )
        if planned is not None and planned.proposal is not None:
            proposal = planned.proposal
    record = await caller.content.project_content.collection_of_item(workflow_reference.item_id)
    location = ItemLocation(kind=ProjectItemKind.WORKFLOW, item_id=workflow_reference.item_id)
    label = await versions.label_of(workflow_reference)
    newest = (await versions.index(record.collection_id)).current(workflow_reference.item_id)
    choice = workflow_edit_choice(
        label.version if label is not None else None,
        newest.version if newest is not None else None,
        proposal.bump,
        own=record.project_id == project,
        curates=bool(await caller.coverage_of(project, [location])),
    )
    return WorkflowEditChoiceBody.of(workflow_reference, choice, proposal)


async def _collection_of(
    caller: ContentCaller, reference: VersionRef | CollectionVersionRef
) -> CollectionId:
    if isinstance(reference, CollectionVersionRef):
        return reference.collection_id
    record = await caller.content.project_content.collection_of_item(reference.item_id)
    return record.collection_id


def _not_in_project(kind: str, identifier: str) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "Nothing in this project has this ID.",
        details={"resource_kind": kind, "id": identifier},
    )
