"""Opt-in local M3-6/M3-13 acceptance. Owns and removes the dmw-rs stack.

DMW_TEST_RESEARCHSPACE=1 DMW_TEST_MONGO_URL=<disposable Mongo> uv run pytest
tests/data/knowledge/test_real_researchspace.py -s
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import socket
import subprocess
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

import pytest
from pydantic import SecretStr

from dmw.data.knowledge.exporters.graph_store import GraphStoreExporter
from dmw.kernel.config import GraphStoreTargetSettings
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf import Iri, Literal, Quad, canonical_n_quads, canonical_trig
from tests.data.knowledge.test_real_exchange import release_package

if TYPE_CHECKING:
    from dmw.data.knowledge.exporters.ports import ExportPackage

ENABLED = os.environ.get("DMW_TEST_RESEARCHSPACE") == "1"
ROOT = Path(__file__).parents[4]
COMPOSE = ROOT / "compose.researchspace.yml"
TOOL = ROOT / "tools/researchspace-config"
OUTPUT = ROOT / ".local/researchspace"
BASE = "http://127.0.0.1:8000/id/fictional/"
STORE = "http://127.0.0.1:10216"
RS = "http://127.0.0.1:10217"
LABEL = "http://www.w3.org/2000/01/rdf-schema#label"
TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def command(*args: str) -> str:
    return subprocess.run(  # noqa: S603 - fixed local tools and owned compose project
        list(args),
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def request(url: str, body: bytes | None = None, media: str = "") -> bytes:
    headers = {"Accept": "application/sparql-results+json, application/json"}
    if url.endswith("/login"):
        headers["Accept"] = "text/html"
    if media:
        headers["Content-Type"] = media
    if url.startswith(RS + "/"):
        headers["Authorization"] = "Basic " + base64.b64encode(b"admin:admin").decode()
    else:
        headers["Authorization"] = "Bearer fictional-rs-trial-token"
    query = urllib.request.Request(url, data=body, headers=headers)  # noqa: S310
    with urllib.request.urlopen(query, timeout=300) as response:  # noqa: S310
        content: bytes = response.read()
        return content


def query(sparql: str, *, via_researchspace: bool = False) -> list[dict[str, dict[str, str]]]:
    answer = json.loads(
        request(
            RS + "/sparql" if via_researchspace else STORE,
            sparql.encode(),
            "application/sparql-query",
        )
    )
    result: list[dict[str, dict[str, str]]] = answer["results"]["bindings"]
    return result


async def ready() -> None:
    for _ in range(180):
        try:
            rows = await asyncio.to_thread(
                query, "SELECT (COUNT(*) AS ?n) WHERE {GRAPH ?g {?s ?p ?o}}"
            )
            await asyncio.to_thread(request, RS + "/login")
            if int(rows[0]["n"]["value"]) > 1000:
                return
        except (OSError, ValueError, KeyError):
            pass
        await asyncio.sleep(1)
    pytest.fail("ResearchSpace did not finish loading its default configuration")


def fixture_package(package: ExportPackage) -> ExportPackage:
    model = Iri(BASE + "model")
    entities = Iri(BASE + "entities")
    quads = (
        Quad(Iri(BASE + "Person"), Iri(TYPE), Iri("http://www.w3.org/2002/07/owl#Class"), model),
        Quad(Iri(BASE + "Person"), Iri(LABEL), Literal("Fictional person"), model),
        Quad(Iri(BASE + "Dataset"), Iri(TYPE), Iri("http://www.w3.org/2002/07/owl#Class"), model),
        Quad(Iri(BASE + "Dataset"), Iri(LABEL), Literal("Fictional dataset"), model),
        Quad(
            Iri("http://www.w3.org/ns/dcat#Dataset"),
            Iri(TYPE),
            Iri("http://www.w3.org/2002/07/owl#Class"),
            model,
        ),
        Quad(
            Iri("http://www.w3.org/ns/dcat#Dataset"), Iri(LABEL), Literal("Released dataset"), model
        ),
        Quad(Iri(BASE + "moonquill"), Iri(TYPE), Iri(BASE + "Person"), entities),
        Quad(Iri(BASE + "moonquill"), Iri(LABEL), Literal("Moonquill fictional person"), entities),
        Quad(Iri(BASE + "release"), Iri(TYPE), Iri(BASE + "Dataset"), entities),
        Quad(Iri(BASE + "release"), Iri(LABEL), Literal("Starledger fictional dataset"), entities),
    )
    graphs = dict(package.graphs)
    graphs[model] = tuple(q for q in quads if q.graph == model)
    graphs[entities] = tuple(q for q in quads if q.graph == entities)
    all_quads = tuple(q for values in graphs.values() for q in values)
    return replace(
        package, graphs=graphs, n_quads=canonical_n_quads(all_quads), trig=canonical_trig(all_quads)
    )


def require_unused_stack() -> None:
    existing = command(
        "docker",
        "ps",
        "-a",
        "--filter",
        "label=com.docker.compose.project=dmw-rs",
        "--format",
        "{{.Names}}",
    )
    assert not existing.strip(), "Stop the owned dmw-rs stack before this destructive opt-in test"
    volumes = command("docker", "volume", "ls", "--filter", "name=dmw-rs", "--format", "{{.Name}}")
    assert not volumes.strip(), (
        "Remove the owned dmw-rs volumes before this destructive opt-in test"
    )
    for port in (10216, 10217):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))


@pytest.mark.skipif(not ENABLED, reason="Set DMW_TEST_RESEARCHSPACE=1 for owned Docker stack")
async def test_real_researchspace_release(tmp_path: Path) -> None:
    require_unused_stack()
    package = fixture_package(await release_package(tmp_path))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    release = OUTPUT / "release.nq"
    release.write_bytes(package.n_quads)
    command(
        "uv",
        "run",
        "--no-sync",
        "--directory",
        str(TOOL),
        "python",
        "-m",
        "dmw_researchspace.generate",
        "--release",
        str(release),
        "--config",
        str(TOOL / "tests/fixtures/types.toml"),
        "--model-graph",
        BASE + "model",
        "--output",
        str(OUTPUT),
    )
    command(
        "uv",
        "run",
        "--no-sync",
        "--directory",
        str(TOOL),
        "python",
        "-m",
        "dmw_researchspace.prepare",
        str(OUTPUT),
        "--compose",
        str(COMPOSE),
    )
    compose = ("docker", "compose", "-f", str(COMPOSE))
    try:
        command(*compose, "up", "-d")
        await ready()
        installed = command(
            "uv",
            "run",
            "--no-sync",
            "--directory",
            str(TOOL),
            "python",
            "-m",
            "dmw_researchspace.install",
            str(OUTPUT),
        )
        exporter = GraphStoreExporter(
            GraphStoreTargetSettings(
                id="researchspace-qlever",
                title="Local QLever",
                kind="graph_store",
                endpoint=STORE,
                bearer_token=SecretStr("fictional-rs-trial-token"),
            ),
            timeout_seconds=300,
        )
        receipts = await exporter.export(package)
        assert len(receipts) >= 5
        # The actual server-rendered templates contain DMW backlinks and label queries.
        for local in ("Person", "moonquill"):
            iri = BASE + local
            page = request(RS + "/rest/template/html?iri=" + quote(iri, safe="")).decode()
            assert iri in page
            assert "Open in DMW" in page
            assert LABEL in page
            labels = json.loads(
                request(
                    RS + "/rest/data/rdf/utils/getLabelsForRdfValue"
                    "?repository=default&preferredLanguage=en",
                    compact_json_text([iri]).encode(),
                    "application/json",
                )
            )
            assert labels[iri] == (
                "Fictional person" if local == "Person" else "Moonquill fictional person"
            )
        # Both the keyword search and Finder use the rewritten query pattern. Execute
        # through ResearchSpace's repository endpoint, so this also checks the proxy.
        search_rows = []
        finder_rows = []
        for word, expected in (
            ("moonquill*", BASE + "moonquill"),
            ("starledger*", BASE + "release"),
            (
                "register*",
                next(
                    q.subject.value
                    for values in package.graphs.values()
                    for q in values
                    if q.predicate.value == "http://purl.org/dc/terms/title"
                ),
            ),
        ):
            search = (
                f"SELECT DISTINCT ?subject ?label WHERE {{ ?subject <{LABEL}>|"
                "<http://purl.org/dc/terms/title> ?label . "
                "?text <http://qlever.cs.uni-freiburg.de/builtin-functions/contains-word> "
                f'"{word}" ; '
                "<http://qlever.cs.uni-freiburg.de/builtin-functions/contains-entity> ?label . }"
            )
            for _ in range(90):
                rows = query(search, via_researchspace=True)
                if any(row["subject"]["value"] == expected for row in rows):
                    search_rows.append(len(rows))
                    finder = search.replace(
                        "WHERE {",
                        "WHERE { ?navigation a "
                        "<http://www.researchspace.org/resource/system/FinderNavigationItem> ; "
                        "<http://www.cidoc-crm.org/cidoc-crm/P67_refers_to> ?config . "
                        "?config <http://www.researchspace.org/pattern/system/"
                        "resource_configuration/resource_ontology_class> ?type . "
                        "?subject a ?type . ",
                        1,
                    )
                    found = query(finder, via_researchspace=True)
                    assert any(row["subject"]["value"] == expected for row in found)
                    finder_rows.append(len(found))
                    break
                await asyncio.sleep(1)
            else:
                pytest.fail(f"Text rebuild did not make {word} searchable")
        for receipt in receipts:
            count = query(
                f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{receipt.graph}> {{ ?s ?p ?o }} }}"
            )
            assert int(count[0]["n"]["value"]) == receipt.triples
        configurations = (
            "SELECT (COUNT(*) AS ?n) WHERE { ?s a "
            "<http://www.researchspace.org/resource/system/resource_configuration> }"
        )
        before = query(configurations)
        command(*compose, "restart", "qlever")
        await ready()
        assert query(configurations) == before
        stats = command(
            "docker",
            "stats",
            "--no-stream",
            "--format",
            "{{.Name}} {{.MemUsage}}",
            "dmw-rs-platform",
            "dmw-rs-qlever",
            "dmw-rs-qlever-proxy",
        )
        print(  # noqa: T201 - opt-in acceptance evidence
            compact_json_text(
                {
                    "graphs": len(receipts),
                    "quads": sum(r.triples for r in receipts),
                    "installed_config_graphs": int(installed.strip()),
                    "keyword_and_finder_rows": search_rows,
                    "finder_rows": finder_rows,
                    "persisted_resource_configurations": before,
                    "memory": stats,
                }
            )
        )
    finally:
        command(*compose, "down", "--volumes", "--remove-orphans")
        remaining = command(
            "docker",
            "volume",
            "ls",
            "--filter",
            "label=com.docker.compose.project=dmw-rs",
            "--format",
            "{{.Name}}",
        )
        assert not remaining.strip()
        assert not command(
            "docker",
            "ps",
            "-a",
            "--filter",
            "label=com.docker.compose.project=dmw-rs",
            "--format",
            "{{.Names}}",
        ).strip()
