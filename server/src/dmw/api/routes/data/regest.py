"""The shared regest's read projection, owned by D; no second evidence DTO path."""

from typing import Annotated, Literal

from fastapi import APIRouter, Body
from pydantic import Field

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
from dmw.content.public.project import OxigraphRdfSyntax, canonical_graph
from dmw.data import RegestView, project_regest, project_regest_turtle, source_graph_quads
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.rdf import canonical_n_triples
from dmw.kernel.refs import CollectionVersionRef, ResultKey, VersionRef

regest_router = APIRouter(tags=["knowledge data"])
MAXIMUM_REGEST_TRIPLES = 100_000


class RecordedRegestInput(DataBody):
    kind: Literal["recorded"]
    document: str
    sources: list[str] | None = Field(default=None, max_length=100)
    """None selects the accepted heads on this exact document version."""


class TurtleRegestInput(DataBody):
    kind: Literal["turtle"]
    abox: str = Field(max_length=8_000_000)
    tbox: str = Field(max_length=8_000_000)
    profile: AboxView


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


@regest_router.post(
    "/projects/{project_id}/knowledge-data/regest-view",
    summary="A regest from paired RDF, or recorded graphs with their pinned TBox and profile",
    responses=DATA_READ_RESPONSES,
)
async def read_regest(
    project_id: str,
    body: Annotated[RecordedRegestInput | TurtleRegestInput, Body(discriminator="kind")],
    caller: Caller,
    content: ContentCaller,
    language: RequestLanguage,
) -> RegestDocumentBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    if isinstance(body, TurtleRegestInput):
        return RegestDocumentBody(
            views=[
                RegestResultBody(
                    source=None,
                    view=project_regest_turtle(
                        body.abox.encode(),
                        body.tbox.encode(),
                        body.profile,
                        language or "en",
                        maximum_triples=MAXIMUM_REGEST_TRIPLES,
                    ),
                )
            ]
        )
    document = VersionRef.parse(body.document)
    # A source document may belong to a different project: admit it before reading text.
    await content.require_readable_item(document)
    knowledge = caller.knowledge
    records = (
        [
            await caller.extraction(ResultKey.parse(source), Action.READ_PROJECT)
            for source in body.sources
        ]
        if body.sources is not None
        else await knowledge.accepted_data.accepted_on_document(project, document)
    )
    if any(record.facts.project_id != project_id for record in records):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No result belongs to this project.")
    source = await ContentReleaseSources(content.content).source_document(document)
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
        items = content.content.process_items
        try:
            reference = await items.item_reference(version, RoleItemSelector(role="abox_view"))
        except DmwError as error:
            if (
                error.code is not ErrorCode.RESOURCE_NOT_FOUND
                or error.details.get("resource_kind") != "role"
            ):
                raise
            profile = AboxView.model_validate(
                {"evidence": {"classes": [knowledge.extractions.statement_class(project_id)]}}
            )
        else:
            profile = artifact_content_as(
                await items.open_artifact(reference), ABOX_VIEW_SCHEMA, AboxView
            )
        profile = bridged_profile(profile, knowledge.extractions.statement_class(project_id))
        ontology = await content.content.ontology.model_graph(version)
        syntax = OxigraphRdfSyntax()
        abox = syntax.parse_turtle(
            canonical_n_triples(
                [*source_quads, *knowledge.accepted_data.assertions_on_document(record, document)]
            ),
            maximum_triples=MAXIMUM_REGEST_TRIPLES,
        )
        views.append(
            RegestResultBody(
                source=str(record.facts.key),
                view=project_regest(
                    canonical_graph(abox.triples, syntax), ontology, profile, language or "en"
                ),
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
                view=project_regest_turtle(
                    canonical_n_triples(source_quads),
                    b"",
                    empty,
                    language or "en",
                    maximum_triples=MAXIMUM_REGEST_TRIPLES,
                ),
            )
        )
    return RegestDocumentBody(views=views)
