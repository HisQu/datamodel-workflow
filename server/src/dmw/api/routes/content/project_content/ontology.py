"""The ontology of a model version, read for the ontology browser (FR-MODEL-1): its terms,
term search and one term's details, in the pinned closure's whole view (every module the
version sees, its own and its pinned libraries', D-08); and the reference vocabularies the
project binds, for the Workflow view's context map. Reading needs `read_project` in the
project.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.api.routes.content.project_content.ontology_bodies import (
    BoundVocabulariesBody,
    OntologyTermListingBody,
    TermDetailsBody,
    TermSearchResultBody,
    UpstreamPinBody,
    UpstreamVersionLineBody,
)
from dmw.api.routes.content.project_content.upstream_preview_bodies import (
    UpstreamPreviewBody,
    UpstreamVersionReadBody,
)
from dmw.content.public.process import OntologyTermKind
from dmw.content.public.services import ClosureView
from dmw.kernel.ids import ItemId, ProjectId

DEFAULT_SEARCH_RESULTS: Final = 20
ALL_TERM_KINDS: Final = frozenset(OntologyTermKind)

ontology_router = APIRouter(tags=["ontology"])

ModelVersion = Annotated[
    str | None, Query(description="Commit ID of the model version; the latest if none.")
]


@ontology_router.get(
    "/projects/{project_id}/content/ontology/terms",
    summary="Every term of the ontology modules a model version sees, with the modules read",
    responses=CONTENT_READ_RESPONSES,
)
async def list_ontology_terms(
    project_id: str,
    caller: Caller,
    version: ModelVersion = None,
    module: Annotated[
        list[str] | None, Query(description="Read only these ontology modules (item IDs).")
    ] = None,
) -> OntologyTermListingBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    listing = await caller.content.ontology.terms(
        model_version,
        term_kinds=ALL_TERM_KINDS,
        modules=[ItemId.parse(item_id) for item_id in module] if module else None,
        view=ClosureView.WHOLE,
    )
    pins = await caller.content.term_alignments.upstream_pins(model_version)
    modified = (
        frozenset()
        if pins is None
        else await caller.content.term_alignments.modified_upstream(model_version)
    )
    return OntologyTermListingBody.of(listing, pins, modified)


@ontology_router.post(
    "/projects/{project_id}/content/ontology/upstream-version",
    summary="The repository and branch, tag or commit a line names, as the import of the "
    "pinned modules reads it",
    description="Any usual form of a repository address or link (`version_references`), "
    "completed from the pins at the model version. `repository_reference_unreadable` names "
    "the part it can't read; `invalid_value` says what the pins leave open. A read: the line "
    "goes in the body, since a pasted address may hold a credential. With `preview`, also "
    "what importing it would do, a dry run (#289): the version is read as the import Run "
    "would, through the caller's own grants, and the change set it would propose is read as "
    "its review would read it, without proposing or storing anything; that needs "
    "`propose_change`, as starting the import does, and is refused as the import would be.",
    responses=CONTENT_READ_RESPONSES,
)
async def read_upstream_version(
    project_id: str,
    caller: Caller,
    body: UpstreamVersionLineBody,
    version: ModelVersion = None,
    *,
    preview: Annotated[
        bool, Query(description="Also say what importing it would do (a dry run).")
    ] = False,
) -> UpstreamVersionReadBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE if preview else Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    understood = await caller.content.upstream_imports.requested(model_version, body.named)
    read = UpstreamVersionReadBody.of(understood)
    if not preview:
        return read
    dry_run = await caller.content.upstream_previews.preview(
        project, model_version, body.named, person=caller.principal.user_id
    )
    return read.model_copy(update={"preview": UpstreamPreviewBody.of(dry_run)})


@ontology_router.get(
    "/projects/{project_id}/content/upstream-file",
    summary="The upstream file a pinned item was imported from, at a model version",
    description="The pin that names the item: repository, path, commit and a link to the "
    "original file. null for an item no pin names. The item is stored in DMW's canonical form "
    "(content.md D-9), so the page says where its original is.",
    responses=CONTENT_READ_RESPONSES,
)
async def read_upstream_file(
    project_id: str,
    caller: Caller,
    item: Annotated[str, Query(description="The item's ID.")],
    version: ModelVersion = None,
) -> UpstreamPinBody | None:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    item_id = str(ItemId.parse(item))
    pins = await caller.content.term_alignments.upstream_pins(model_version)
    pin = None if pins is None else pins.pin_of(item_id)
    if pin is None:
        return None
    modified = item_id in await caller.content.term_alignments.modified_upstream(model_version)
    return UpstreamPinBody.of(pin, modified=modified)


@ontology_router.get(
    "/projects/{project_id}/content/ontology/search",
    summary="Terms matching the query, best first, each with why it matched",
    responses=CONTENT_READ_RESPONSES,
)
async def search_ontology_terms(
    project_id: str,
    caller: Caller,
    query: Annotated[str, Query(min_length=1, max_length=500)],
    version: ModelVersion = None,
    limit: Annotated[int, Query(ge=1)] = DEFAULT_SEARCH_RESULTS,
) -> TermSearchResultBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    result = await caller.content.ontology.search_terms(
        model_version,
        query,
        term_kinds=None,
        triggers=await caller.content.term_alignments.trigger_properties(model_version),
        limit=limit,
        view=ClosureView.WHOLE,
    )
    return TermSearchResultBody.of(result)


@ontology_router.get(
    "/projects/{project_id}/content/ontology/term",
    summary="One term: labels and definitions as stored, children, restrictions, its "
    "Turtle, and the items that use it",
    responses=CONTENT_READ_RESPONSES,
)
async def read_ontology_term(
    project_id: str,
    caller: Caller,
    iri: Annotated[str, Query(min_length=1, max_length=2000)],
    version: ModelVersion = None,
) -> TermDetailsBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    details = await caller.content.ontology.term_details(
        await caller.model_version(project, version), iri, ClosureView.WHOLE
    )
    return TermDetailsBody.of(details)


@ontology_router.get(
    "/projects/{project_id}/content/reference-vocabularies",
    summary="The reference vocabularies the project binds by role, with their term counts",
    responses=CONTENT_READ_RESPONSES,
)
async def read_bound_vocabularies(
    project_id: str, caller: Caller, version: ModelVersion = None
) -> BoundVocabulariesBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    bound = await caller.content.reference_vocabularies.bound(
        await caller.model_version(project, version)
    )
    return BoundVocabulariesBody.of(bound)
