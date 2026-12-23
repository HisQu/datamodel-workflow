"""Opt-in FR-DATA-4 acceptance against real, disposable engines; fictional data only.

URLs are Graph Store endpoints, not server roots. Restart is a separate opt-in for
the containers owned by compose.exchange.yml; never restart an arbitrary target.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

import pytest
from pydantic import BaseModel, Field, JsonValue, SecretStr

from dmw.data import DatasetId, PackageFormat, open_data_module
from dmw.data.knowledge.exporters.graph_store import GraphStoreExporter
from dmw.data.knowledge.graphs.packages import serialise_package
from dmw.kernel.config import GraphStoreTargetSettings
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.rdf_vocabularies import SCHEMA
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.curation_support import accepted_result, new_dataset, next_version
from tests.data.knowledge.test_datasets_and_exports import CURATOR, METADATA, _source
from tests.data.knowledge.test_release_context_and_guard import FakeModuleB

if TYPE_CHECKING:
    from dmw.data.knowledge.exporters.ports import DatasetExporter, ExportPackage

# One worker under pytest-xdist: these tests restart the engines they share.
pytestmark = [pytest.mark.asyncio, pytest.mark.xdist_group("exchange_stack")]
COMPOSE = Path(__file__).parents[4] / "compose.exchange.yml"
# Capture before the autouse environment-isolation fixture clears DMW_*.
EXCHANGE_ENV = {
    name: os.environ[name]
    for name in (
        "DMW_TEST_QLEVER_URL",
        "DMW_TEST_QLEVER_TOKEN",
        "DMW_TEST_NRESE_URL",
        "DMW_TEST_NRESE_TOKEN",
        "DMW_TEST_EXCHANGE_RESTART",
    )
    if name in os.environ
}


def endpoint_variable(engine: str) -> str:
    return f"DMW_TEST_{engine.upper()}_URL"


def endpoint(engine: str) -> str:
    variable = endpoint_variable(engine)
    url = EXCHANGE_ENV.get(variable)
    if not url:
        pytest.skip(f"Set {variable} to a disposable real {engine} Graph Store endpoint")
    return url


class ComposePublisher(BaseModel):
    host: str = Field(alias="URL")
    published_port: int = Field(alias="PublishedPort")


class ComposeContainer(BaseModel):
    publishers: list[ComposePublisher] | None = Field(default=None, alias="Publishers")


def owned_addresses(engine: str) -> set[tuple[str, int]]:
    """Loopback addresses that compose.exchange.yml's container for `engine` publishes, in the
    project COMPOSE_PROJECT_NAME names (the gate sets it per run), as Docker reports them."""
    listing = subprocess.run(  # noqa: S603 - argv built here, no shell
        ["docker", "compose", "-f", str(COMPOSE), "ps", "--format", "json", engine],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    containers = [
        ComposeContainer.model_validate_json(line) for line in listing.splitlines() if line.strip()
    ]
    return {
        (publisher.host, publisher.published_port)
        for container in containers
        for publisher in container.publishers or []
    }


class QueryBindings(BaseModel):
    bindings: list[dict[str, dict[str, str]]]


class QueryAnswer(BaseModel):
    results: QueryBindings


DRAFT_CHECK_PROTOCOL: Final = "store-check/1"
"""The draft-check contract DMW binds to (ADR-0049); never a client-named alias."""


class CheckCapabilities(BaseModel):
    protocols: list[str]
    build_id: str
    semantics: list[str]


def request_json(url: str, body: bytes | None = None, media: str = "") -> dict[str, JsonValue]:
    headers = {"Accept": "application/sparql-results+json, application/json"}
    if media:
        headers["Content-Type"] = media
    request = urllib.request.Request(url, data=body, headers=headers)  # noqa: S310
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        result: dict[str, JsonValue] = json.load(response)
    return result


def query_url(engine: str, url: str) -> str:
    return url.removesuffix("/data") + "/sparql" if engine == "nrese" else url


def query(engine: str, url: str, sparql: str) -> list[dict[str, dict[str, str]]]:
    answer = request_json(query_url(engine, url), sparql.encode(), "application/sparql-query")
    return QueryAnswer.model_validate(answer).results.bindings


def send_update(engine: str, url: str, update: str) -> None:
    request = urllib.request.Request(  # noqa: S310 - explicit disposable target
        query_url(engine, url),
        data=update.encode(),
        headers={"Content-Type": "application/sparql-update"},
    )
    token = EXCHANGE_ENV.get(f"DMW_TEST_{engine.upper()}_TOKEN", "")
    if token:
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        assert response.status in {200, 204}


async def release_package(tmp_path: Path) -> ExportPackage:
    settings = mongo_test_settings(tmp_path)
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: fictional.AT, store_directory=None
            ) as data,
        ):
            knowledge = data.knowledge
            knowledge.release_sources.attach(FakeModuleB())
            member = await accepted_result(knowledge, curator=CURATOR, output_entry=7)
            dataset = await new_dataset(
                knowledge, ProjectId.parse(fictional.PROJECT), METADATA, CURATOR
            )
            version = await next_version(
                knowledge,
                DatasetId.parse(dataset.dataset_id),
                members=[_source(member)],
                expected_latest_version=0,
                actor=CURATOR,
            )
            return await knowledge.datasets.export_package(version)
    finally:
        release_test_database(settings)


def graph_store_exporter(engine: str, url: str) -> DatasetExporter:
    """The exporter for `engine` at `url`; built again after a restart, which may publish the
    engine on another host port (the gate lets Docker pick it)."""
    return GraphStoreExporter(
        GraphStoreTargetSettings(
            id=engine,
            title=engine,
            kind="graph_store",
            endpoint=url,
            bearer_token=SecretStr(EXCHANGE_ENV.get(f"DMW_TEST_{engine.upper()}_TOKEN", "")),
        ),
        timeout_seconds=30,
    )


@pytest.mark.mongo_integration
@pytest.mark.parametrize("engine", ["qlever", "nrese"])
async def test_real_release_exchange(engine: str, tmp_path: Path) -> None:
    url = endpoint(engine)
    package = await release_package(tmp_path)
    exporter = graph_store_exporter(engine, url)
    first = await exporter.export(package)
    again = await exporter.export(package)
    assert [(r.graph, r.digest, r.triples) for r in first] == [
        (r.graph, r.digest, r.triples) for r in again
    ]
    # Two members' graphs, the metadata graph, a model graph and a source graph (K-10).
    assert len(first) == 5
    assert all(receipt.read_back is not None for receipt in first)
    text_rows = query(
        engine,
        url,
        "SELECT ?text WHERE { GRAPH ?g { ?s ?p ?text } "
        f"FILTER(STR(?p) = '{SCHEMA['text'].value}' && CONTAINS(?text, 'Elsewhy')) }}",
    )
    assert text_rows, "the source graph carries the document's text"
    # The guard's reference: what the target returns equals what DMW wrote, by value.
    held = await exporter.read_back([quads[0].graph for quads in package.graphs.values()])
    assert held == {r.graph: r.read_back for r in first}
    # Explicit GRAPH joins work regardless of the target's default-graph policy.
    assertion_graph = next(
        q.graph
        for quads in package.graphs.values()
        for q in quads
        if q.predicate.value == "http://www.w3.org/ns/oa#hasTarget"
    )
    provenance_query = """PREFIX oa: <http://www.w3.org/ns/oa#>
    PREFIX prov: <http://www.w3.org/ns/prov#>
    SELECT ?segment ?model WHERE {
      GRAPH ?g { ?annotation oa:hasTarget/oa:hasSource ?segment }
      GRAPH ?p { ?g prov:wasGeneratedBy ?turn .
        ?turn prov:qualifiedAssociation/prov:agent ?model .
        FILTER(CONTAINS(STR(?model), 'fictional-model-1')) }
    } ORDER BY ?segment ?model""".replace(
        "WHERE {", f"WHERE {{ VALUES ?g {{ <{assertion_graph.value}> }}", 1
    )
    rows = query(engine, url, provenance_query)
    assert len(rows) == 2
    if EXCHANGE_ENV.get("DMW_TEST_EXCHANGE_RESTART") == "1":
        target = urlsplit(url)
        assert (target.hostname, target.port) in owned_addresses(engine), (
            "Restart only the owned acceptance containers"
        )
        await asyncio.to_thread(
            subprocess.run,
            ["docker", "compose", "-f", str(COMPOSE), "restart", engine],
            check=True,
        )
        # The restarted container is published again, on a host port Docker may pick anew; the
        # later tests in this group read the engine's address through endpoint(), so it follows.
        [(host, port)] = {(host, port) for host, port in owned_addresses(engine) if port}
        url = target._replace(netloc=f"{host}:{port}").geturl()
        EXCHANGE_ENV[endpoint_variable(engine)] = url
        exporter = graph_store_exporter(engine, url)
        for _attempt in range(60):
            try:
                persisted = query(engine, url, provenance_query)
                break
            except (OSError, urllib.error.URLError):
                await asyncio.sleep(1)
        else:
            pytest.fail("Engine did not become ready after restart")
        assert persisted == rows
    for receipt in first:
        count = query(
            engine,
            url,
            f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{receipt.graph}> {{ ?s ?p ?o }} }}",
        )
        assert int(count[0]["n"]["value"]) == receipt.triples
    # Exercise replacement through the port with a changed graph, not an INSERT append.
    graph, quads = next(iter(package.graphs.items()))
    changed_graphs = dict(package.graphs)
    changed_graphs[graph] = quads[:1]
    changed_quads = tuple(q for quads in changed_graphs.values() for q in quads)
    changed = await exporter.export(
        replace(
            package,
            graphs=changed_graphs,
            n_quads=serialise_package(changed_quads, PackageFormat.N_QUADS),
            trig=serialise_package(changed_quads, PackageFormat.TRIG),
        )
    )
    receipt = next(r for r in changed if r.graph == graph.value)
    assert receipt.triples == 1
    count = query(
        engine, url, f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{graph.value}> {{ ?s ?p ?o }} }}"
    )
    assert int(count[0]["n"]["value"]) == 1
    await exporter.export(package)

    # Update is a separate API from Graph Store PUT. A re-export removes stale data.
    update = (
        f"INSERT DATA {{ GRAPH <{graph.value}> {{ "
        '<urn:fictional:probe> <urn:fictional:stale> "stale" } }'
    )
    send_update(engine, url, update)
    stale_query = f"SELECT ?s WHERE {{ GRAPH <{graph.value}> {{ ?s <urn:fictional:stale> ?o }} }}"
    assert len(query(engine, url, stale_query)) == 1
    await exporter.export(package)
    assert query(engine, url, stale_query) == []


async def test_nrese_isolated_reasoning_contract() -> None:
    url = endpoint("nrese").removesuffix("/dataset/data")
    capabilities = CheckCapabilities.model_validate(
        request_json(url + "/api/v1/draft-check/capabilities")
    )
    assert DRAFT_CHECK_PROTOCOL in capabilities.protocols
    schema = (
        "<urn:fictional:Impossible> <http://www.w3.org/2000/01/rdf-schema#subClassOf> "
        "<http://www.w3.org/2002/07/owl#Nothing> .\n"
    )
    inputs = {"data": "", "schema": schema, "shapes": "", "query": ""}
    payload = {
        "protocol": DRAFT_CHECK_PROTOCOL,
        "operation": "reasoning",
        "request_sha256": "a" * 64,
        "scope": {"fixture": "Q-79"},
        "build_id": capabilities.build_id,
        "semantics_id": capabilities.semantics[0],
        "profile": "owl2-rl",
        "input_hashes": {"@active_schema": hashlib.sha256(schema.encode()).hexdigest()},
        "limits": {"max_seconds": 5, "max_results": 100, "max_triples": 1000},
        "inputs": inputs,
    }
    result = request_json(
        url + "/api/v1/draft-check", compact_json_text(payload).encode(), "application/json"
    )
    assert result["terminal_status"] == "completed", result
    assert result["complete"] is True
    assert result["logical_consistent"] is True
    assert result["unsatisfiable_classes"] == ["urn:fictional:Impossible"]
    assert result["input_hashes"] == payload["input_hashes"]
    assert result["request_sha256"] == payload["request_sha256"]
    assert result["effective_limits"] == payload["limits"]
    assert result["semantics_id"] == payload["semantics_id"]
    assert result["build_id"] == payload["build_id"]
