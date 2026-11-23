"""One seeded RG vita and its finished presentation, for the Documents proof walk.

Stage the worked example's own text and project its anchored RDF into a sandbox
accepted result. Start RG's shipped Workflow over HTTP and feed the real tool's
HTML back through a test connector. No live data or LLM is needed.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from dataclasses import replace
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Final

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from rdflib import BNode, Graph, Namespace, URIRef
from rdflib.namespace import RDF, RDFS

from dmw.accounts import ProjectRole
from dmw.api.resources import ApplicationResources
from dmw.data import CurationDecisionKind, InstanceDataFacts, RecordedEvidence, RecordedStatement
from dmw.kernel.ids import CollectionId, UserId
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.hosted_sources import MAIN_REFERENCE, _carried_commit
from dmw.threads.protocol.features import SERVER_FEATURES
from tests.api.connector_runs import stage_file_sets
from tests.api.library_extraction import connected_connector, upload_output
from tests.api.threads_setup import ApiWorld, accept_turn, message, receive_until
from tests.content.mongo_support import SETUP_TOKEN
from tests.data.knowledge.fictional_facts import agent_facts
from tests.e2e.acceptance_demo import Demo, as_object, completed, go_live, step_outputs
from tests.e2e.sandbox_seed import (
    ADA,
    KONRAD,
    Membership,
    Seed,
    approved_member,
    first_administrator,
    staged_in_process,
    text_at,
)
from tests.seed.seed_files import run_seed_tool
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each
from tests.threads.services.tool_turns.test_ingestion_turns import python_runtime
from tests.threads.tool_run_support import input_value, run_finished, run_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from rdflib.term import Node

    from dmw.seeding import ProcessSeed
    from tests.e2e.sandbox_seed import Account

RG: Final = Path(__file__).resolve().parents[2] / "seed/rg"
EXAMPLE: Final = RG / "rg-derived/items/few-shot-examples/rg-iii-01482-johannes-zadelman.json"
TOOL: Final = "render-regests.py"
KEY: Final = "10301482"
FCO: Final = Namespace("https://hisqu.de/fco#")
RGO: Final = Namespace("https://hisqu.de/rgo#")
RGI: Final = Namespace("https://hisqu.de/rgi#")
OA: Final = Namespace("http://www.w3.org/ns/oa#")
C4O: Final = Namespace("http://purl.org/spar/c4o/")


def _projection(
    graph: Graph, parts: dict[URIRef, tuple[str, int, str]]
) -> tuple[RecordedStatement, ...]:
    """One record per anchored factoid, reading, mention or source part."""
    statements = []
    for source, (segment, offset, text) in parts.items():
        for evidence in sorted(set(graph.subjects(FCO.hasSource, source)) | {source}, key=str):
            attestation = graph.value(evidence, FCO.refersToEntityAttestation)
            described = (
                evidence
                if evidence == source
                else graph.value(evidence, FCO.assertsEvent)
                or graph.value(evidence, FCO.assertsState)
                or graph.value(evidence, OA.hasBody)
                or (graph.value(attestation, FCO.attestsEntity) if attestation else None)
            )
            if not isinstance(described, URIRef):
                continue
            spans = []
            if evidence == source:
                spans.append((0, len(text)))
            for target in graph.objects(evidence, OA.hasTarget):
                selectors = tuple(graph.objects(target, OA.hasSelector))
                for selector in selectors:
                    start, end = graph.value(selector, OA.start), graph.value(selector, OA.end)
                    if start is not None and end is not None:
                        spans.append((int(str(start)), int(str(end))))
            if not spans:
                continue
            data = Graph()
            for subject, predicate, value in graph.triples((described, None, None)):
                if predicate == C4O.hasContent:
                    continue  # The corpus holds the original text.
                if predicate == FCO.hasParticipation:
                    data += graph.triples((value, None, None))
                data.add((subject, predicate, value))
            normalized = Graph()
            for subject, predicate, value in data:
                normalized.add((_entity(subject), predicate, _entity(value)))
            statements.append(
                RecordedStatement(
                    triples=tuple(sorted(normalized.serialize(format="nt").splitlines())),
                    evidence=tuple(
                        RecordedEvidence(
                            segment=segment,
                            start=offset + start,
                            end=offset + end,
                            quote=text[start:end],
                        )
                        for start, end in sorted(set(spans))
                        if 0 <= start < end <= len(text)
                    ),
                    note=str(graph.value(evidence, RDFS.comment) or ""),
                )
            )
    return tuple(statements)


def _entity(node: Node) -> Node:
    """Use the result's local names for RG individuals and anonymous participants."""
    if isinstance(node, BNode):
        return URIRef(f"urn:dmw:entity:seed-{node}")
    if isinstance(node, URIRef) and str(node).startswith(str(RGI)):
        return URIRef("urn:dmw:entity:" + str(node).removeprefix(str(RGI)))
    return node


