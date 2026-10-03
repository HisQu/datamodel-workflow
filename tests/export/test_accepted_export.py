"""Accepted export mechanics, not scientific approval of the synthetic fixture."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from copy import deepcopy

import hashlib
import json
from dataclasses import replace
from io import BytesIO
from zipfile import ZipFile
from types import MethodType, SimpleNamespace
from uuid import uuid4
from urllib.parse import urlsplit
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import requests
from pymongo.errors import DuplicateKeyError
from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.compare import isomorphic

from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.export.config import GraphStoreConfig
from datamodel_workflow.runtime.graph_store import GraphStoreDestination
from datamodel_workflow.export.models import ExportCommand
from datamodel_workflow.runtime.export_journal import ExportRepository
from datamodel_workflow.export.serialization import (
    export_archive,
    export_package,
    immutable_graph,
)
from datamodel_workflow.export.service import ExportService, accepted_export_package
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.validation.models import (
    CQResult,
    CompetencyQuestion,
    ExpectedAnswer,
    RdfTerm,
    SectionResult,
)
from tests.support.export import Loader, accepted, rdf, reference
from tests.support.mongo import disposable_mongo as disposable_mongo

_SESSION_REQUEST = requests.sessions.Session.request


def command(record, operation="export-op"):
    return ExportCommand(
        project_id="engineering",
        owner_id="alice",
        operation_id=operation,
        selection=reference(record),
        destination_id="configured-store",
    )


class Sink:
    supports_live_promotion = False
    configuration_sha256 = "6" * 64

    def __init__(self):
        self.graphs = {}
        self.writes = []
        self.fail_after_write = None
        self.cq_passes = True
        self.query_graph = None

    def close(self):
        pass

    async def replace(self, graph):
        name = graph.descriptor.graph_iri
        self.writes.append(name)
        self.graphs[name] = graph.content
        if len(self.writes) == self.fail_after_write:
            raise TimeoutError("lost successful response")

    async def check_cq(self, cq, graph_iri, policy):
        self.query_graph = graph_iri
        view = Graph().parse(data=self.graphs[graph_iri], format="nt")
        assert (URIRef("urn:test:ontology_individual"), None, None) not in view
        return CQResult(
            cq.cq_id,
            SectionResult("passed", "synthetic transport"),
            SectionResult(
                "passed" if self.cq_passes else "failed", "fixture comparison"
            ),
            True,
        )


def test_deterministic_graph_scoped_blank_nodes_and_escaped_literal_terms():
    text = '<urn:test:s> <urn:test:p> [ <urn:test:quote> "line\\nquote\\"\\t"@la ] .'
    source = rdf("fixture.ttl", text)
    first = immutable_graph("data", source, identity={"release": "r1"}, max_triples=100)
    replay = immutable_graph(
        "data", source, identity={"release": "r1"}, max_triples=100
    )
    other = immutable_graph("data", source, identity={"release": "r2"}, max_triples=100)
    assert first == replay
    one = Graph().parse(data=first.content, format="nt")
    two = Graph().parse(data=other.content, format="nt")
    assert isomorphic(one, Graph().parse(data=text, format="turtle"))
    assert any(isinstance(node, BNode) for node in one.all_nodes())
    assert set(node for node in one.all_nodes() if isinstance(node, BNode)).isdisjoint(
        node for node in two.all_nodes() if isinstance(node, BNode)
    )
    assert Literal('line\nquote"\t', lang="la") in one.objects(
        None, URIRef("urn:test:quote")
    )
    package = export_package((first, other), facts={"checked": "exact"})
    dataset = Dataset().parse(data=package.nquads, format="nquads")
    assert len(dataset.graph(URIRef(first.descriptor.graph_iri))) == 2
    assert len(dataset.graph(URIRef(other.descriptor.graph_iri))) == 2
    assert package == export_package((other, first), facts={"checked": "exact"})


def test_archive_hashes_terms_and_exact_checked_query_view():
    record = accepted()
    package = accepted_export_package(record)
    assert package == accepted_export_package(record)
    assert export_archive(package) == export_archive(package)
    manifest = json.loads(package.manifest)
    assert manifest["live_dataset_conformance"] is False
    assert manifest["facts"]["dataset_check_sha256"] == record.dataset_check_sha256
    assert manifest["facts"]["dataset_revision"] == record.dataset_revision
    assert manifest["nquads_sha256"] == hashlib.sha256(package.nquads).hexdigest()
    query_graph = next(g for g in package.graphs if g.descriptor.role == "cq-view")
    view = Graph().parse(data=query_graph.content, format="nt")
    assert (URIRef("urn:test:ontology_individual"), None, None) not in view
    assert (
        URIRef("urn:test:motor"),
        URIRef("urn:test:label"),
        Literal("motor"),
    ) in view
    assert manifest["facts"]["cq_default_graph"] == query_graph.descriptor.graph_iri
    with ZipFile(BytesIO(export_archive(package))) as archive:
        assert archive.read("dataset.nq") == package.nquads
        assert archive.read("manifest.json") == package.manifest
        for graph in manifest["graphs"]:
            assert (
                hashlib.sha256(archive.read(graph["archive_file"])).hexdigest()
                == graph["sha256"]
            )
        assert all(
            info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist()
        )


def test_new_accepted_revision_keeps_old_graph_identity():
    original = accepted()
    later = replace(original, accepted_revision=2, operation_id="accepted-op-2")
    old = accepted_export_package(original)
    new = accepted_export_package(later)
    old_graphs = {g.descriptor.role: g for g in old.graphs}
    new_graphs = {g.descriptor.role: g for g in new.graphs}
    for role in ("data", "provenance"):
        assert (
            old_graphs[role].descriptor.graph_iri
            != new_graphs[role].descriptor.graph_iri
        )
    for role in ("datamodel:schema.ttl", "shapes", "cq-view"):
        assert old_graphs[role] == new_graphs[role]


def test_same_release_documents_share_frozen_model_and_shapes_but_not_record_graphs():
    original = accepted()
    other = replace(
        original,
        source=original.source.model_copy(update={"document_id": "motor-beta"}),
        accepted_revision=2,
        operation_id="accepted-op-2",
    )
    first = {g.descriptor.role: g for g in accepted_export_package(original).graphs}
    second = {g.descriptor.role: g for g in accepted_export_package(other).graphs}
    for role in ("datamodel:schema.ttl", "shapes", "cq-view"):
        assert first[role] == second[role]
    for role in ("data", "provenance"):
        assert first[role].descriptor.graph_iri != second[role].descriptor.graph_iri
    assert (
        accepted_export_package(original).manifest_sha256
        != accepted_export_package(other).manifest_sha256
    )


@pytest.mark.parametrize(
    "field", ["dataset_manifest_sha256", "dataset_check_sha256", "dataset_revision"]
)
def test_cq_graph_identity_pins_each_checked_dataset_fact(field):
    original = accepted()
    changed = replace(original, **{field: "8" * 64})
    first = {g.descriptor.role: g for g in accepted_export_package(original).graphs}
    second = {g.descriptor.role: g for g in accepted_export_package(changed).graphs}
    assert (
        first["cq-view"].descriptor.graph_iri != second["cq-view"].descriptor.graph_iri
    )
    for role in ("data", "provenance", "datamodel:schema.ttl", "shapes"):
        assert first[role] == second[role]


@pytest.mark.parametrize("field", ["project_id", "release_sha256"])
def test_release_graphs_cannot_collide_across_project_or_release(field):
    original = accepted()
    changed = replace(
        original, release=original.release.model_copy(update={field: "9" * 64})
    )
    first = accepted_export_package(original)
    second = accepted_export_package(changed)
    assert {g.descriptor.graph_iri for g in first.graphs}.isdisjoint(
        g.descriptor.graph_iri for g in second.graphs
    )


def test_release_artifact_identity_includes_exact_source_bytes_and_path():
    original = accepted()
    module = original.validation_contract.modules[0]
    shapes = original.validation_contract.shapes
    changed = replace(
        original,
        validation_contract=replace(
            original.validation_contract,
            modules=(
                rdf(
                    module.path,
                    module.content.decode("utf-8") + "\n# distinct pinned bytes\n",
                ),
            ),
            shapes=rdf(
                shapes.path,
                shapes.content.decode("utf-8") + "\n# distinct pinned bytes\n",
            ),
        ),
    )
    moved = replace(
        original,
        validation_contract=replace(
            original.validation_contract,
            modules=(rdf("other-schema.ttl", module.content.decode("utf-8")),),
            shapes=rdf("other-shapes.ttl", shapes.content.decode("utf-8")),
        ),
    )
    first = {g.descriptor.role: g for g in accepted_export_package(original).graphs}
    second = {g.descriptor.role: g for g in accepted_export_package(changed).graphs}
    third = {g.descriptor.role: g for g in accepted_export_package(moved).graphs}
    for role in ("datamodel:schema.ttl", "shapes"):
        assert first[role].descriptor.graph_iri != second[role].descriptor.graph_iri
    assert (
        first["datamodel:schema.ttl"].descriptor.graph_iri
        != third["datamodel:other-schema.ttl"].descriptor.graph_iri
    )
    assert first["shapes"].descriptor.graph_iri != third["shapes"].descriptor.graph_iri
    assert first["cq-view"] == second["cq-view"] == third["cq-view"]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), 0, -1])
def test_store_requires_finite_positive_timeouts(bad):
    with pytest.raises(ValueError):
        GraphStoreConfig(
            "test-deployment", "http://127.0.0.1/data", "http://127.0.0.1/query", bad
        )


@pytest.mark.asyncio
async def test_live_promotion_denied_before_loader_or_remote_io():
    record = accepted()
    sink = Sink()
    loader = AsyncMock(return_value=record)
    service = ExportService(
        None,
        load_accepted=loader,
        destination=lambda _id, _scope: sink,
        bounded_executor=run_bounded,
    )
    with pytest.raises(InvalidRequest) as failure:
        await service.export(
            command(record).model_copy(update={"mode": "live_promotion"})
        )
    assert failure.value.code == "export.mode.live_promotion_unavailable"
    loader.assert_not_awaited()
    assert sink.writes == []


@pytest.mark.asyncio
async def test_foreign_and_unaccepted_selection_downloads_are_rejected():
    record = accepted()
    service = ExportService(
        None,
        load_accepted=Loader(record),
        destination=lambda _id, _scope: Sink(),
        bounded_executor=run_bounded,
    )
    with pytest.raises(ResourceNotFound):
        await service.download(
            ThreadScope(project_id="engineering", owner_id="bob"), reference(record)
        )
    with pytest.raises(ResourceNotFound):
        await service.download(
            ThreadScope(project_id="engineering", owner_id="alice"),
            reference(record).model_copy(update={"accepted_revision": 2}),
        )
    loader = service.load_accepted
    loader.revoked = True
    with pytest.raises(CorpusReadAccessDenied):
        await service.download(
            ThreadScope(project_id="engineering", owner_id="alice"), reference(record)
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_lost_write_response_retry_and_published_acceptance_are_independent(
    disposable_mongo,
):
    record = accepted()
    loader, sink = Loader(record), Sink()
    repository = ExportRepository(disposable_mongo)
    await repository.ensure_indexes()
    service = ExportService(
        repository,
        load_accepted=loader,
        destination=lambda _id, _scope: sink,
        bounded_executor=run_bounded,
    )
    cmd = command(record)
    sink.fail_after_write = 2
    with pytest.raises(TimeoutError):
        await service.export(cmd)
    progress = await repository.progress(cmd.operation_id, cmd)
    assert progress.state == "pending" and len(progress.completed_graphs) == 1
    assert len(sink.graphs) == 2  # Second write succeeded, but was not checkpointed.
    assert loader.record is record
    sink.fail_after_write = None
    complete = await service.retry(cmd.operation_id, cmd)
    assert (
        complete.state == "complete"
        and len(complete.completed_graphs) == complete.graph_count
    )
    assert len(sink.graphs) == complete.graph_count
    assert len(sink.writes) == complete.graph_count + 1
    before = len(sink.writes)
    assert await service.export(cmd) == complete
    assert len(sink.writes) == before
    loader.revoked = True
    with pytest.raises(CorpusReadAccessDenied):
        await service.retry(cmd.operation_id, cmd)
    assert len(sink.writes) == before
    with pytest.raises(ResourceNotFound):
        await repository.progress(
            cmd.operation_id, ThreadScope(project_id="engineering", owner_id="bob")
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_changed_destination_blocks_checkpoint_reuse_and_failed_cq_is_durable(
    disposable_mongo,
):
    record, sink = accepted(), Sink()
    repository = ExportRepository(disposable_mongo)
    service = ExportService(
        repository,
        load_accepted=Loader(record),
        destination=lambda _id, _scope: sink,
        bounded_executor=run_bounded,
    )
    cmd = command(record)
    sink.fail_after_write = 2
    with pytest.raises(TimeoutError):
        await service.export(cmd)
    before = len(sink.writes)
    original_progress = await repository.progress(cmd.operation_id, cmd)
    sink.configuration_sha256 = "7" * 64
    with pytest.raises(InvalidRequest) as failure:
        await service.retry(cmd.operation_id, cmd)
    assert failure.value.code == "export.operation.input_conflict"
    assert len(sink.writes) == before
    assert await repository.progress(cmd.operation_id, cmd) == original_progress
    sink.configuration_sha256 = "6" * 64
    sink.fail_after_write = None
    sink.cq_passes = False
    with pytest.raises(InvalidRequest) as failure:
        await service.retry(cmd.operation_id, cmd)
    assert failure.value.code == "export.cq.reviewed_outcome_mismatch"
    progress = await repository.progress(cmd.operation_id, cmd)
    assert progress.state == "pending"
    assert len(progress.completed_graphs) == progress.graph_count
    assert progress.cq_results[0]["cq_id"] == "label"
    assert progress.cq_results[0]["execution"]["status"] == "passed"
    assert progress.cq_results[0]["comparison"]["status"] == "failed"
    sink.cq_passes = True
    assert (await service.retry(cmd.operation_id, cmd)).state == "complete"


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("store_kind", ["fuseki", "qlever"])
async def test_actual_adapter_replacement_and_exact_cq_dataset(
    request, monkeypatch, store_kind
):
    endpoint = request.config.getoption("--" + store_kind + "-endpoint")
    if not endpoint:
        pytest.skip("requires an explicit disposable local " + store_kind + " dataset")
    parsed = urlsplit(endpoint)
    assert parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "::1"}
    assert (
        not parsed.username
        and not parsed.password
        and not parsed.query
        and not parsed.fragment
    )
    record = replace(accepted(), operation_id="synthetic-" + uuid4().hex)
    unrelated = CompetencyQuestion(
        "unrelated",
        "No ontology individuals",
        "fixture",
        "r1",
        "machines",
        "corpus",
        "ASK { <urn:test:ontology_individual> ?p ?o }",
        expected=ExpectedAnswer("review-1", ask=False),
    )
    record = replace(
        record,
        validation_contract=replace(
            record.validation_contract,
            cqs=(
                *record.validation_contract.cqs,
                unrelated,
                CompetencyQuestion(
                    "literal",
                    "Exact label term",
                    "fixture",
                    "r1",
                    "machines",
                    "corpus",
                    "SELECT ?label WHERE { <urn:test:motor> <urn:test:label> ?label }",
                    expected=ExpectedAnswer(
                        "review-1", rows=({"label": RdfTerm("literal", "motor")},)
                    ),
                ),
            ),
        ),
    )
    package = accepted_export_package(record)
    headers = {}
    data_url, query_url = endpoint + "/data", endpoint + "/query"
    if store_kind == "qlever":
        token_file = request.config.getoption("--qlever-token-file")
        if not token_file:
            pytest.skip("requires the explicit ignored local QLever token file")
        path = Path(token_file).resolve()
        assert (
            path
            == (
                Path(__file__).resolve().parents[2]
                / ".local/rdf-stores/qlever/token.txt"
            ).resolve()
        )
        headers["Authorization"] = "Bearer " + path.read_text(encoding="utf-8").strip()
        data_url = query_url = endpoint.rstrip("/") + "/"
    sink = GraphStoreDestination(
        GraphStoreConfig(store_kind + "-disposable-pinned", data_url, query_url),
        headers=headers,
        bounded_executor=run_bounded,
    )
    # Restore requests only on this explicitly loopback, disposable adapter.
    monkeypatch.setattr(
        sink.session, "request", MethodType(_SESSION_REQUEST, sink.session)
    )
    try:
        if store_kind == "qlever":
            with httpx.Client(trust_env=False) as client:
                denied = client.put(
                    data_url,
                    params={"graph": package.graphs[0].descriptor.graph_iri},
                    content=package.graphs[0].content,
                    headers={"Content-Type": "application/n-triples"},
                )
                assert denied.status_code == 403
        for graph in package.graphs:
            await sink.replace(graph)
            await sink.replace(graph)
        view = next(
            g.descriptor.graph_iri
            for g in package.graphs
            if g.descriptor.role == "cq-view"
        )
        for cq in record.validation_contract.cqs:
            result = await sink.check_cq(cq, view, record.validation_contract.policy)
            assert result.execution.status == "passed"
            assert result.comparison.status == "passed"
        with httpx.Client(trust_env=False) as client:
            for graph in package.graphs:
                response = client.get(
                    data_url,
                    params={"graph": graph.descriptor.graph_iri},
                    headers={"Accept": "application/n-triples"},
                )
                response.raise_for_status()
                assert isomorphic(
                    Graph().parse(data=response.content, format="nt"),
                    Graph().parse(data=graph.content, format="nt"),
                )
                assert (
                    len(Graph().parse(data=response.content, format="nt"))
                    == graph.descriptor.triples
                )
    finally:
        sink.close()
        with httpx.Client(trust_env=False) as client:
            for graph in package.graphs:
                response = client.delete(
                    data_url,
                    params={"graph": graph.descriptor.graph_iri},
                    headers=headers,
                )
                assert response.status_code in {200, 204, 404}


@pytest.mark.parametrize("violation", ["empty", "duplicate", "bytes_changed"])
def test_export_graph_package_rejects_broken_frozen_identity(violation):
    graph = immutable_graph(
        "data",
        rdf("fixture.ttl", '<urn:test:s> <urn:test:p> "exact" .'),
        identity={"release": "r1"},
        max_triples=100,
    )
    assert export_package((graph,), facts={}).graphs == (graph,)
    graphs = {
        "empty": (),
        "duplicate": (graph, graph),
        "bytes_changed": (replace(graph, content=b"changed"),),
    }[violation]
    with pytest.raises(IntegrityViolation) as failure:
        export_package(graphs, facts={})
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_export_loader_cannot_substitute_another_frozen_acceptance():
    record = accepted()
    loader = AsyncMock(return_value=record)
    service = ExportService(
        None,
        load_accepted=loader,
        destination=lambda _id, _scope: Sink(),
        bounded_executor=run_bounded,
    )
    scope = ThreadScope(project_id="engineering", owner_id="alice")
    assert await service._accepted(scope, reference(record)) is record
    loader.return_value = replace(
        record, accepted_revision=record.accepted_revision + 1
    )
    with pytest.raises(IntegrityViolation) as failure:
        await service._accepted(scope, reference(record))
    assert failure.value.code == "integrity_violation"


@pytest.mark.parametrize("violation", ["hash_mismatch", "invalid_stored_rdf"])
def test_export_rejects_broken_frozen_source_as_integrity_failure(violation):
    record = accepted()
    assert accepted_export_package(record).graphs
    content = b"not valid stored RDF"
    source = replace(record.abox, content=content)
    if violation == "invalid_stored_rdf":
        source = replace(source, sha256=hashlib.sha256(content).hexdigest())
    changed = replace(record, abox=source)
    with pytest.raises(IntegrityViolation) as failure:
        accepted_export_package(changed)
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_midway_export_failure_resumes_only_unwritten_graphs(monkeypatch):
    # Exercise the production journal; only its Mongo collection port is mocked.
    rows = {}
    collection = MagicMock()

    async def insert(row):
        if row["_id"] in rows:
            raise DuplicateKeyError("duplicate operation")
        rows[row["_id"]] = deepcopy(row)

    async def find(selector):
        row = rows.get(selector["_id"])
        if row is None or any(row.get(key) != value for key, value in selector.items()):
            return None
        return deepcopy(row)

    async def update(selector, change):
        row = rows.get(selector["_id"])
        if row is None:
            return SimpleNamespace(matched_count=0)
        for key, value in selector.items():
            if key == "progress.completed_graphs":
                if len(row["progress"]["completed_graphs"]) != value["$size"]:
                    return SimpleNamespace(matched_count=0)
            elif row.get(key) != value:
                return SimpleNamespace(matched_count=0)
        for key, value in change.get("$addToSet", {}).items():
            target = row["progress"][key.removeprefix("progress.")]
            if value not in target:
                target.append(value)
        for key, value in change.get("$set", {}).items():
            if key.startswith("progress."):
                row["progress"][key.removeprefix("progress.")] = value
            else:
                row[key] = value
        return SimpleNamespace(matched_count=1)

    collection.insert_one = AsyncMock(side_effect=insert)
    collection.find_one = AsyncMock(side_effect=find)
    collection.update_one = AsyncMock(side_effect=update)
    repository = ExportRepository({"export_operations": collection})
    record, sink = accepted(), Sink()
    package = accepted_export_package(record)
    names = [graph.descriptor.graph_iri for graph in package.graphs]
    midway = len(names) // 2
    replace_graph = sink.replace

    async def fail_before_write(graph):
        if graph.descriptor.graph_iri == names[midway]:
            raise TimeoutError("destination unavailable before graph write")
        await replace_graph(graph)

    monkeypatch.setattr(sink, "replace", fail_before_write)

    def service():
        return ExportService(
            repository,
            load_accepted=Loader(record),
            destination=lambda _id, _scope: sink,
            bounded_executor=run_bounded,
        )

    cmd = command(record)
    with pytest.raises(TimeoutError):
        await service().export(cmd)
    pending = await repository.progress(cmd.operation_id, cmd)
    assert pending.state == "pending"
    assert set(pending.completed_graphs) == set(names[:midway])
    assert set(sink.graphs) == set(names[:midway])
    assert not set(names[midway:]) & set(pending.completed_graphs)
    assert pending.cq_results == ()
    monkeypatch.setattr(sink, "replace", replace_graph)
    # A fresh service reconnects through the same persisted operation command.
    complete = await service().retry(cmd.operation_id, cmd)
    assert complete.state == "complete"
    assert set(complete.completed_graphs) == set(names)
    assert sink.writes == names
    assert set(sink.graphs) == set(names)
    assert await service().retry(cmd.operation_id, cmd) == complete
    assert sink.writes == names
