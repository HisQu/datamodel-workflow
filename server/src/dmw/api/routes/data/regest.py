"""The shared regest's read projection, owned by D; no second evidence DTO path."""

from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.content_negotiation import RequestLanguage
from dmw.api.content_reads import ContentReads
from dmw.api.release_sources import ContentReleaseSources
from dmw.api.routes.data.bodies import DataBody
from dmw.api.routes.data.dependencies import DATA_READ_RESPONSES, Caller, ContentReader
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


@regest_router.get(
    "/projects/{project_id}/knowledge-data/regest-view",
    summary="A document's recorded graphs with their pinned TBox and profile",
    responses=DATA_READ_RESPONSES,
)
async def read_regest(  # noqa: PLR0913, PLR0917 - the route, its query filters and language
    project_id: str,
    document: str,
    caller: Caller,
    content: ContentReader,
    language: RequestLanguage,
    sources: Annotated[list[str] | None, Query(max_length=100)] = None,
) -> RegestDocumentBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    reference = VersionRef.parse(document)
    # A source document may belong to a different project: admit it before reading text.
    await content.readable_corpus(reference)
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
        assertion_class = knowledge.extractions.statement_class(project_id)
        profile = await _profile(content, version, assertion_class)
        ontology = await content.content.ontology.model_graph(version)
        abox = canonical_n_triples(
            [*source_quads, *knowledge.accepted_data.assertions_on_document(record, reference)]
        )
        views.append(
            RegestResultBody(
                source=str(record.facts.key),
                view=_project(abox, ontology, profile, language, assertion_class),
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
    content: ContentReader,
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
    assertion_class = caller.knowledge.extractions.statement_class(project_id)
    profile = await _profile(content, model, assertion_class)
    ontology = await content.content.ontology.model_graph(model)
    return RegestDocumentBody(
        views=[
            RegestResultBody(
                source=None,
                view=_project(
                    item.content.output_turtle.encode(),
                    ontology,
                    profile,
                    language,
                    assertion_class,
                ),
            )
        ]
    )


async def _profile(
    content: ContentReads, version: CollectionVersionRef, assertion_class: str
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
    return profile


def _project(
    abox: bytes,
    tbox: ModelGraph,
    profile: AboxView,
    language: str | None,
    assertion_class: str | None = None,
) -> RegestView:
    """Provisional bridge until profiles declare roles and their D-7 migration lands.

    Explicit roles win; fallback statements need the configured class and members, no parts.
    """
    inferred = profile.roles is None and assertion_class is not None
    if inferred:
        profile = AboxView.model_validate(
            {**profile.model_dump(), "roles": {"statement": [assertion_class]}}
        )
    syntax = OxigraphRdfSyntax()
    graph = syntax.parse_turtle(abox, maximum_triples=MAXIMUM_REGEST_TRIPLES)
    view = project_regest(canonical_graph(graph.triples, syntax), tbox, profile, language or "en")
    if inferred:
        # Shared assertion/fragment classes need members to distinguish statements.
        return replace(view, nodes=tuple(node for node in view.nodes if node.members))
    return view
