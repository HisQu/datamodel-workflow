"""Opt-in local M3-6/M3-13 acceptance on the stack `just rs-up` started; it never starts
or stops Docker. A fictional historian signs in through DMW (Hydra, ADR-0024) and reads
ResearchSpace through rs-gateway on port 10217, as a browser does; there is no local
ResearchSpace account.

just rs-up
DMW_TEST_RESEARCHSPACE=1 DMW_TEST_MONGO_URL=<disposable Mongo> uv run pytest
tests/data/knowledge/test_real_researchspace.py -s

`DMW_TEST_RESEARCHSPACE_RESTART=1` also restarts the stack's QLever and checks that the
configuration persists. The test removes the graphs it pushed; `just rs-down` removes the
stack and its volumes.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import socket
import subprocess
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

import pytest
from pydantic import SecretStr

from dmw.accounts import build_accounts_module
from dmw.data.knowledge.exporters.graph_store import GraphStoreExporter
from dmw.kernel.config import GraphStoreTargetSettings
from dmw.kernel.events import EventBus
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.rdf import Iri, Literal, Quad, canonical_n_quads, canonical_trig
from tests.accounts.support import (
    PASSWORD,
    TEST_CURATABLE_ITEM_KINDS,
    ControlledClock,
    accounts_test_settings,
    invite_and_accept,
    set_up_administrator,
)
from tests.api.companion_live import (
    DMW_PORT,
    RESEARCHSPACE_ORIGIN,
    Browser,
    companion_configuration,
    researchspace_query,
    serve_dmw,
    sign_in_to_researchspace,
)
from tests.data.knowledge.test_real_exchange import release_package
from tests.mongo_databases import leased_database
from tests.support import ROOMY_DATA_VOLUME

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.exports import GraphReceipt
    from dmw.data.knowledge.exporters.ports import ExportPackage

ENABLED: Final = os.environ.get("DMW_TEST_RESEARCHSPACE") == "1"
RESTART: Final = os.environ.get("DMW_TEST_RESEARCHSPACE_RESTART") == "1"
ROOT: Final = Path(__file__).parents[4]
COMPOSE: Final = ROOT / "compose.researchspace.yml"
TOOL: Final = ROOT / "tools/researchspace-config"
OUTPUT: Final = ROOT / ".local/researchspace"
BASE: Final = "http://127.0.0.1:8000/id/fictional/"
STORE: Final = "http://127.0.0.1:10216"
PUBLISHER_TOKEN: Final = "fictional-rs-trial-token"  # noqa: S105 - fictional, local stack
LABEL: Final = "http://www.w3.org/2000/01/rdf-schema#label"
TYPE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
OWL_CLASS: Final = "http://www.w3.org/2002/07/owl#Class"
pytestmark = [
    pytest.mark.mongo_integration,
    pytest.mark.asyncio,
    pytest.mark.skipif(not ENABLED, reason="set DMW_TEST_RESEARCHSPACE=1 after `just rs-up`"),
]


def command(*args: str) -> str:
    return subprocess.run(  # noqa: S603 - fixed local tools and the owned compose project
        list(args), cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout


def researchspace_tool(module: str, *args: str) -> str:
    return command(
        "uv", "run", "--no-sync", "--directory", str(TOOL), "python", "-m", module, *args
    )


def store_query(sparql: str) -> list[dict[str, dict[str, str]]]:
    """Read QLever directly with the publisher token (DMW's exporter's credential)."""
    request = urllib.request.Request(
        STORE,
        data=sparql.encode(),
        headers={
            "Accept": "application/sparql-results+json",
            "Content-Type": "application/sparql-query",
            "Authorization": f"Bearer {PUBLISHER_TOKEN}",
        },
    )
    with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310
        rows: list[dict[str, dict[str, str]]] = json.load(response)["results"]["bindings"]
    return rows


def delete_graph(graph: str) -> None:
    request = urllib.request.Request(  # noqa: S310 - fixed loopback store
        f"{STORE}?graph={quote(graph, safe='')}",
        method="DELETE",
        headers={"Authorization": f"Bearer {PUBLISHER_TOKEN}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=300):  # noqa: S310
            pass
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise


async def require_stack() -> None:
    """The stack is up (store answers, gateway answers) and port 8086 is free for DMW."""
    for _ in range(180):
        try:
            rows = await asyncio.to_thread(
                store_query, "SELECT (COUNT(*) AS ?n) WHERE {GRAPH ?g {?s ?p ?o}}"
            )
            if int(rows[0]["n"]["value"]) > 1000:
                break
        except (OSError, ValueError, KeyError):
            pass
        await asyncio.sleep(1)
    else:
        pytest.fail("No ready ResearchSpace stack on 10216/10217: start it with `just rs-up`")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", DMW_PORT))


def fixture_package(package: ExportPackage) -> ExportPackage:
    model = Iri(BASE + "model")
    entities = Iri(BASE + "entities")
    quads = (
        Quad(Iri(BASE + "Person"), Iri(TYPE), Iri(OWL_CLASS), model),
        Quad(Iri(BASE + "Person"), Iri(LABEL), Literal("Fictional person"), model),
        Quad(Iri(BASE + "Dataset"), Iri(TYPE), Iri(OWL_CLASS), model),
        Quad(Iri(BASE + "Dataset"), Iri(LABEL), Literal("Fictional dataset"), model),
        Quad(Iri("http://www.w3.org/ns/dcat#Dataset"), Iri(TYPE), Iri(OWL_CLASS), model),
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


def generate_and_install(package: ExportPackage) -> int:
    """Generate pages and Finder entries for the fixture model graph into the folder the
    stack mounts, and install the configuration graphs; the count of installed graphs."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    release = OUTPUT / "release.nq"
    release.write_bytes(package.n_quads)
    researchspace_tool(
        "dmw_researchspace.generate",
        "--release",
        str(release),
        "--config",
        str(TOOL / "tests/fixtures/types.toml"),
        "--model-graph",
        BASE + "model",
        "--publication",
        BASE + "publication/v1",
        "--output",
        str(OUTPUT),
    )
    return int(researchspace_tool("dmw_researchspace.install", str(OUTPUT)).strip())


