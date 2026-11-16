"""A fictional world in a browser, for the checks that read what people see (P-I, F94).

`just check-visible-ids` runs this on a disposable MongoDB (`scripts/mongo_search.py run`): it
stages the invented register entry with accepted instance data through every real module, serves
the API and the web app's dev server on free local ports, runs `frontend/scripts/
check-visible-ids.mjs` over the main pages, its browser in a network namespace of its own
(`scripts/browser_namespace.py`, D3), and stops both. Fictional people, places and texts only;
never the owner's browser, configuration or data.

    python -m tests.e2e.visible_text_world [--shots <folder>] [--list]

`--sandbox-stage` only stages the world, for `just sandbox walk` (`tests/e2e/sandbox_seed.py`).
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

from dmw.accounts import ProjectRole
from dmw.api.application import create_app
from dmw.content.public.project import OntologyModuleContent
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient
from tests.api.library_extraction import pin_library, seed_library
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
from tests.e2e.library_project import library_workflows
from tests.e2e.sandbox_seed import (
    BRUNO,
    CLARA,
    KONRAD,
    STAGE_FLAG,
    Membership,
    Seed,
    administrator,
    approved_member,
    signed_in,
    staged_in_process,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings
    from tests.api.threads_setup import ApiWorld

FRONTEND: Final = Path(__file__).resolve().parents[3] / "frontend"
# Another job's Docker network or container on the host aborts a browser's loads (D3); this runs
# the check's browser where none of that reaches it, or says why it couldn't.
BROWSER_NAMESPACE: Final = FRONTEND.parent / "scripts" / "browser_namespace.py"
IRI_BASE: Final = "http://dmw.example.invalid/id"
RELEASE_FILE: Final = "release-the-knowledge-data"
"""The library's release Workflow, by its file's name."""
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
ex:Dispensation a owl:Class ; rdfs:subClassOf ex:Petition ;
    rdfs:label "Dispensation"@en , "Dispens"@de .
ex:vacantBy a owl:ObjectProperty ; rdfs:domain ex:Petition ; rdfs:range ex:Person ;
    rdfs:label "vacant by the death of"@en , "vakant durch Tod von"@de .
ex:heldWith a owl:ObjectProperty ; rdfs:domain ex:Dispensation ; rdfs:range ex:Place ;
    rdfs:label "held with a benefice in"@en , "zusammen mit einer Pfründe in"@de .
""",
    ),
)
PREFIX_LINES: Final = (
    f"@prefix ex: <{EX}> .\n@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
)
# An invented register entry the size of a real one: a head and three parts, the last one
# annotated but not modelled.
ENTRY: Final = (
    "Ortwin Fabelmann, cleric of the diocese of Nirgendwo.\n"
    "1. Asks for the parish church in Sonstwo, vacant by the death of Hiltrud Erdacht; granted.\n"
    "2. Asks for a dispensation to hold it with a canonry in Irgendwo; granted.\n"
    "3. Pays the annate for Sonstwo through the merchant Gero Ausgedacht."
)
# What each page shows once its content is there, in its tab's sidebar and page: a piece of this
# world's own fictional data, in no tab title and in either language. check-visible-ids.mjs waits
# for it, so a page that never showed its content fails by name instead of reading as one without
# raw IDs (the orchestrator, 1 Nov 2026, after batches 24 and 31).
SHOWS: Final = {
    "documents": "Fictional register",  # the corpus, build_api_world's
    "document": "cleric of the diocese of",  # ENTRY's head
    "result": "Hiltrud Erdacht",  # an accepted individual, STATEMENTS
    # The module's chip, which only a version holding the module shows; not a version number,
    # which shows on an empty page too.
    "data-model": "Fictional register model",  # MODEL's name
    "term": "Supplik",  # Petition's German label, MODEL
    "threads": "Fictional tool pipeline",  # the Workflow a run can start with
    "thread": "Extract instance data from the entry",  # the Run's step
    "workflows": "Fictional tool pipeline",
    "projects": "Fictional project",  # build_api_world's; the top bar is outside the tab
    "profile-connectors": "Fictional laptop",  # the connector, build_api_world's
}
STATEMENTS: Final = (
    ('entity:ortwin a ex:Person ; rdfs:label "Ortwin Fabelmann" .', "head", "Ortwin Fabelmann"),
    ('entity:nirgendwo a ex:Place ; rdfs:label "Nirgendwo" .', "head", "Nirgendwo"),
    (
        "entity:petition a ex:Petition ; ex:petitioner entity:ortwin ; "
        'ex:beneficeIn entity:sonstwo ; ex:vacantBy entity:hiltrud ; ex:outcome "granted" .',
        "subentry.1",
        "Asks for the parish church in Sonstwo",
    ),
    ('entity:sonstwo a ex:Place ; rdfs:label "Sonstwo" .', "subentry.1", "Sonstwo"),
    (
        'entity:hiltrud a ex:Person ; rdfs:label "Hiltrud Erdacht" .',
        "subentry.1",
        "Hiltrud Erdacht",
    ),
    (
        "entity:dispensation a ex:Dispensation ; ex:petitioner entity:ortwin ; "
        'ex:heldWith entity:irgendwo ; ex:outcome "granted" .',
        "subentry.2",
        "Asks for a dispensation",
    ),
    ('entity:irgendwo a ex:Place ; rdfs:label "Irgendwo" .', "subentry.2", "Irgendwo"),
)
# The merged annotation set on the entry: (label, the part's first words, the quote).
ANNOTATIONS: Final = (
    ("person", "Ortwin", "Ortwin Fabelmann"),
    ("place", "Ortwin", "Nirgendwo"),
    ("place", "1. ", "Sonstwo"),
    ("person", "1. ", "Hiltrud Erdacht"),
    ("place", "2. ", "Irgendwo"),
    ("place", "3. ", "Sonstwo"),
    ("person", "3. ", "Gero Ausgedacht"),
)
SEGMENT_PATHS: Final = {
    "Ortwin": "head",
    "1. ": "subentry.1",
    "2. ": "subentry.2",
    "3. ": "subentry.3",
}


