"""A fictional world in a browser, for the checks that read what people see (P-I, F94).

`just check-visible-ids` runs this on a disposable MongoDB (`scripts/mongo_search.py run`): it
stages the invented register entry with accepted instance data through every real module, serves
the API and the web app's dev server on free local ports, runs `frontend/scripts/
check-visible-ids.mjs` over the main pages, and stops both. Fictional people, places and texts
only; never the owner's browser, configuration or data.

    python -m tests.e2e.visible_text_world [--shots <folder>] [--list]
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

import uvicorn
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.content.public.project import OntologyModuleContent
from dmw.kernel.json_forms import compact_json_text
from tests.api.routes.data.acceptance import add_acceptance_workflow, decide_in_review
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    _ok,
    accept_turn,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import at
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from tests.api.threads_setup import ApiWorld

FRONTEND: Final = Path(__file__).resolve().parents[3] / "frontend"
IRI_BASE: Final = "http://dmw.example.invalid/id"
EX: Final = FICTIONAL_NAMESPACE
MODEL: Final = (
    OntologyModuleContent(
        kind="ontology_module",
        name="Fictional register model",
        turtle=PREFIXES
        + """
ex:Event a owl:Class ; rdfs:label "Event"@en , "Ereignis"@de .
ex:Petition a owl:Class ; rdfs:subClassOf ex:Event ; rdfs:label "Petition"@en , "Supplik"@de .
ex:Person a owl:Class ; rdfs:label "Person"@en , "Person"@de .
ex:Place a owl:Class ; rdfs:label "Place"@en , "Ort"@de .
ex:petitioner a owl:ObjectProperty ; rdfs:domain ex:Petition ; rdfs:range ex:Person ;
    rdfs:label "petitioner"@en , "Bittsteller"@de .
ex:beneficeIn a owl:ObjectProperty ; rdfs:domain ex:Petition ; rdfs:range ex:Place ;
    rdfs:label "benefice in"@en , "Pfründe in"@de .
ex:outcome a owl:DatatypeProperty ; rdfs:domain ex:Petition ;
    rdfs:label "outcome"@en , "Ergebnis"@de .
""",
    ),
)
PREFIX_LINES: Final = (
    f"@prefix ex: <{EX}> .\n@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
)
STATEMENTS: Final = (
    ('entity:ortwin a ex:Person ; rdfs:label "Ortwin Fabelmann" .', "head", "Ortwin Fabelmann"),
    (
        "entity:petition a ex:Petition ; ex:petitioner entity:ortwin ; "
        'ex:beneficeIn entity:sonstwo ; ex:outcome "granted" .',
        "subentry.1",
        "Asks for a benefice",
    ),
    ("entity:sonstwo a ex:Place .", "subentry.1", "Sonstwo"),
)


def _stage(client: TestClient) -> tuple[ApiWorld, dict[str, str]]:
    """The entry with its statements accepted; the addresses of the pages that show them."""
    world = build_api_world(client, model=MODEL)
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        accept_turn(connector, start)
        submitted = _tool(
            world,
            str(at(start, "mcp", "token")),
            "submit_instance_data",
            {
                "prefixes": PREFIX_LINES,
                "statements": [
                    {"turtle": turtle, "evidence": [{"segment_path": path, "quote": words}]}
                    for turtle, path, words in STATEMENTS
                ],
            },
        )
        assert submitted["isError"] is False, submitted
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")
    headers = world.headers
    listed = _ok(
        client.get(f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=headers)
    )
    source = str(at(listed, "items", 0, "source"))
    administrator = str(
        at(_ok(client.get("/api/accounts/sessions/current", headers=headers)), "user", "id")
    )
    add_acceptance_workflow(client, headers, world.project_id, administrator)
    decide_in_review(client, headers, source)
    thread, entry = source.split("#")
    facts = at(
        _ok(client.get(f"/api/knowledge-data/extractions/{thread}/{entry}", headers=headers)),
        "facts",
    )
    commit = str(at(facts, "instance_data", "model")).split("@")[1]
    pages = {
        "documents": "/documents",
        "document": f"/documents/{quote(str(at(facts, 'document')), safe='@')}",
        "result": f"/data-model/instances/{thread}/{entry}",
        "data-model": "/data-model",
        "term": f"/data-model/{commit}/terms/{quote(f'{EX}Petition', safe='')}",
        "threads": "/threads",
        "thread": f"/threads/{world.thread_id}",
        "workflows": "/workflows",
        "reviews": "/reviews",
        "projects": "/projects",
        "profile-connectors": "/profile/connectors",
    }
    return world, pages


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _wait_for(url: str, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2):  # noqa: S310 - a local dev server
                return
        except OSError:
            time.sleep(0.5)
    message_text = f"{url} did not answer within {seconds:.0f} s"
    raise TimeoutError(message_text)


def main() -> int:
    options = sys.argv[1:]
    directory = Path(tempfile.mkdtemp(prefix="dmw-visible-ids-"))
    api_port, web_port = _free_port(), _free_port()
    web = f"http://127.0.0.1:{web_port}"
    settings = mongo_test_settings(
        directory,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
        ),
    )
    vite: subprocess.Popen[bytes] | None = None
    server: uvicorn.Server | None = None
    serving: threading.Thread | None = None
    try:
        with TestClient(create_app(settings)) as client:
            world, pages = _stage(client)
        # A fresh app over the same database serves the browser, with its own startup.
        threads = settings.threads
        served = settings.model_copy(
            update={
                "threads": threads.model_copy(
                    update={
                        "connector_hub": threads.connector_hub.model_copy(
                            update={"public_origin": web}
                        ),
                        "live_updates": threads.live_updates.model_copy(
                            update={"allowed_origins": (web,)}
                        ),
                    }
                )
            }
        )
        server = uvicorn.Server(
            uvicorn.Config(create_app(served), host="127.0.0.1", port=api_port, log_level="warning")
        )
        serving = threading.Thread(target=server.run, daemon=True)
        serving.start()
        while not server.started:
            time.sleep(0.1)
        node = shutil.which("node")
        assert node is not None, "Node.js runs the web app's dev server and the check"
        vite = subprocess.Popen(  # noqa: S603 - the checked-in dev server, local ports only
            [node, "node_modules/vite/bin/vite.js", "--port", str(web_port), "--strictPort"],
            cwd=FRONTEND,
            env={**os.environ, "DMW_DEV_SERVER_URL": f"http://127.0.0.1:{api_port}"},
        )
        _wait_for(web, 120)
        plan = directory / "plan.json"
        plan.write_text(
            compact_json_text({"cookie": world.cookie, "pages": list(pages.items())}),
            encoding="utf-8",
        )
        return subprocess.run(  # noqa: S603 - the checked-in check
            [node, "scripts/check-visible-ids.mjs", web, str(plan), *options],
            cwd=FRONTEND,
            check=False,
        ).returncode
    finally:
        if vite is not None:
            vite.terminate()
            vite.wait(timeout=30)
        if server is not None and serving is not None:
            # The app shuts down in its own thread before the database goes.
            server.should_exit = True
            serving.join(timeout=60)
        release_test_database(settings)
        shutil.rmtree(directory, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
