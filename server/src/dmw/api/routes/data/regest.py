"""The regest view's one route (M4): module D's one projection, for recorded results and a
Run's draft output alike, for a vita assembled from its parts, and for a worked example. The
body is a pure function of what it names, so it carries a strong ETag; mutable facts (curation
state) stay with their records."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from dmw.accounts import Action
from dmw.api.content_negotiation import RequestLanguage
from dmw.api.content_reads import ContentReads
from dmw.api.etag_responses import json_with_etag
from dmw.api.regest_view_body import MAXIMUM_REGEST_TRIPLES, RegestViewBody
from dmw.api.release_sources import ContentReleaseSources
from dmw.api.routes.data.dependencies import (
    DATA_READ_RESPONSES,
    Caller,
    ContentReader,
    DataCaller,
)
from dmw.content.public.process import (
    ABOX_VIEW_SCHEMA,
    AboxView,
    RoleItemSelector,
    artifact_content_as,
)
from dmw.content.public.project import (
    CanonicalGraph,
    FewShotExampleVersion,
    ModelGraph,
    OxigraphRdfSyntax,
    canonical_graph,
)
from dmw.content.public.services import ClosureView
from dmw.data import (
    ExtractionRecord,
    InstanceDataFacts,
    RegestResultGraph,
    RegestView,
    numbered_statements,
    project_regest,
    project_regest_turtle,
    regest_sources,
    source_graph_quads,
    source_segment_paths,
)
from dmw.kernel.checks import DerivedGraph
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.rdf import Quad, canonical_n_triples
from dmw.kernel.refs import CollectionVersionRef, ResultKey, VersionRef

regest_router = APIRouter(tags=["knowledge data"])


@dataclass(frozen=True, slots=True)
class _Data:
    """A source's statements: recorded as a result, or a Run's draft output."""

    source: ResultKey
    revision: str
    """The immutable name of these statements (`RegestResult.revision`)."""
    project_id: str
    instance: InstanceDataFacts
    quads: list[Quad]


@regest_router.get(
    "/projects/{project_id}/knowledge-data/regest-view",
    summary="A document's statements as the regest view reads them, recorded or a Run's draft",
    response_model=RegestViewBody,
    responses=DATA_READ_RESPONSES,
)
async def read_regest(  # noqa: PLR0913, PLR0917 - the route, its document, sources and language
    project_id: str,
    document: str,
    request: Request,
    caller: Caller,
    content: ContentReader,
    language: RequestLanguage,
    *,
    sources: Annotated[
        list[str] | None,
        Query(
            max_length=100,
            description="Result keys, or `<thread>#<entry>` of a Run's draft output; without, "
            "the results accepted on the document.",
        ),
    ] = None,
    assembled: Annotated[
        bool,
        Query(
            description="Read `sources`, in plan order, as the parts of the vita `document` "
            "and serve them as one result, merged by the assembly rule (W-14).",
        ),
    ] = False,
) -> Response:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    reference = VersionRef.parse(document)
    # A source document may belong to a different project: admit it before reading text.
    await content.readable_corpus(reference)
    knowledge = caller.knowledge
    source = await ContentReleaseSources(content.content).source_document(reference)
    source_quads = source_graph_quads(source, knowledge.iris)
    # Each part names the segment it is, so the reader opens and starts work on it (#104).
    paths = source_segment_paths(source, knowledge.iris)
    parts = tuple(
        replace(text, segment_path=paths.get(text.key))
        for text in regest_sources(_graph(canonical_n_triples(source_quads)))
    )
    if assembled and not sources:
        # Without its parts, a vita would read whatever happens to be accepted on it.
        raise DmwError(ErrorCode.REQUEST_VALIDATION_FAILED, "An assembled vita names its parts.")
    if sources is None:
        records = await knowledge.accepted_data.accepted_on_document(project, reference)
        data = [_recorded(record, reference, caller) for record in records]
    else:
        data = [await _data(ResultKey.parse(key), reference, caller) for key in sources]
    if any(item.project_id != project_id for item in data):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No result belongs to this project.")
    if assembled:
        data = [_assembled(data, reference, caller)]
    assertion_class = knowledge.extractions.statement_class(project_id)
    models: dict[str, tuple[ModelGraph, str | None, AboxView]] = {}
    for model in dict.fromkeys(item.instance.model for item in data):
        models[model] = await _model(content, project, model, assertion_class)
    graphs: list[RegestResultGraph] = []
    for item, derived in zip(data, await _derived(content, data), strict=True):
        model = item.instance.model
        _, view, profile = models[model]
        graph = _graph(canonical_n_triples([*source_quads, *item.quads]))
        statements = numbered_statements(graph, knowledge.iris, item.source, item.instance)
        notes = profile.name_notes or ()
        graphs.append(
            RegestResultGraph(
                str(item.source),
                item.revision,
                model,
                view,
                graph,
                statements,
                notes,
                derived=_graph(derived.n_triples) if derived.n_triples else None,
                derived_problem=derived.problem,
            )
        )
    tboxes = {model: graph for model, (graph, _, _) in models.items()}
    return _body(request, project_regest(reference, parts, graphs, tboxes, language or "en"))


def _recorded(record: ExtractionRecord, document: VersionRef, caller: DataCaller) -> _Data:
    instance = record.facts.instance_data
    if instance is None:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "This result holds no instance data.")
    return _Data(
        record.facts.key,
        str(record.facts.key),
        record.facts.project_id,
        instance,
        caller.knowledge.accepted_data.assertions_on_document(record, document),
    )


def _assembled(parts: list[_Data], vita: VersionRef, caller: DataCaller) -> _Data:
    """The parts of `vita` as the one result its assembly makes (W-14), as D writes it
    (`vita_on_document`): a statement shared by parts shows once, numbered as the assembly's
    membership counts."""
    if len({part.instance.model for part in parts}) > 1:
        raise DmwError(ErrorCode.REQUEST_VALIDATION_FAILED, "A vita's parts share one data model.")
    first = parts[0]
    instance, quads = caller.knowledge.accepted_data.vita_on_document(
        first.project_id, [(part.source, part.instance) for part in parts], vita
    )
    revision = "assembled:" + ",".join(part.revision for part in parts)
    return _Data(first.source, revision, first.project_id, instance, quads)


async def _data(source: ResultKey, document: VersionRef, caller: DataCaller) -> _Data:
    """A recorded result in any curation state; else, for an entry, the draft output it
    holds, read through C and written as recording it would be."""
    try:
        record = await caller.extraction(source, Action.READ_PROJECT)
    except DmwError as error:
        if source.revision or error.code is not ErrorCode.RESOURCE_NOT_FOUND:
            raise
    else:
        return _recorded(record, document, caller)
    thread = await caller.threads.reads.record(source.thread_id)
    if not await caller.may(Action.READ_PROJECT, thread.project_id):
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No Run entry has this reference.")
    instance = await caller.threads.knowledge.handoff.instance_data_at(
        source.thread_id, source.entry_number
    )
    project = str(thread.project_id)
    quads = caller.knowledge.accepted_data.draft_on_document(project, source, instance, document)
    return _Data(source, str(source), project, instance, quads)


async def _derived(content: ContentReads, data: Sequence[_Data]) -> list[DerivedGraph]:
    """What the rules derive from each result alone, in `data`'s order (checks.md DR-2),
    each data-model version read once for all its results."""
    positions: dict[str, list[int]] = {}
    for position, item in enumerate(data):
        positions.setdefault(item.instance.model, []).append(position)
    found: dict[int, DerivedGraph] = {}
    for model, members in positions.items():
        derived = await content.content.instance_data.derived(
            CollectionVersionRef.parse(model),
            tuple(canonical_n_triples(data[position].quads) for position in members),
        )
        found.update(zip(members, derived, strict=True))
    return [found[position] for position in range(len(data))]


async def _model(
    content: ContentReads, project: ProjectId, model: str, assertion_class: str
) -> tuple[ModelGraph, str | None, AboxView]:
    """The exact data-model version through the project's admission, its graph, and the view
    it binds."""
    version = CollectionVersionRef.parse(model)
    if await content.model_version(project, str(version.commit)) != version:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No data model version matches.")
    view, profile = await _profile(content, version, assertion_class)
    return await _whole_model(content, version), view, profile


async def _whole_model(content: ContentReads, version: CollectionVersionRef) -> ModelGraph:
    """The version's whole closure, its pinned libraries' terms included, as its term cards."""
    return await content.content.ontology.model_graph(version, ClosureView.WHOLE)


def _body(request: Request, view: RegestView) -> Response:
    body = RegestViewBody(
        document=view.document,
        parts=view.parts,
        results=view.results,
        individuals=view.individuals,
        terms=view.terms,
    )
    # A project's data: asked again every time, so a kept copy can't skip the session check.
    return json_with_etag(request, body.model_dump(mode="json"), cache_control="private, no-cache")


def _graph(n_triples: bytes) -> CanonicalGraph:
    syntax = OxigraphRdfSyntax()
    graph = syntax.parse_turtle(n_triples, maximum_triples=MAXIMUM_REGEST_TRIPLES)
    return canonical_graph(graph.triples, syntax)


@regest_router.get(
    "/projects/{project_id}/knowledge-data/regest-view/examples/{example}",
    summary="A pinned example's RDF read with one exact data-model version, as the regest view",
    response_model=RegestViewBody,
    responses=DATA_READ_RESPONSES,
)
async def read_example_regest(  # noqa: PLR0913, PLR0917 - the route, its version and language
    project_id: str,
    example: str,
    version: str,
    request: Request,
    caller: Caller,
    content: ContentReader,
    language: RequestLanguage,
) -> Response:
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
    view, profile = await _profile(content, model, assertion_class)
    regest = project_regest_turtle(
        reference,
        str(model),
        item.content.output_turtle.encode(),
        await _whole_model(content, model),
        language or "en",
        view=view,
        name_notes=profile.name_notes or (),
        maximum_triples=MAXIMUM_REGEST_TRIPLES,
    )
    return _body(request, regest)


async def _profile(
    content: ContentReads, version: CollectionVersionRef, assertion_class: str
) -> tuple[str | None, AboxView]:
    """The view the data-model version binds, by its item version. None bound, or one that
    cannot be read, gives the neutral view (DV-5): the text and statements still show, and the
    web view reports the binding it could not read."""
    items = content.content.process_items
    neutral = AboxView.model_validate({"evidence": {"classes": [assertion_class]}})
    try:
        reference = await items.item_reference(version, RoleItemSelector(role="abox_view"))
    except DmwError as error:
        if (
            error.code is not ErrorCode.RESOURCE_NOT_FOUND
            or error.details.get("resource_kind") != "role"
        ):
            raise
        return None, neutral
    try:
        artifact = await items.open_artifact(reference)
        profile = artifact_content_as(artifact, ABOX_VIEW_SCHEMA, AboxView)
    except DmwError:
        return None, neutral
    return str(reference), profile
