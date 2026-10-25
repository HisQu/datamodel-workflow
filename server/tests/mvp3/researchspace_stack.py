"""The round trip's view of the ResearchSpace stack `just rs-up` started: generated pages
and forms for a release, the store's own Graph Store, and the historian's browser.

The stack's QLever is written only by DMW's exporter and by `install.py` with the fictional
publisher token; a test write with that token stands for drift from outside DMW.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

import pyoxigraph

from dmw.kernel.config import CompanionAppDataSettings
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf_vocabularies import RDFS
from dmw.kernel.refs import VersionRef
from tests.api.companion_live import (
    RESEARCHSPACE_ORIGIN,
    Browser,
    companion_configuration,
    sign_in_to_researchspace,
)
from tests.content.corpus.test_corpus_lookup_routes import PASSWORD
from tests.mvp3.live_stack import HISTORIAN_EMAIL, LIVE_ENV

if TYPE_CHECKING:
    from tests.mvp3.live_stack import RoundTrip

ROOT: Final = Path(__file__).parents[3]
TOOL: Final = ROOT / "tools/researchspace-config"
OUTPUT: Final = ROOT / ".local/researchspace"
APP_ID: Final = "researchspace"
TARGET: Final = "researchspace-qlever"
PUBLISHER_TOKEN: Final = "fictional-rs-trial-token"  # noqa: S105 - fictional, local stack
SAVE_PATH: Final = "/form-persistence/sparql"


def companion_settings() -> str:
    """The companion tables for the DMW server: the gateway's token by its SHA-256 only."""
    token = (OUTPUT / "config/service-token").read_bytes().strip()
    return companion_configuration(hashlib.sha256(token).hexdigest())


def service_token() -> str:
    """The gateway's credential, for the test's own gateway-shaped retry (step 9)."""
    return (OUTPUT / "config/service-token").read_text(encoding="utf-8").strip()


def correction_settings(state: RoundTrip) -> CompanionAppDataSettings:
    return CompanionAppDataSettings(
        app_id=APP_ID,
        export_target=TARGET,
        correction_workflow=state.library_references["correct"],
        correction_step="correct",
    )


def store() -> str:
    return LIVE_ENV["DMW_TEST_QLEVER_URL"]


def store_query(sparql: str) -> list[dict[str, dict[str, str]]]:
    """Read the store directly with the publisher token."""
    request = urllib.request.Request(  # noqa: S310 - the flagged loopback store
        store(),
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


def store_update(update: str) -> None:
    """A write that did not come from DMW's exporter (drift)."""
    request = urllib.request.Request(  # noqa: S310 - the flagged loopback store
        store(),
        data=update.encode(),
        headers={
            "Content-Type": "application/sparql-update",
            "Authorization": f"Bearer {PUBLISHER_TOKEN}",
        },
    )
    with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310
        assert response.status in {200, 204}


def graph_triples(graph: str) -> int:
    rows = store_query(f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{graph}> {{ ?s ?p ?o }} }}")
    return int(rows[0]["n"]["value"])


def delete_graph(graph: str) -> None:
    request = urllib.request.Request(  # noqa: S310 - the flagged loopback store
        f"{store()}?graph={quote(graph, safe='')}",
        method="DELETE",
        headers={"Authorization": f"Bearer {PUBLISHER_TOKEN}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=300):  # noqa: S310
            pass
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise


def _tool(module: str, *args: str) -> str:
    return subprocess.run(  # noqa: S603 - the repository's reviewed tool, fixed arguments
        ["uv", "run", "--no-sync", "--directory", str(TOOL), "python", "-m", module, *args],  # noqa: S607
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _graph_quads(turtle: bytes, graph: str) -> bytes:
    """The project's shapes item as one named graph, in N-Quads."""
    name = pyoxigraph.NamedNode(graph)
    quads = [
        pyoxigraph.Quad(triple.subject, triple.predicate, triple.object, name)
        for triple in pyoxigraph.parse(turtle, format=pyoxigraph.RdfFormat.TURTLE)
    ]
    serialised = pyoxigraph.serialize(quads, format=pyoxigraph.RdfFormat.N_QUADS)
    assert serialised is not None
    return serialised


def generate_for_release(state: RoundTrip, number: int, *, label_predicate: str) -> int:
    """Generate ResearchSpace's pages and forms for dataset version `number` into the folder
    the stack mounts, then install the configuration graphs; the count installed.

    A DMW release carries the project's ontology modules but not its shapes (K-10), so the
    generator's input is the release package plus the reviewed shapes item at the same
    content version, named by its item-version IRI as model graphs are (ID-3)."""
    release = state.releases[number]
    iris = state.resources.knowledge.iris
    shapes = VersionRef.parse(state.shapes_reference)
    model_graph = iris.item_version(VersionRef.parse(state.ontology_reference)).value
    shapes_graph = iris.item_version(shapes).value
    turtle = state.client.get(
        f"/api/content/items/{state.shapes_reference}/file", headers=state.curator_headers
    )
    assert turtle.status_code == 200, turtle.text
    OUTPUT.mkdir(parents=True, exist_ok=True)
    release_file = OUTPUT / "round-trip-release.nq"
    release_file.write_bytes(
        release.package + _graph_quads(bytes(turtle.content or b""), shapes_graph)
    )
    labels = OUTPUT / "round-trip-labels.toml"
    labels.write_text(
        f'label_predicates = ["{RDFS["label"].value}", "{label_predicate}"]\n', encoding="utf-8"
    )
    _tool(
        "dmw_researchspace.generate",
        "--release",
        str(release_file),
        "--config",
        str(labels),
        "--model-graph",
        model_graph,
        "--shapes-graph",
        shapes_graph,
        "--publication",
        release.iri,
        "--dmw-origin",
        state.origin,
        "--output",
        str(OUTPUT),
    )
    coverage = json.loads((OUTPUT / "coverage.json").read_text(encoding="utf-8"))
    assert coverage, "the reviewed shapes give at least one form"
    return int(_tool("dmw_researchspace.install", str(OUTPUT)).strip())


def historian_browser() -> tuple[Browser, str]:
    """The historian's browser, signed in to ResearchSpace through DMW; and the app subject
    ResearchSpace's session names."""
    browser = Browser()
    subject = sign_in_to_researchspace(browser, HISTORIAN_EMAIL, PASSWORD)
    return browser, subject


def save_form(browser: Browser, marker: str, updates: list[str]) -> tuple[int, dict[str, object]]:
    """What a generated form sends on save: the updates as a JSON list, the publication as
    `graph` (ResearchSpace 4.1.0's `SparqlPersistence`). rs-gateway turns it into a capture."""
    status, _, body = browser.post(
        f"{RESEARCHSPACE_ORIGIN}{SAVE_PATH}?repository=default&graph={quote(marker, safe='')}",
        compact_json_text(updates).encode(),
        "application/json",
        {"Accept": "application/json", "Referer": f"{RESEARCHSPACE_ORIGIN}/resource/"},
    )
    answer: dict[str, object] = json.loads(body) if body else {}
    return status, answer


def replace_value(marker: str, subject: str, predicate: str, old: str, new: str) -> list[str]:
    return [
        f"DELETE DATA {{ GRAPH <{marker}> {{ <{subject}> <{predicate}> {old} . }} }}",
        f"INSERT DATA {{ GRAPH <{marker}> {{ <{subject}> <{predicate}> {new} . }} }}",
    ]