def _example() -> tuple[Graph, dict[URIRef, str]]:
    graph = Graph().parse(data=json.loads(EXAMPLE.read_bytes())["output_turtle"], format="turtle")
    (vita,) = graph.subjects(RDF.type, RGO.PetitionerVita)
    head = graph.value(vita, RGO.hasVitaHead)
    assert isinstance(head, URIRef)
    nodes = (head, *sorted(graph.objects(vita, RGO.hasRegesta), key=str))
    assert len(nodes) == 3
    texts: dict[URIRef, str] = {}
    for node in nodes:
        assert isinstance(node, URIRef)
        texts[node] = str(graph.value(node, C4O.hasContent))
    assert list(texts.values()) == json.loads(EXAMPLE.read_bytes())["input_text"].splitlines()
    return graph, texts


def _stage(client: TestClient) -> Seed:
    api = DmwApiClient(TestClientTransport(client))
    ada = first_administrator(api, ADA, SETUP_TOKEN)
    user = api.log_in(ada.person.email, ada.password)
    assert client.portal is not None
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)

    graph, texts = _example()
    shipped = read_process_seed(RG, without_saved_runs=True)
    items = tuple(
        item
        for item in shipped.items
        if item.kind.value == "ontology_module"
        or item.path.stem in {"render-regests", "render-the-regests"}
    )
    assert len([item for item in items if item.path.stem.startswith("render-")]) == 3
    assert shipped.corpus is not None
    document_text = "\n".join(texts.values())
    record = {"key": KEY, "text": document_text, "metadata": {}}
    corpus = replace(
        shipped.corpus,
        source=None,
        documents_json_lines=(compact_json_text(record) + "\n").encode(),
    )
    subset = replace(
        shipped,
        corpus=corpus,
        layers=(replace(shipped.layers[0], items=items),),
        curated_kinds=frozenset(item.kind for item in items),
        history=(),
        libraries=(),
        retired=(),
        retired_runs=(),
        hosted_sources=(),
        recorded_documents=(),
    )
    report = seed_processes(api, subset, project_name="RG", user=user)
    assert report.corpus is not None
    version = report.corpus.corpus_version
    corpus_path = f"/corpora/{report.corpus.corpus_id}/versions/{version.split('@')[1]}"
    listing = api.json("GET", f"{corpus_path}/documents")
    (entry,) = each(listing, "documents")
    document = text_at(entry, "reference")
    opened = api.json("GET", f"/content/documents/{document}")
    segments = tuple(each(opened, "segments", "children"))
    parts = {}
    for (node, text), segment in zip(texts.items(), segments, strict=True):
        start, end = int(str(at(segment, "start"))), int(str(at(segment, "end")))
        assert document_text[start:end] == text
        parts[node] = (f"{document}#{text_at(segment, 'path')}", start, text)
    statements = _projection(graph, parts)
    assert len(statements) >= 30, "The worked example has anchored events and mentions."

    _host_viewer(api, resources, report.project_id, shipped)
    _accept(
        client,
        resources,
        api,
        project=report.project_id,
        version=version,
        document=document,
        ada=ada,
        statements=statements,
    )
    world = _pair(client, api, report.project_id, ada)
    demo = Demo(world, api, report.project_id, version, document)
    _present(demo, len(statements))
    reader = approved_member(api, KONRAD, Membership(report.project_id, ProjectRole.CONTRIBUTOR))
    return Seed({"historian": reader}, {"document": f"/documents/{document}"})


def _host_viewer(
    api: DmwApiClient, resources: ApplicationResources, project: str, shipped: ProcessSeed
) -> None:
    (source,) = shipped.hosted_sources
    hosted = api.json("POST", f"/projects/{project}/sources", json_body={"name": source.name})
    repository = CollectionId.parse(text_at(hosted, "repository_id"))
    location = resources.content.hosting.directory_of(repository)
    git = shutil.which("git")
    assert git is not None
    with TemporaryDirectory(prefix="rg-presentation-source-") as scratch:
        carried = Path(scratch) / "viewer"
        _carried_commit(source, RG / source.directory, carried)
        subprocess.run(  # noqa: S603 - fixed arguments and sandbox-owned repositories
            [git, "-C", str(location), "fetch", str(carried), f"{MAIN_REFERENCE}:{MAIN_REFERENCE}"],
            check=True,
            capture_output=True,
            timeout=20,
        )


