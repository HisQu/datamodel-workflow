"""Resolving the IRIs DMW issues (knowledge-data.md K-4, ADR-0012): `GET` on any of them
answers what it names, as JSON; extraction results and dataset versions also answer as
N-Quads or TriG when asked for by `Accept`. HTML navigation redirects to the
contextual web view.

A description that shows more than the IRI itself (a result's state, a dataset's title)
needs `read_project` in its project. The others restate the IRI as its canonical
reference; reading the content behind it goes through the API path, with its own checks.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Sequence
from typing import Final
from urllib.parse import quote

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from dmw.accounts import Action
from dmw.api.browser_sessions import handed_on
from dmw.api.content_negotiation import preferred
from dmw.api.paths import api_path
from dmw.api.routes.data.bodies import IriDescriptionBody
from dmw.api.routes.data.browser_identifiers import browser_destination, prefers_html
from dmw.api.routes.data.dependencies import DATA_READ_RESPONSES, DataCaller
from dmw.api.routes.data.package_responses import nanopublications_response, package_response
from dmw.api.routes.data.resolver_dependencies import ResolverCaller
from dmw.content.public.versioning import ChangeSetState
from dmw.data import (
    AgentIri,
    BuiltinToolIri,
    ChangeSetIri,
    CheckRunIri,
    CollectionVersionIri,
    CurationDecisionId,
    CurationDecisionIri,
    CurationDecisionKind,
    DatasetIri,
    ExtractionIri,
    ItemIri,
    ItemVersionIri,
    LlmRouteIri,
    PackageFormat,
    ProjectIri,
    ResolvedIri,
    TermsIri,
    ThreadIri,
    acceptance_quads,
    merge_provenance_quads,
    run_provenance_quads,
    serialise_package,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Quad
from dmw.kernel.refs import ThreadEntryRef

RDF_FORMATS: Final = [PackageFormat.N_QUADS.media_type, PackageFormat.TRIG.media_type]
_JSON: Final = "application/json"
"""Offered first: the JSON description wins ties and wildcards, as before RDF existed."""


def identifiers_router() -> APIRouter:
    """The resolver, mounted at `IRI_RESOLVER_PATH`: the path below it is the IRI's path
    below `data.identifiers.iri_base`."""
    router = APIRouter(tags=["identifiers"])

    @router.get(
        "/{iri_path:path}",
        summary="What an IRI DMW issued names; RDF for results and dataset versions",
        responses={
            **DATA_READ_RESPONSES,
            200: {
                "description": "The description, or the RDF the Accept header asked for.",
                "content": {"application/json": {}, **{media: {} for media in RDF_FORMATS}},
            },
        },
        response_model=IriDescriptionBody,
    )
    async def resolve_iri(iri_path: str, request: Request, caller: ResolverCaller) -> Response:
        if isinstance(caller, Response):
            return caller
        resolved = caller.knowledge.iris.resolve(iri_path)
        iri = caller.knowledge.iris.at(iri_path).value
        if prefers_html(request.headers.get("accept", "")):
            destination = await browser_destination(resolved, request)
            if destination is not None:
                return RedirectResponse(
                    handed_on(destination, request), status_code=303, headers={"Vary": "Accept"}
                )
        rdf_format = _requested_format(request.headers.get("accept", ""))
        if rdf_format is not None and not prefers_html(request.headers.get("accept", "")):
            rdf = await _rdf(resolved, rdf_format, caller)
            if rdf is not None:
                return rdf
        description = await _description(resolved, iri, caller)
        return Response(
            content=description.model_dump_json(),
            media_type="application/json",
            headers={"Vary": "Accept"},
        )

    return router


def _requested_format(accept: str) -> PackageFormat | None:
    """The RDF format the header prefers over JSON by q-value (`content_negotiation`); `None`
    for JSON, which wins ties and wildcards and is the answer when nothing is acceptable."""
    chosen = preferred(accept, (_JSON, *(f.media_type for f in PackageFormat)))
    return next((f for f in PackageFormat if f.media_type == chosen), None)


async def _rdf(  # noqa: PLR0911 - one case per IRI form
    resolved: ResolvedIri, package_format: PackageFormat, caller: DataCaller
) -> Response | None:
    """The RDF an IRI names. A dataset version's package is the download route's own
    response (`package_response`): its file name and release-check label too (D4); a
    dataset, and its catalogue graph, answer with that catalogue; a version's
    nanopublication export with its TriG file, whichever RDF format is asked for. A Thread
    answers with its run's provenance, a merged change set with its merge's."""
    iris = caller.knowledge.iris
    match resolved:
        case ExtractionIri(source=source):
            record = await caller.extraction(source, Action.READ_PROJECT)
            content = caller.knowledge.extractions.serialise(record, package_format)
            return Response(
                content=content, media_type=package_format.media_type, headers={"Vary": "Accept"}
            )
        case DatasetIri(dataset_id=dataset_id, version=int() as number, part="nanopublications"):
            await caller.dataset(dataset_id, Action.READ_PROJECT)
            version = await caller.knowledge.datasets.version(dataset_id, number)
            export = await caller.knowledge.publications.nanopublications(version)
            return nanopublications_response(version, export, headers={"Vary": "Accept"})
        case DatasetIri(dataset_id=dataset_id, version=number) if number is not None:
            await caller.dataset(dataset_id, Action.READ_PROJECT)
            version = await caller.knowledge.datasets.version(dataset_id, number)
            content = await caller.knowledge.datasets.package(version, package_format)
            return package_response(version, package_format, content, headers={"Vary": "Accept"})
        case DatasetIri(dataset_id=dataset_id, version=None):
            await caller.dataset(dataset_id, Action.READ_PROJECT)
            content = await caller.knowledge.publications.catalogue(dataset_id, package_format)
            return Response(
                content=content, media_type=package_format.media_type, headers={"Vary": "Accept"}
            )
        case ThreadIri(
            thread_id=thread_id,
            entry=None,
            turn_id=None,
            step_run=None,
            answer=None,
            tool_call=None,
        ):
            facts = await caller.run_facts(thread_id)
            return _graph(run_provenance_quads(facts, iris), package_format)
        case ChangeSetIri(change_set_id=change_set_id):
            merge = await caller.merge_facts(change_set_id)
            if merge is None:
                return None
            return _graph(merge_provenance_quads(merge, iris), package_format)
        case CurationDecisionIri(decision_id=decision_id, provenance=provenance):
            _, decision = await caller.curation_decision(decision_id)
            if decision.kind is not CurationDecisionKind.ACCEPT:
                if provenance:
                    raise _no_acceptance_provenance(decision_id)
                return None
            return _graph(acceptance_quads(decision, iris), package_format)
        case _:
            return None


def _graph(quads: Sequence[Quad], package_format: PackageFormat) -> Response:
    return Response(
        content=serialise_package(quads, package_format),
        media_type=package_format.media_type,
        headers={"Vary": "Accept"},
    )


async def _description(  # noqa: PLR0911, PLR0912 - one case per IRI form
    resolved: ResolvedIri, iri: str, caller: DataCaller
) -> IriDescriptionBody:
    match resolved:
        case ProjectIri(project_id=project_id):
            await caller.require(Action.READ_PROJECT, project_id)
            return _described(
                iri, "project", str(project_id), str(project_id), f"/projects/{project_id}"
            )
        case ExtractionIri(source=source, part=part):
            record = await caller.extraction(source, Action.READ_PROJECT)
            path = f"/knowledge-data/extractions/{source.thread_id}/{source.entry_number}"
            if record.facts.revision:
                path += f"?revision={record.facts.revision}"
            return _described(
                iri, f"extraction_{part}", str(source), record.facts.project_id, path, rdf=True
            )
        case DatasetIri(dataset_id=dataset_id, version=None):
            dataset = await caller.dataset(dataset_id, Action.READ_PROJECT)
            return _described(
                iri,
                "dataset",
                str(dataset_id),
                dataset.project_id,
                f"/datasets/{dataset_id}",
                rdf=True,
            )
        case DatasetIri(dataset_id=dataset_id, version=number):
            dataset = await caller.dataset(dataset_id, Action.READ_PROJECT)
            path = f"/datasets/{dataset_id}/versions/{number}"
            return _described(
                iri, "dataset_version", f"{dataset_id}/{number}", dataset.project_id, path, rdf=True
            )
        case CurationDecisionIri(decision_id=decision_id, provenance=provenance):
            record, decision = await caller.curation_decision(decision_id)
            accepted = decision.kind is CurationDecisionKind.ACCEPT
            if provenance and not accepted:
                raise _no_acceptance_provenance(decision_id)
            source = record.facts.key
            path = f"/knowledge-data/extractions/{source.thread_id}/{source.entry_number}"
            if record.facts.revision:
                path += f"?revision={record.facts.revision}"
            kind = "acceptance_provenance" if provenance else "curation_decision"
            return _described(
                iri, kind, str(decision_id), record.facts.project_id, path, rdf=accepted
            )
        case ItemIri(item_id=item_id):
            return _described(iri, "item", str(item_id), None, None)
        case ItemVersionIri(reference=reference, workflow_step=str() as key):
            return _described(iri, "workflow_step", f"{reference}/steps/{key}", None, None)
        case ItemVersionIri(reference=reference, segment=segment, label=label):
            return _item_description(iri, str(reference), segment, label)
        case CollectionVersionIri(reference=reference):
            return _described(iri, "collection_version", str(reference), None, None)
        case BuiltinToolIri(reference=reference):
            return _described(iri, "builtin_tool", str(reference), None, None)
        case ThreadIri(thread_id=thread_id, step_run=(key, request), step_input=str() as name):
            value = f"{thread_id}/steps/{key}/runs/{request}/inputs/{name}"
            return _described(iri, "step_run_input", value, None, f"/threads/{thread_id}")
        case ThreadIri(thread_id=thread_id, step_run=(key, request)):
            run = f"{thread_id}/steps/{key}/runs/{request}"
            return _described(iri, "step_run", run, None, f"/threads/{thread_id}")
        case ThreadIri(thread_id=thread_id, provenance=True):
            path = f"/threads/{thread_id}"
            return _described(iri, "run_provenance", str(thread_id), None, path, rdf=True)
        case ThreadIri(answer=ThreadEntryRef() as answer):
            return _described(iri, "answer", str(answer), None, f"/threads/{answer.thread_id}")
        case ThreadIri(tool_call=ThreadEntryRef() as call):
            return _described(iri, "tool_call", str(call), None, f"/threads/{call.thread_id}")
        case ThreadIri(thread_id=thread_id, entry=entry, turn_id=turn_id):
            return _thread_description(
                iri, str(thread_id), entry, str(turn_id) if turn_id else None
            )
        case ChangeSetIri(change_set_id=change_set_id, part=part):
            change_set, project_id = await caller.change_set(change_set_id)
            merged = change_set.state is ChangeSetState.MERGED
            if part != "change_set" and not merged:
                # Before its merge a change set has no merge and no merge provenance.
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "This change set is not merged, so it has no merge.",
                    details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
                )
            path = f"/content/change-sets/{change_set_id}"
            kind = "change_set" if part == "change_set" else f"change_set_{part}"
            return _described(iri, kind, str(change_set_id), str(project_id), path, rdf=merged)
        case CheckRunIri(check_run_id=check_run_id):
            return _described(iri, "check_run", check_run_id, None, None)
        case AgentIri(kind=kind, identity=identity):
            return _described(iri, kind, "/".join(identity), None, None)
        case LlmRouteIri(identity=identity):
            return _described(iri, "llm_route", "/".join(identity), None, None)
        case TermsIri():
            return _described(iri, "vocabulary", None, None, None)


def _item_description(
    iri: str, reference: str, segment: object, label: str | None
) -> IriDescriptionBody:
    if label is not None:
        return _described(iri, "label", f"{reference}#{label}", None, f"/content/items/{reference}")
    if segment is not None:
        text = str(segment)
        path = text.partition("#")[2]
        api = f"/content/documents/{reference}/segments/{quote(path)}"
        return _described(iri, "segment", text, None, api)
    return _described(iri, "item_version", reference, None, None)


def _thread_description(
    iri: str, thread_id: str, entry: ThreadEntryRef | None, turn_id: str | None
) -> IriDescriptionBody:
    if entry is not None:
        api = f"/threads/{thread_id}/entries?after={entry.entry_number - 1}&limit=1"
        return _described(iri, "thread_entry", str(entry), None, api)
    if turn_id is not None:
        return _described(iri, "turn", turn_id, None, f"/threads/{thread_id}")
    return _described(iri, "thread", thread_id, None, f"/threads/{thread_id}", rdf=True)


def _no_acceptance_provenance(decision_id: CurationDecisionId) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "This curation decision is not an acceptance, so it has no acceptance provenance.",
        details={"resource_kind": "curation_decision", "decision_id": str(decision_id)},
    )


def _described(  # noqa: PLR0913 - the description's fields
    iri: str,
    kind: str,
    reference: str | None,
    project_id: str | None,
    route_path: str | None,
    *,
    rdf: bool = False,
) -> IriDescriptionBody:
    """`route_path` is written without the API prefix, as the routes are."""
    return IriDescriptionBody(
        iri=iri,
        kind=kind,
        reference=reference,
        project_id=project_id,
        api_path=api_path(route_path) if route_path is not None else None,
        rdf_formats=RDF_FORMATS if rdf else [],
    )
