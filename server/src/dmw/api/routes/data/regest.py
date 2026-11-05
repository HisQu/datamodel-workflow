"""The shared regest's read projection, owned by D; no second evidence DTO path."""

from typing import Annotated

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.release_sources import ContentReleaseSources
from dmw.api.routes.content.dependencies import Caller as ContentCaller
from dmw.api.routes.content.dependencies import RequestLanguage
from dmw.api.routes.data.bodies import DataBody
from dmw.api.routes.data.dependencies import DATA_READ_RESPONSES, Caller
from dmw.content.public.process import (
    ABOX_VIEW_SCHEMA,
    AboxView,
    RoleItemSelector,
    artifact_content_as,
)
from dmw.content.public.project import (
    FewShotExampleVersion,
    ModelGraph,
    OxigraphRdfSyntax,
    canonical_graph,
)
from dmw.data import RegestView, project_regest, source_graph_quads
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.rdf import canonical_n_triples
from dmw.kernel.refs import CollectionVersionRef, ResultKey, VersionRef

regest_router = APIRouter(tags=["knowledge data"])
MAXIMUM_REGEST_TRIPLES = 100_000


class RegestResultBody(DataBody):
    source: str | None
    view: RegestView


class RegestDocumentBody(DataBody):
    views: list[RegestResultBody]


def bridged_profile(profile: AboxView, assertion_class: str) -> AboxView:
    """Provisional bridge until seed profiles declare roles and their D-7 migration lands.

    Explicit roles win. Only the configured assertion class is a statement; no parts.
    """
    if profile.roles is not None:
        return profile
    return AboxView.model_validate(
        {**profile.model_dump(), "roles": {"statement": [assertion_class]}}
    )


@regest_router.get(
    "/projects/{project_id}/knowledge-data/regest-view",
    summary="A document's recorded graphs with their pinned TBox and profile",
    responses=DATA_READ_RESPONSES,
)
async def read_regest(  # noqa: PLR0913, PLR0917 - the route, its query filters and language
    project_id: str,
    document: str,
    caller: Caller,
    content: ContentCaller,
    language: RequestLanguage,
    sources: Annotated[list[str] | None, Query(max_length=100)] = None,
) -> RegestDocumentBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    reference = VersionRef.parse(document)
    # A source document may belong to a different project: admit it before reading text.
    await content.require_readable_item(reference)
    knowledge = caller.knowledge
    records = (
        [
            await caller.extraction(ResultKey.parse(source), Action.READ_PROJECT)
            for source in sources
        ]
        if sources is not None
        else await knowledge.accepted_data.accepted_on_document(project, reference)
    )
    if any(record.facts.project_id != project_id for record in records):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No result belongs to this project.")
    source = await ContentReleaseSources(content.content).source_document(reference)
    source_quads = source_graph_quads(source, knowledge.iris)
    views: list[RegestResultBody] = []
    for record in records:
        instance = record.facts.instance_data
        if instance is None:
            continue
        version = CollectionVersionRef.parse(instance.model)
        # Resolve the exact recorded collection/commit through the project's admission.
        admitted = await content.model_version(project, str(version.commit))
        if admitted != version:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No data model version matches.")
        profile = await _profile(
            content, version, knowledge.extractions.statement_class(project_id)
        )
        ontology = await content.content.ontology.model_graph(version)
        abox = canonical_n_triples(
            [*source_quads, *knowledge.accepted_data.assertions_on_document(record, reference)]
        )
        views.append(
            RegestResultBody(
                source=str(record.facts.key),
                view=_project(abox, ontology, profile, language),
            )
        )
    if not views:
        # Source-only documents use the same graph adapter, without invented statements.
        empty = AboxView.model_validate(
            {"evidence": {"properties": ["http://www.w3.org/1999/02/22-rdf-syntax-ns#type"]}}
        )
        views.append(
            RegestResultBody(
                source=None,
                view=_project(
                    canonical_n_triples(source_quads),
                    ModelGraph((), frozenset(), {}),
                    empty,
                    language,
                ),
            )
        )
    return RegestDocumentBody(views=views)


@regest_router.get(
    "/projects/{project_id}/knowledge-data/regest-view/examples/{example}",
    summary="A pinned example's RDF paired with one exact data-model version",
    responses=DATA_READ_RESPONSES,
)
async def read_example_regest(  # noqa: PLR0913, PLR0917 - the route, its version and language
    project_id: str,
    example: str,
    version: str,
    caller: Caller,
    content: ContentCaller,
    language: RequestLanguage,
) -> RegestDocumentBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    reference = VersionRef.parse(example)
    await content.require_readable_item(reference)
    if not await content.content.project_libraries.may_reference(project, reference):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No example matches this reference.")
    item = await content.content.project_content.open_item(reference)
    if not isinstance(item, FewShotExampleVersion):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No example matches this reference.")
    model = await content.model_version(project, version)
    profile = await _profile(
        content, model, caller.knowledge.extractions.statement_class(project_id)
    )
    ontology = await content.content.ontology.model_graph(model)
    return RegestDocumentBody(
        views=[
            RegestResultBody(
                source=None,
                view=_project(item.content.output_turtle.encode(), ontology, profile, language),
            )
        ]
    )


async def _profile(
    content: ContentCaller, version: CollectionVersionRef, assertion_class: str
) -> AboxView:
    items = content.content.process_items
    try:
        reference = await items.item_reference(version, RoleItemSelector(role="abox_view"))
    except DmwError as error:
        if (
            error.code is not ErrorCode.RESOURCE_NOT_FOUND
            or error.details.get("resource_kind") != "role"
        ):
            raise
        profile = AboxView.model_validate({"evidence": {"classes": [assertion_class]}})
    else:
        profile = artifact_content_as(
            await items.open_artifact(reference), ABOX_VIEW_SCHEMA, AboxView
        )
    return bridged_profile(profile, assertion_class)


def _project(abox: bytes, tbox: ModelGraph, profile: AboxView, language: str | None) -> RegestView:
    syntax = OxigraphRdfSyntax()
    graph = syntax.parse_turtle(abox, maximum_triples=MAXIMUM_REGEST_TRIPLES)
    return project_regest(canonical_graph(graph.triples, syntax), tbox, profile, language or "en")
