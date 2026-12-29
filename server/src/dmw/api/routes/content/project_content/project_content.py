"""A project's content: its model versions, its items at exact versions, and an item's
usage (its versions with who or what made each, and what reads it) and what taking over the
versions around it would move. Reading needs
`read_project` in the project; opening the content needs `propose_change`, as starting a
Thread does.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Sequence
from typing import Annotated, Final

from fastapi import APIRouter, Query, Request, Response
from pydantic import ValidationError

from dmw.accounts import Action
from dmw.api.resources import application_resources
from dmw.api.routes.content.bodies import CollectionVersionBody
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
    RequestLanguage,
)
from dmw.api.routes.content.project_content.declaration_bodies import ShowViewBody
from dmw.api.routes.content.project_content.document_annotation_bodies import (
    DocumentAnnotationSetBody,
    DocumentAnnotationSetListBody,
    DocumentQuestionBody,
    DocumentQuestionListBody,
)
from dmw.api.routes.content.project_content.item_move_bodies import ItemTakeOverBody
from dmw.api.routes.content.project_content.item_usage_bodies import ItemUsageBody
from dmw.api.routes.content.project_content.project_bodies import (
    ItemHomeBody,
    ItemMadeByBody,
    ItemProjectsBody,
    ItemVersionBody,
    ProjectContentBody,
    ProjectItemListingBody,
    StepPortsBody,
)
from dmw.api.run_reading import made_under
from dmw.content.public.presentations import item_viewer
from dmw.content.public.process import RoleItemSelector, StepContent
from dmw.content.public.project import ProcessItemVersion, ProjectItemKind
from dmw.content.public.versioning import ChangeSetRecord
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.public.change_set_origins import producing_entry

DEFAULT_PAGE_SIZE: Final = 50
ITEM_FILE_MEDIA_TYPE: Final = "application/octet-stream"

project_content_router = APIRouter(tags=["project content"])

PageOffset = Annotated[int, Query(ge=0)]
PageSize = Annotated[int, Query(ge=1, description="At most content.maximum_listed_items.")]


@project_content_router.get(
    "/projects/{project_id}/content",
    summary="The project's content and its latest model version",
    responses=CONTENT_READ_RESPONSES,
)
async def read_project_content(project_id: str, caller: Caller) -> ProjectContentBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    service = caller.content.project_content
    record = await service.project_content(project)
    return ProjectContentBody.of(record, await service.latest_version(project))


@project_content_router.post(
    "/projects/{project_id}/content",
    summary="Open the project's content: its first model version, empty, if it has none yet",
    responses=CONTENT_WRITE_RESPONSES,
)
async def open_project_content(project_id: str, caller: Caller) -> ProjectContentBody:
    """A free Thread binds a model version (threads.md T-3), and a new project has none
    until its first change set. Repeating it returns the content as it is."""
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE, project)
    service = caller.content.project_content
    record = await service.open_project_content(project, caller.principal.user_id)
    return ProjectContentBody.of(record, await service.latest_version(project))


@project_content_router.get(
    "/projects/{project_id}/content/versions",
    summary="The project's model versions, newest first; none before its content is opened",
    responses=CONTENT_READ_RESPONSES,
)
async def list_model_versions(
    project_id: str,
    caller: Caller,
    limit: PageSize = DEFAULT_PAGE_SIZE,
    version: Annotated[
        str | None, Query(description="One exact model commit, outside pagination.")
    ] = None,
) -> list[CollectionVersionBody]:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    record = await caller.content.project_content.find_project_content(project)
    if record is None:
        return []
    if version is not None:
        exact = await caller.content.collection_versions.resolve_version(
            record.collection_id, GitObjectId.parse(version)
        )
        return [CollectionVersionBody.of(exact)]
    versions = await caller.content.collection_versions.list_versions(
        record.collection_id, limit=limit
    )
    return [CollectionVersionBody.of(version) for version in versions]


@project_content_router.get(
    "/projects/{project_id}/content/items",
    summary="One page of the items in a model version (the latest if none is named)",
    responses=CONTENT_READ_RESPONSES,
)
async def list_items(  # noqa: PLR0913, PLR0917 - the route, its page and language
    project_id: str,
    caller: Caller,
    language: RequestLanguage,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
    offset: PageOffset = 0,
    limit: PageSize = DEFAULT_PAGE_SIZE,
) -> ProjectItemListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.project_content.list_items(
        model_version, offset=offset, limit=limit, language=language
    )
    return ProjectItemListingBody.of(listing)


@project_content_router.get(
    "/content/items/{reference}",
    summary="The exact item version a reference names",
    responses=CONTENT_READ_RESPONSES,
)
async def open_item(
    reference: str, caller: Caller, request: Request, language: RequestLanguage
) -> ItemVersionBody:
    version_reference = VersionRef.parse(reference)
    await caller.require_readable_item(version_reference)
    return await _item_version_body(version_reference, caller, request, language)


@project_content_router.get(
    "/content/items/{reference}/projects",
    summary="The projects in which the caller may see an exact item version",
    description="Its own project, if the caller may read it, then each project they may read "
    "whose `main` pins it (JD-2), so a page of the item opens in one of them (Q-37). A project "
    "they can't read never appears; `own_project_id` names the first only where it holds the "
    "item. Refused and not found exactly as the item itself is.",
    responses=CONTENT_READ_RESPONSES,
)
async def item_projects(reference: str, caller: Caller) -> ItemProjectsBody:
    version_reference = VersionRef.parse(reference)
    # The item's own read first, in its order: refused, or not found, before other projects.
    await caller.require_readable_item(version_reference)
    await caller.content.project_content.open_item(version_reference)
    showing = await caller.projects_showing_item(version_reference)
    return ItemProjectsBody(
        project_ids=[str(project) for project in showing.projects],
        own_project_id=None if showing.holder is None else str(showing.holder),
    )


@project_content_router.get(
    "/content/items/{reference}/presentation",
    summary="The viewer an exact item version's page shows it in",
    description="Module B decides by the version's class and ADR-0032 D8's rule (`show`, "
    "#287); the web app renders the viewer it is named. DMW's own rows decide for every "
    "project. Refused and not found exactly as the item itself is.",
    responses=CONTENT_READ_RESPONSES,
)
async def item_presentation(reference: str, caller: Caller) -> ShowViewBody:
    version_reference = VersionRef.parse(reference)
    await caller.require_readable_item(version_reference)
    item = await caller.content.project_content.open_item(version_reference)
    content = item.content if isinstance(item, ProcessItemVersion) else None
    return ShowViewBody.resolved(item_viewer(item.kind, content))


@project_content_router.get(
    "/content/items/{reference}/file",
    summary="The exact stored file of an item version, byte for byte",
    description="Its Git blob ID is the version the reference names, so pins to it resolve "
    "wherever the file is loaded again, for example from a seed (`dmw-seed-export`).",
    responses={
        **CONTENT_READ_RESPONSES,
        200: {"content": {ITEM_FILE_MEDIA_TYPE: {"schema": {"type": "string"}}}},
    },
    response_class=Response,
)
async def read_item_file(reference: str, caller: Caller) -> Response:
    version_reference = VersionRef.parse(reference)
    service = caller.content.project_content
    await caller.require_readable_item(version_reference)
    content = await service.item_file(version_reference)
    return Response(content=content, media_type=ITEM_FILE_MEDIA_TYPE)


@project_content_router.get(
    "/projects/{project_id}/content/items/by-id/{item_id}",
    summary="An item of any kind at a model version (the latest if none is named), by ID",
    responses=CONTENT_READ_RESPONSES,
)
async def open_item_by_id(  # noqa: PLR0913, PLR0917 - the route, its version and language
    project_id: str,
    item_id: str,
    caller: Caller,
    request: Request,
    language: RequestLanguage,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
) -> ItemVersionBody:
    """Resolves a floating `ItemSelector` (`{item: <id>}`) the way a Thread would."""
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    reference = await caller.content.process_items.find_item(model_version, ItemId.parse(item_id))
    return await _item_version_body(reference, caller, request, language)


@project_content_router.get(
    "/projects/{project_id}/content/roles/{role}",
    summary="The item the project binds to a role at a model version (the latest if none is "
    "named); a role it doesn't bind is not found",
    responses=CONTENT_READ_RESPONSES,
)
async def open_role_item(  # noqa: PLR0913, PLR0917 - the route, its version and language
    project_id: str,
    role: str,
    caller: Caller,
    request: Request,
    language: RequestLanguage,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
) -> ItemVersionBody:
    """Resolves a role selector (`{role: <name>}`) through the project's bindings the way a
    Thread would (PG-5), for a screen that reads what a project binds, such as its view
    profile (abox-view.md AB-5)."""
    try:
        selector = RoleItemSelector(role=role)
    except ValidationError as refused:
        message = "A role is a key name: lowercase letters, digits and underscores."
        raise DmwError(ErrorCode.INVALID_VALUE, message, details={"role": role}) from refused
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    reference = await caller.content.process_items.item_reference(model_version, selector)
    return await _item_version_body(reference, caller, request, language)


@project_content_router.get(
    "/projects/{project_id}/content/items/by-id/{item_id}/usage",
    summary="An item's versions with who or what made each, and the steps, skills and "
    "Workflows that read it at a model version (the latest if none is named)",
    responses=CONTENT_READ_RESPONSES,
)
async def read_item_usage(
    project_id: str,
    item_id: str,
    caller: Caller,
    request: Request,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
) -> ItemUsageBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    report = await caller.content.item_usage.item_usage(model_version, ItemId.parse(item_id))
    collection = await caller.content.project_content.collection_of_item(report.reference.item_id)
    brought = [(origin.reference, origin.change_set) for origin in report.versions]
    made_by = await _made_by(brought, report.kind, collection.project_id, caller, request)
    return ItemUsageBody.of(report, made_by)


@project_content_router.get(
    "/projects/{project_id}/content/items/by-id/{item_id}/take-over",
    summary="What taking over the versions around an item would move at a model version (the "
    "latest if none is named): its own pins to older versions, and every pin to an older "
    "version of it; a Run of the project's take-over Workflow proposes them",
    responses=CONTENT_READ_RESPONSES,
)
async def read_item_take_over(
    project_id: str,
    item_id: str,
    caller: Caller,
    version: Annotated[str | None, Query(description="Commit ID of the model version.")] = None,
) -> ItemTakeOverBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    taken = await caller.content.item_usage.take_over(model_version, ItemId.parse(item_id))
    return ItemTakeOverBody.of(taken)


@project_content_router.get(
    "/projects/{project_id}/content/documents/{document_id}/annotation-sets",
    summary="The content annotation sets on any version of one document: merged on main, "
    "then proposed in open change sets",
    responses=CONTENT_READ_RESPONSES,
)
async def list_document_annotation_sets(
    project_id: str, document_id: str, caller: Caller
) -> DocumentAnnotationSetListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    found = await caller.content.document_annotations.of_document(
        project, ItemId.parse(document_id)
    )
    return DocumentAnnotationSetListBody(
        items=[DocumentAnnotationSetBody.of(annotation_set) for annotation_set in found]
    )


@project_content_router.get(
    "/projects/{project_id}/content/documents/{document_id}/questions",
    summary="The competency questions on `main` whose test-data example comes from any version "
    "of one document",
    responses=CONTENT_READ_RESPONSES,
)
async def list_document_questions(
    project_id: str, document_id: str, caller: Caller
) -> DocumentQuestionListBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    found = await caller.content.document_questions.of_document(project, ItemId.parse(document_id))
    return DocumentQuestionListBody(items=[DocumentQuestionBody.of(question) for question in found])


async def _item_version_body(
    reference: VersionRef, caller: Caller, request: Request, language: str | None
) -> ItemVersionBody:
    item_version = await caller.content.project_content.open_item(reference)
    collection = await caller.content.project_content.collection_of_item(reference.item_id)
    holder = collection.project_id
    body = ItemVersionBody.of(item_version, language).model_copy(
        update={"home": await _item_home(holder, caller)}
    )
    if isinstance(item_version, ProcessItemVersion) and isinstance(
        item_version.content, StepContent
    ):
        step = item_version.content
        try:
            parts = await caller.content.process_items.output_parts(step.definition)
        except DmwError:  # its tool's version no longer reads: the step does, its parts unknown
            parts = None
        return body.model_copy(update={"ports": StepPortsBody.of(step, parts)})
    if body.kind is not ProjectItemKind.ARTIFACT:
        return body
    merged = await caller.content.process_items.merged_change_set_of(reference)
    (made_by,) = await _made_by([(reference, merged)], body.kind, holder, caller, request)
    return body.model_copy(update={"made_by": made_by})


async def _item_home(holder: ProjectId, caller: Caller) -> ItemHomeBody:
    """The project holding the item (F63): its name is shown to whoever may read the item,
    a pinned library's to a member of the project pinning it."""
    names = await caller.accounts.projects.names([holder])
    basis = await caller.accounts.installation.dmw_project()
    return ItemHomeBody(
        project_id=str(holder), project_name=names.get(holder), basis=holder == basis
    )


async def _made_by(
    brought: Sequence[tuple[VersionRef, ChangeSetRecord | None]],
    kind: ProjectItemKind,
    holder: ProjectId,
    caller: Caller,
    request: Request,
) -> list[ItemMadeByBody | None]:
    """Per item version of project `holder`, with the merged change set that brought it: that
    change set, the entries its origin names, and the Workflow that certainly made the version
    (P-13), if the caller reads its Run. `None` for a version no change set brought."""
    merged = {reference: record for reference, record in brought if record is not None}
    makers = {item: entry for item in merged if (entry := producing_entry(merged[item], kind))}
    first = await caller.content.item_usage.first_written(
        kind, {item: merged[item] for item in makers}
    )
    threads, origins = application_resources(request).threads, {makers[item] for item in first}
    followed = await made_under(caller.accounts, threads, caller.principal, holder, origins)
    workflows = {item: followed.get(makers[item]) for item in first}
    return [
        None if record is None else ItemMadeByBody.of(record, workflows.get(reference))
        for reference, record in brought
    ]