def _merge(client: TestClient, world: ApiWorld, change_set_id: str, head: str) -> None:
    _ok(
        client.post(
            f"/api/content/change-sets/{change_set_id}/merge",
            json={"reviewed_head": head, "reason": "Fictional"},
            headers=world.headers,
        )
    )


def _merge_workflow(client: TestClient, world: ApiWorld) -> str:
    """A curator merges the change set build_api_world proposes, with the Workflow and MODEL, so
    the project's model versions hold the module the world's data is typed by, as the Data
    model page shows them; its Thread ran at that change set's head. Its label list."""
    listed = _ok(
        client.get(f"/api/projects/{world.project_id}/content/change-sets", headers=world.headers)
    )
    change_set_id = next(
        str(at(item, "change_set_id"))
        for item in each(listed)
        if at(item, "title") == "Add the fictional annotation Workflow"
    )
    view = _ok(client.get(f"/api/content/change-sets/{change_set_id}", headers=world.headers))
    _merge(client, world, change_set_id, str(at(view, "head")))
    return next(
        str(at(item, "new")) for item in each(view, "items") if at(item, "kind") == "label_list"
    )


def _merge_annotation_set(
    client: TestClient, world: ApiWorld, document: str, label_list: str
) -> None:
    """A curator's merged annotation set on the document, over the Workflow's label list."""
    annotations: list[dict[str, JsonValue]] = []
    for label, part, words in ANNOTATIONS:
        start = ENTRY.index(words, ENTRY.index(part))
        annotations.append(
            {
                "segment": f"{document}#{SEGMENT_PATHS[part]}",
                "start": start,
                "end": start + len(words),
                "quote": words,
                "label": label,
                "note": "",
            }
        )
    artifact = {
        "kind": "artifact",
        "name": "Annotations of 1/1",
        "media_type": "application/json",
        "schema": "dmw-annotation-set/1",
        "derived_from": [document],
        "content": {"document": document, "label_list": label_list, "annotations": annotations},
    }
    proposed = _ok(
        client.post(
            f"/api/projects/{world.project_id}/content/change-sets",
            json={
                "title": "Annotations of 1/1",
                "edits": [{"operation": "create", "content": artifact}],
            },
            headers=world.headers,
        ),
        201,
    )
    _merge(
        client, world, str(at(proposed, "change_set", "change_set_id")), str(at(proposed, "head"))
    )