def text_search(word: str) -> str:
    return (
        f"SELECT DISTINCT ?subject ?label WHERE {{ ?subject <{LABEL}>|"
        "<http://purl.org/dc/terms/title> ?label . "
        "?text <http://qlever.cs.uni-freiburg.de/builtin-functions/contains-word> "
        f'"{word}" ; '
        "<http://qlever.cs.uni-freiburg.de/builtin-functions/contains-entity> ?label . }"
    )


def finder_search(word: str) -> str:
    return text_search(word).replace(
        "WHERE {",
        "WHERE { ?navigation a "
        "<http://www.researchspace.org/resource/system/FinderNavigationItem> ; "
        "<http://www.cidoc-crm.org/cidoc-crm/P67_refers_to> ?config . "
        "?config <http://www.researchspace.org/pattern/system/"
        "resource_configuration/resource_ontology_class> ?type . "
        "?subject a ?type . ",
        1,
    )


async def check_search(browser: Browser, package: ExportPackage) -> tuple[list[int], list[int]]:
    """Keyword search and the Finder's join, through ResearchSpace as the historian."""
    title = next(
        q.subject.value
        for values in package.graphs.values()
        for q in values
        if q.predicate.value == "http://purl.org/dc/terms/title"
    )
    search_rows, finder_rows = [], []
    for word, expected in (
        ("moonquill*", BASE + "moonquill"),
        ("starledger*", BASE + "release"),
        ("register*", title),
    ):
        for _ in range(90):
            rows = researchspace_query(browser, text_search(word))
            if any(row["subject"]["value"] == expected for row in rows):
                found = researchspace_query(browser, finder_search(word))
                assert any(row["subject"]["value"] == expected for row in found)
                search_rows.append(len(rows))
                finder_rows.append(len(found))
                break
            await asyncio.sleep(1)
        else:
            pytest.fail(f"Text rebuild did not make {word} searchable")
    return search_rows, finder_rows


def check_pages_and_labels(browser: Browser) -> None:
    """Server-rendered templates carry the DMW backlinks; ResearchSpace resolves labels."""
    for local, expected_label in (
        ("Person", "Fictional person"),
        ("moonquill", "Moonquill fictional person"),
    ):
        iri = BASE + local
        status, _, page = browser.get(
            f"{RESEARCHSPACE_ORIGIN}/rest/template/html?iri={quote(iri, safe='')}"
        )
        assert status == 200, (status, page[:300])
        text = page.decode()
        assert iri in text
        assert "Open in DMW" in text
        assert LABEL in text
        status, _, body = browser.post(
            f"{RESEARCHSPACE_ORIGIN}/rest/data/rdf/utils/getLabelsForRdfValue"
            "?repository=default&preferredLanguage=en",
            compact_json_text([iri]).encode(),
            "application/json",
            {"Accept": "application/json"},
        )
        assert status == 200, (status, body[:300])
        assert json.loads(body)[iri] == expected_label