def _accept(
    client: TestClient,
    resources: ApplicationResources,
    api: DmwApiClient,
    *,
    project: str,
    version: str,
    document: str,
    ada: Account,
    statements: tuple[RecordedStatement, ...],
) -> None:
    model = api.project_content(project).latest_version
    sample = agent_facts()
    facts = sample.model_copy(
        update={
            "project_id": project,
            "document": document,
            "annotations": (),
            "labels": (),
            "label_list": None,
            "instance_data": InstanceDataFacts(model=model, statements=statements),
            "generation": sample.generation.model_copy(
                update={
                    "host": ada.user_id,
                    "subject": document,
                    "content_version": model,
                    "corpus_version": version,
                    "references_read": (document,),
                }
            ),
        }
    )
    extractions = resources.knowledge.extractions
    assert client.portal is not None
    client.portal.call(extractions.record, facts)
    client.portal.call(
        partial(
            extractions.decide,
            facts.source,
            kind=CurationDecisionKind.ACCEPT,
            comment="Seeded RG worked example",
            curator=UserId.parse(ada.user_id),
        )
    )


def _pair(client: TestClient, api: DmwApiClient, project: str, ada: Account) -> ApiWorld:
    private = Ed25519PrivateKey.generate()
    key = base64.urlsafe_b64encode(private.public_key().public_bytes_raw()).rstrip(b"=").decode()
    request = api.json(
        "POST",
        "/connectors/device-authorizations",
        json_body={
            "public_key": key,
            "label": "Sandbox tool runner",
            "platform": {"os": "linux", "arch": "x64"},
            "connector_version": "0.0.1-fictional",
        },
    )
    code = text_at(request, "user_code")
    paired = api.json("POST", f"/connectors/device-authorizations/{code}/approve")
    session = client.post(
        "/api/accounts/sessions",
        json={
            "email": ada.person.email,
            "password": ada.password,
            "transport": "bearer",
        },
    )
    assert session.status_code == 201, session.text
    headers = {"Authorization": f"Bearer {session.json()['session_token']}"}
    return ApiWorld(client, headers, "", project, text_at(paired, "connector_id"), private, {})


def _present(demo: Demo, statement_count: int) -> None:
    """Execute the presentation's real inputs and script using the in-process connector."""
    with connected_connector(demo.world, sorted(SERVER_FEATURES)) as connector:
        started = demo.post(
            f"/projects/{demo.project_id}/document-presentations",
            {
                "subject": demo.entry,
                "client_request_id": "rg-iii-01482",
            },
        )
        thread = text_at(started, "thread_id")
        go_live(demo, thread)
        start = demo.next_start(connector, thread)
        assert at(start, "step_key") == "render"
        assert at(input_value(start, "statements"), "unit_count") == statement_count
        assert run_of(start).tool.text == (RG / "items/tools" / TOOL).read_text(encoding="utf-8")
        accept_turn(connector, start)
        with TemporaryDirectory(prefix="rg-presentation-tool-") as scratch:
            folder = Path(scratch)
            files = stage_file_sets(demo.world.client, start, folder)
            output = run_seed_tool(
                TOOL,
                {},
                folder,
                RG / "items",
                request_text=run_of(start).request.text,
                file_sets=files,
            )
            page = (folder / "out/page/regest.html").read_bytes()
            assert b'<article data-dmw-statement="' in page, "the viewer rendered statement cards"
            stored = upload_output(demo.world, start, "page", page)
        rendered = as_object(output["page"])
        rendered["page"] = stored
        connector.send_text(
            message(
                "turn.finished",
                run_finished(
                    start,
                    {"page": rendered},
                    runtime=python_runtime(start),
                ),
            )
        )
        receive_until(connector, "turn.finished.ack")
        assert at(step_outputs(demo, thread, "render"), "page", "value_kind") == "html_page"
        completed(demo, thread)
    print(  # noqa: T201 - the seed log records the accepted count and completed presentation
        f"RG {KEY}: {statement_count} accepted statements; presentation {thread} completed."
    )


if __name__ == "__main__":
    raise SystemExit(staged_in_process(_stage))