def _stage(client: TestClient) -> tuple[ApiWorld, dict[str, str]]:
    """The entry with its annotations merged and its statements accepted; the addresses of the
    pages that show them."""
    world = build_api_world(client, model=MODEL, entry=ENTRY)
    label_list = _merge_workflow(client, world)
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
    _merge_annotation_set(client, world, str(at(facts, "document")), label_list)
    pages = {
        "documents": "/documents",
        "document": f"/documents/{quote(str(at(facts, 'document')), safe='@')}",
        "result": f"/data-model/instances/{thread}/{entry}",
        "data-model": "/data-model",
        "term": f"/data-model/{commit}/terms/{quote(f'{EX}Petition', safe='')}",
        "threads": "/threads",
        "thread": f"/threads/{world.thread_id}",
        "workflows": "/workflows",
        # No `/reviews`: that page went, the Threads list is the inbox (ADR-0031 D4), and the
        # address only redirects to the threads page above.
        "projects": "/projects",
        "profile-connectors": "/profile/connectors",
    }
    return world, pages


def release_workflow(world: ApiWorld) -> str:
    """The project pins the seeded fictional library (`seed_library`, its current items) and
    names its "Release the knowledge data", so a release can start beside the world's data
    model and accepted results; that Workflow's reference. The sandbox's own server installs
    the shipped library only minutes after it starts (its history replay), after a walk ends."""
    library = seed_library(world)
    (release,) = (item for item, name in library_workflows().items() if name == RELEASE_FILE)
    pin_library(world, library, (), workflows=[release])
    api = signed_in(DmwApiClient(TestClientTransport(world.client)), administrator(world))
    reference = api.item_reference(library, release)
    assert reference is not None, release
    return reference


def _sandbox_seed(client: TestClient) -> Seed:
    """The world for `just sandbox walk`, with Konrad, a historian who contributes to its project:
    the person the regest page is for, to whom the fictional project is the only one, chosen;
    and for the release step, the library's release Workflow (`release_workflow`), Bruno, who
    administers the project and may release, and Clara, who reads it."""
    world, pages = _stage(client)
    release_workflow(world)
    admin = signed_in(DmwApiClient(TestClientTransport(client)), administrator(world))
    konrad = approved_member(admin, KONRAD, Membership(world.project_id, ProjectRole.CONTRIBUTOR))
    bruno = approved_member(
        admin, BRUNO, Membership(world.project_id, ProjectRole.PROJECT_ADMINISTRATOR)
    )
    clara = approved_member(admin, CLARA, Membership(world.project_id, ProjectRole.READER))
    # The annotation set's own page shows the span view outside Documents; walks only, since the
    # visible-ids check's pages are the main pages.
    document_id = pages["document"].removeprefix("/documents/").split("@")[0]
    sets = _ok(
        client.get(
            f"/api/projects/{world.project_id}/content/documents/{document_id}/annotation-sets",
            headers=world.headers,
        )
    )
    annotation_set = f"/items/{quote(str(at(sets, 'items', 0, 'reference')), safe='@')}"
    walked = {**pages, "annotation-set": annotation_set}
    people = {"administrator": administrator(world), "historian": konrad}
    return Seed({**people, "releaser": bruno, "reader": clara}, walked)


def world_settings(directory: Path) -> DmwSettings:
    """A disposable test database's settings, with the connector hub and the identifiers the
    world stages with."""
    return mongo_test_settings(
        directory,
        extra_configuration=(
            f'[threads]\n[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
        ),
    )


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
    settings = world_settings(directory)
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
            compact_json_text(
                {
                    "cookie": world.cookie,
                    "pages": [[name, path, SHOWS[name]] for name, path in pages.items()],
                }
            ),
            encoding="utf-8",
        )
        return subprocess.run(  # noqa: S603 - the checked-in check
            [
                sys.executable,
                str(BROWSER_NAMESPACE),
                "run",
                "--port",
                str(web_port),
                "--",
                node,
                "scripts/check-visible-ids.mjs",
                web,
                str(plan),
                *options,
            ],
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
    sys.exit(staged_in_process(_sandbox_seed) if sys.argv[1:] == [STAGE_FLAG] else main())