async def restart_store_and_compare() -> int:
    """Opt-in: restart only the stack's QLever and compare the resource configurations."""
    configurations = (
        "SELECT (COUNT(*) AS ?n) WHERE { ?s a "
        "<http://www.researchspace.org/resource/system/resource_configuration> }"
    )
    before = store_query(configurations)
    command("docker", "compose", "-f", str(COMPOSE), "restart", "qlever")
    await require_stack_after_restart()
    assert store_query(configurations) == before
    return int(before[0]["n"]["value"])


async def require_stack_after_restart() -> None:
    for _ in range(180):
        try:
            await asyncio.to_thread(store_query, "ASK { ?s ?p ?o }")
        except (OSError, ValueError, KeyError):
            await asyncio.sleep(1)
        else:
            return
    pytest.fail("QLever did not come back after its restart")


def assert_receipts_held(receipts: Sequence[GraphReceipt]) -> None:
    for receipt in receipts:
        count = store_query(
            f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{receipt.graph}> {{ ?s ?p ?o }} }}"
        )
        assert int(count[0]["n"]["value"]) == receipt.triples


async def test_real_researchspace_release_as_a_signed_in_historian(tmp_path: Path) -> None:
    await require_stack()
    package = fixture_package(await release_package(tmp_path))
    installed = await asyncio.to_thread(generate_and_install, package)
    exporter = GraphStoreExporter(
        GraphStoreTargetSettings(
            id="researchspace-qlever",
            title="Local QLever",
            kind="graph_store",
            endpoint=STORE,
            bearer_token=SecretStr(PUBLISHER_TOKEN),
        ),
        timeout_seconds=300,
    )
    receipts = await exporter.export(package)
    try:
        assert len(receipts) >= 5
        token = (OUTPUT / "config/service-token").read_bytes().strip()
        (tmp_path / "dmw").mkdir()
        with leased_database() as database_name:
            settings = accounts_test_settings(
                tmp_path / "dmw",
                database_name=database_name,
                extra_configuration=companion_configuration(hashlib.sha256(token).hexdigest()),
            )
            async with open_mongo_database_connection(settings.mongo) as connection:
                accounts = build_accounts_module(
                    connection,
                    settings.accounts,
                    connector_hub=settings.threads.connector_hub,
                    clock=ControlledClock(),
                    events=EventBus(),
                    curatable_item_kinds=TEST_CURATABLE_ITEM_KINDS,
                    data_volume=ROOMY_DATA_VOLUME,
                )
                await accounts.ensure_storage_ready()
                administrator = await set_up_administrator(accounts)
                historian = await invite_and_accept(accounts, administrator, "hanna.historian")
                with serve_dmw(settings):
                    browser = Browser()
                    subject = await asyncio.to_thread(
                        sign_in_to_researchspace,
                        browser,
                        historian.email.normalised,
                        PASSWORD.plaintext,
                    )
                    await asyncio.to_thread(check_pages_and_labels, browser)
                    search_rows, finder_rows = await check_search(browser, package)
                    # The historian's session cannot write a published graph (CP-7).
                    status, _, _ = browser.post(
                        f"{RESEARCHSPACE_ORIGIN}/sparql",
                        (
                            f"INSERT DATA {{ GRAPH <{BASE}entities> "
                            f'{{ <{BASE}moonquill> <{LABEL}> "x" }} }}'
                        ).encode(),
                        "application/sparql-update",
                    )
                    assert status in {401, 403}
        assert_receipts_held(receipts)
        persisted = await restart_store_and_compare() if RESTART else None
        stats = command(
            "docker",
            "stats",
            "--no-stream",
            "--format",
            "{{.Name}} {{.MemUsage}}",
            "dmw-rs-platform",
            "dmw-rs-qlever",
            "dmw-rs-gateway",
            "dmw-rs-hydra",
            "dmw-rs-hydra-db",
        )
        print(  # noqa: T201 - opt-in acceptance evidence
            compact_json_text(
                {
                    "graphs": len(receipts),
                    "quads": sum(r.triples for r in receipts),
                    "installed_config_graphs": installed,
                    "historian_subject_length": len(subject),
                    "keyword_rows": search_rows,
                    "finder_rows": finder_rows,
                    "persisted_resource_configurations": persisted,
                    "memory": stats.splitlines(),
                }
            )
        )
    finally:
        for receipt in receipts:
            delete_graph(receipt.graph)
