"""Knowledge data over HTTP with every module real (M6): a fake connector annotates the
invented entry; module C hands the output to D with its recorded facts; only the label
list's curator accepts it; a dataset version freezes it; its package is the same bytes
every time and through its IRI; an export reaches a local Graph Store with provenance.
Fictional people, devices and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

from dmw.api.application import create_app
from tests.accounts.support import CREATOR_CURATES_NOTHING
from tests.api.account_signup import verify_and_approve
from tests.api.routes.threads.test_threads_routes import _started_turn, _tool
from tests.api.threads_setup import (
    SERVER_ORIGIN,
    ApiWorld,
    build_api_world,
    connected_connector,
    message,
    receive_until,
)
from tests.content.mongo_support import (
    KNOWLEDGE_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn
from tests.support import at, each, unused_local_port
from tests.threads.fictional_threads import finished_payload

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from httpx2 import Response
    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings

pytestmark = pytest.mark.mongo_integration

PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional
IRI_BASE: Final = "http://dmw.example.invalid/id"


@pytest.fixture
def stand_in() -> Iterator[GraphStoreStandIn]:
    with GraphStoreStandIn(unused_local_port(), token=None) as running:
        yield running


@pytest.fixture
def settings(tmp_path: Path, stand_in: GraphStoreStandIn) -> DmwSettings:
    return mongo_test_settings(
        tmp_path,
        database_prefix=KNOWLEDGE_TEST_DATABASE_PREFIX,
        extra_configuration=(
            "[threads]\n"
            f'[threads.connector_hub]\npublic_origin = "{SERVER_ORIGIN}"\n'
            f'[data.identifiers]\niri_base = "{IRI_BASE}"\n'
            "[data.exports]\nrequest_timeout_seconds = 5\n"
            "[[data.exports.targets]]\n"
            'id = "nrese-stand-in"\ntitle = "NRESE stand-in"\nkind = "graph_store"\n'
            f'endpoint = "{stand_in.endpoint}"\nbearer_token = ""\n'
            # Curators are assigned explicitly here: who may accept is the subject.
            f"{CREATOR_CURATES_NOTHING}"
        ),
    )


@pytest.fixture
def api_world(settings: DmwSettings) -> Iterator[ApiWorld]:
    try:
        with TestClient(create_app(settings)) as client:
            yield build_api_world(client)
    finally:
        drop_test_database(settings)


def _ok(response: Response, status: int = 200) -> dict[str, JsonValue]:
    assert response.status_code == status, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def _member(world: ApiWorld, email: str, membership: JsonValue) -> tuple[dict[str, str], str]:
    invitation = _ok(
        world.client.post(
            "/api/accounts/invitations",
            headers=world.headers,
            json={"email": email, "account_role": "member", "membership": membership},
        ),
        201,
    )
    _ok(
        world.client.post(
            "/api/accounts/invitations/acceptance",
            json={
                "acceptance_token": invitation["acceptance_token"],
                "password": PASSWORD,
                "display_name": "Fictional member",
            },
        ),
        201,
    )
    verify_and_approve(world.client, email, world.headers)
    session = _ok(
        world.client.post(
            "/api/accounts/sessions",
            json={"email": email, "password": PASSWORD, "transport": "bearer"},
        ),
        201,
    )
    return {"Authorization": f"Bearer {session['session_token']}"}, str(
        at(session, "session", "user", "id")
    )


def _annotated(world: ApiWorld) -> None:
    """The step runs on the fake connector, which submits two annotations and finishes."""
    with connected_connector(world) as connector:
        start = _started_turn(world, connector)
        token = str(at(start, "mcp", "token"))
        connector.send_text(
            message("turn.accepted", {"turn_id": start["turn_id"], "attempt": start["attempt"]})
        )
        submitted = _tool(
            world,
            token,
            "submit_annotations",
            {
                "annotations": [
                    {"segment_path": "head", "quote": "Ortwin Fabelmann", "label": "person"},
                    {"segment_path": "subentry.1", "quote": "Sonstwo", "label": "place"},
                ]
            },
        )
        assert submitted["isError"] is False, submitted
        connector.send_text(message("turn.finished", finished_payload(str(start["turn_id"]))))
        receive_until(connector, "turn.finished.ack")


def test_an_annotation_becomes_knowledge_data_that_only_its_curator_accepts(
    api_world: ApiWorld,
) -> None:
    world = api_world
    client = world.client
    _annotated(world)

    listed = _ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    (summary,) = each(listed, "items")
    assert at(summary, "state") == "proposed"
    assert at(summary, "statements") == 2
    thread_id, entry = str(at(summary, "source")).split("#")
    path = f"/api/knowledge-data/extractions/{thread_id}/{entry}"
    extraction = _ok(client.get(path, headers=world.headers))
    document = str(at(extraction, "facts", "document"))
    for statement in each(extraction, "statements"):
        assert str(at(statement, "segment")).startswith(f"{document}#")
        assert str(at(statement, "segment_iri")).startswith(f"{IRI_BASE}/items/")
    generation = at(extraction, "facts", "generation")
    assert at(generation, "route") == {"kind": "agent", "name": "fake", "requested_model": None}
    assert at(generation, "ran", "model") == "fake-model-a"
    assert at(generation, "step_key") == "annotate"
    assert at(extraction, "can_decide") is False

    accept: dict[str, JsonValue] = {"kind": "accept", "comment": ""}
    denied = client.post(f"{path}/decisions", headers=world.headers, json=accept)
    assert denied.status_code == 403, denied.text
    assert denied.json()["code"] == "permission_denied"
    administrator = str(
        at(_ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    )
    _ok(
        client.post(
            f"/api/projects/{world.project_id}/curators",
            headers=world.headers,
            json={"user_id": administrator, "item_kind": "label_list", "item_id": None},
        ),
        201,
    )
    accepted = _ok(client.post(f"{path}/decisions", headers=world.headers, json=accept))
    assert at(accepted, "state") == "accepted"
    assert at(accepted, "decisions", 0, "curator") == administrator

    reader, _ = _member(
        world, "bo.reader@example.invalid", {"project_id": world.project_id, "role": "reader"}
    )
    outsider, _ = _member(world, "cy.outsider@example.invalid", None)
    assert client.get(path, headers=reader).status_code == 200
    hidden = client.get(path, headers=outsider)
    assert (hidden.status_code, hidden.json()["code"]) == (404, "resource_not_found")
    metadata: dict[str, JsonValue] = {
        "title": "Fictional register people",
        "description": "Invented people and places.",
        "licence": "CC-BY-4.0",
        "keywords": ["fictional"],
    }
    refused = client.post(
        f"/api/projects/{world.project_id}/datasets", headers=reader, json=metadata
    )
    assert refused.status_code == 403, refused.text


def _curated(world: ApiWorld) -> tuple[str, str, dict[str, str]]:
    """An annotated, accepted result: its source, its route path, and a reader's headers."""
    client = world.client
    _annotated(world)
    listed = _ok(
        client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    source = str(at(listed, "items", 0, "source"))
    thread_id, entry = source.split("#")
    path = f"/api/knowledge-data/extractions/{thread_id}/{entry}"
    administrator = str(
        at(_ok(client.get("/api/accounts/sessions/current", headers=world.headers)), "user", "id")
    )
    _ok(
        client.post(
            f"/api/projects/{world.project_id}/curators",
            headers=world.headers,
            json={"user_id": administrator, "item_kind": "label_list", "item_id": None},
        ),
        201,
    )
    _ok(client.post(f"{path}/decisions", headers=world.headers, json={"kind": "accept"}))
    reader, _ = _member(
        world, "bo.reader@example.invalid", {"project_id": world.project_id, "role": "reader"}
    )
    return source, path, reader


def test_a_dataset_version_exports_the_same_bytes_with_provenance_everywhere(
    api_world: ApiWorld, stand_in: GraphStoreStandIn
) -> None:
    world = api_world
    client = world.client
    source, path, reader = _curated(world)
    extraction = _ok(client.get(path, headers=reader))
    metadata: dict[str, JsonValue] = {
        "title": "Fictional register people",
        "description": "Invented people and places.",
        "licence": "CC-BY-4.0",
        "keywords": ["fictional"],
    }
    dataset = _ok(
        client.post(
            f"/api/projects/{world.project_id}/datasets", headers=world.headers, json=metadata
        ),
        201,
    )
    versions = f"/api/datasets/{dataset['dataset_id']}/versions"
    version = _ok(
        client.post(
            versions,
            headers=world.headers,
            json={"members": [source], "expected_latest_version": 0},
        ),
        201,
    )
    stale = client.post(
        versions,
        headers=world.headers,
        json={"members": [source], "expected_latest_version": 0},
    )
    assert stale.json()["code"] == "dataset_version_conflict"
    # D4: the release was checked as a whole and its report is served with it.
    read = _ok(client.get(f"{versions}/1", headers=reader))
    assert read["checks"] == version["checks"]
    assert at(version, "checks", "status") == "pass"
    assert at(version, "checks", "members", 0, "status") == "no_instance_data"
    consistency = at(version, "checks", "consistency", "results", 0)
    assert (at(consistency, "kind"), at(consistency, "rule_set", "name")) == (
        "consistency",
        "OWL 2 RL subset",
    )
    listed = _ok(client.get(f"/api/datasets/{dataset['dataset_id']}", headers=reader))
    assert at(listed, "versions", 0, "checks_status") == "pass"
    package = client.get(f"{versions}/1/package", headers=reader)
    again = client.get(f"{versions}/1/package", headers=world.headers)
    assert package.status_code == 200, package.text
    assert package.headers["dmw-release-checks"] == "pass"
    assert package.headers["content-type"].startswith("application/n-quads")
    assert package.content == again.content
    assert package.headers["etag"] == f'"{version["package_digest"]}"'

    iri = str(version["iri"])
    assert iri == f"{IRI_BASE}/datasets/{dataset['dataset_id']}/versions/1"
    resolved = client.get(
        iri.removeprefix("http://dmw.example.invalid"),
        headers={**reader, "Accept": "application/n-quads"},
    )
    assert resolved.content == package.content
    described = _ok(
        client.get(
            str(at(extraction, "iri")).removeprefix("http://dmw.example.invalid"), headers=reader
        )
    )
    assert (described["kind"], described["api_path"]) == ("extraction_graph", path)

    targets = _ok(client.get("/api/knowledge-data/export-targets", headers=world.headers))
    assert [at(item, "target_id") for item in each(targets, "items")] == ["nrese-stand-in"]
    exported = _ok(
        client.post(
            f"{versions}/1/exports", headers=world.headers, json={"target_id": "nrese-stand-in"}
        ),
        201,
    )
    assert exported["state"] == "succeeded", exported
    assert len(stand_in.puts) == 4  # two graphs, metadata and the source graph (K-10)

    answer = _ok(
        client.post(
            f"/api/projects/{world.project_id}/knowledge-data/sparql",
            headers=reader,
            json={
                "query": "PREFIX prov: <http://www.w3.org/ns/prov#> "
                "SELECT ?data ?model WHERE { GRAPH ?p { ?data prov:wasGeneratedBy ?turn . "
                "?turn prov:wasAssociatedWith ?model } }"
            },
        )
    )
    assert any("fake-model-a" in str(at(row, 1)) for row in each(answer, "rows"))


def test_browser_iri_returns_contextual_view_while_machine_reads_stay_json(
    api_world: ApiWorld,
) -> None:
    # Spec: M3-9-C12 says explicit HTML navigation reaches the contextual DMW view.
    world = api_world
    _annotated(world)
    # Find the actual recorded result instead of assuming an entry number.
    listing = _ok(
        world.client.get(
            f"/api/projects/{world.project_id}/knowledge-data/extractions", headers=world.headers
        )
    )
    source = str(at(listing, "items", 0, "source"))
    thread, entry = source.split("#")
    path = f"/id/extractions/{thread}/{entry}"
    browser = world.client.get(
        path, headers={**world.headers, "Accept": "text/html"}, follow_redirects=False
    )
    assert browser.status_code == 303
    assert browser.headers["location"] == f"/data/extractions/{thread}/{entry}"
    machine = world.client.get(path, headers={**world.headers, "Accept": "application/json"})
    assert machine.status_code == 200
    assert machine.json()["kind"] == "extraction_graph"
    dataset = _ok(
        world.client.post(
            f"/api/projects/{world.project_id}/datasets",
            headers=world.headers,
            json={
                "title": "Fictional release",
                "description": "",
                "licence": "CC0",
                "keywords": [],
            },
        ),
        201,
    )
    dataset_id = str(dataset["dataset_id"])
    browser_dataset = world.client.get(
        f"/id/datasets/{dataset_id}",
        headers={**world.headers, "Accept": "text/html"},
        follow_redirects=False,
    )
    assert browser_dataset.headers["location"] == f"/data/datasets/{dataset_id}"

    extraction = _ok(
        world.client.get(f"/api/knowledge-data/extractions/{thread}/{entry}", headers=world.headers)
    )
    for reference, view in (
        (str(at(extraction, "facts", "document")), "sources"),
        (str(at(extraction, "facts", "label_list")), "items"),
    ):
        item, blob = reference.split("@")
        response = world.client.get(
            f"/id/items/{item}/versions/{blob}",
            headers={**world.headers, "Accept": "text/html,application/n-quads;q=0"},
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["location"] == f"/{view}/{item}%40{blob}"


def test_signed_out_html_iri_hands_off_to_login_and_machine_auth_stays_401(
    api_world: ApiWorld,
) -> None:
    # Spec C12: a missing session must preserve the browser destination through sign-in.
    world = api_world
    world.client.cookies.clear()
    path = f"/id/threads/{world.thread_id}"
    browser = world.client.get(path, headers={"Accept": "text/html"}, follow_redirects=False)
    assert browser.status_code == 303
    assert browser.headers["location"].startswith("/login?resolver_login=%2Fid%2Fthreads%2F")
    machine = world.client.get(path, headers={"Accept": "application/json"})
    assert machine.status_code == 401
    assert machine.json()["code"] == "authentication_required"


def test_a_version_made_before_release_checks_downloads_labelled_and_is_not_exported(
    api_world: ApiWorld, settings: DmwSettings
) -> None:
    """D4: a version stored without a check report stays valid and readable; both package
    routes, in both RDF formats, label it `unchecked` in the header and the file name, and
    sending it to a target is refused with nothing written. A checked one says `pass`."""
    world = api_world
    client = world.client
    source, _path, reader = _curated(world)
    dataset = _ok(
        client.post(
            f"/api/projects/{world.project_id}/datasets",
            headers=world.headers,
            json={"title": "Fictional", "description": "", "licence": "CC0-1.0", "keywords": []},
        ),
        201,
    )
    versions = f"/api/datasets/{dataset['dataset_id']}/versions"
    created = _ok(
        client.post(
            versions,
            headers=world.headers,
            json={"members": [source], "expected_latest_version": 0},
        ),
        201,
    )
    iri_path = str(created["iri"]).removeprefix("http://dmw.example.invalid")
    stem = f"{dataset['dataset_id']}-v1"
    assert _package_labels(client, versions, iri_path, reader) == {
        (route, extension): ("pass", f'attachment; filename="{stem}.{extension}"')
        for route in ("download", "iri")
        for extension in ("nq", "trig")
    }
    # As a version made before the release checks is stored: without a report.
    mongo: MongoClient[dict[str, object]] = MongoClient(
        settings.mongo.connection_url.get_secret_value()
    )
    with mongo:
        updated = mongo[settings.mongo.database_name]["data_dataset_versions"].update_one(
            {"number": 1}, {"$unset": {"version.checks": ""}}
        )
    assert updated.modified_count == 1

    labels = _package_labels(client, versions, iri_path, reader)
    exported = client.post(
        f"{versions}/1/exports", headers=world.headers, json={"target_id": "nrese-stand-in"}
    )

    assert labels == {
        (route, extension): ("unchecked", f'attachment; filename="{stem}-unchecked.{extension}"')
        for route in ("download", "iri")
        for extension in ("nq", "trig")
    }
    assert _ok(client.get(f"{versions}/1", headers=reader))["checks"] is None
    listed = _ok(client.get(f"/api/datasets/{dataset['dataset_id']}", headers=reader))
    assert at(listed, "versions", 0, "checks_status") is None
    assert (exported.status_code, exported.json()["code"]) == (409, "dataset_version_unchecked")
    assert _ok(client.get(f"{versions}/1/exports", headers=reader))["items"] == []


def _package_labels(
    client: TestClient, versions: str, iri_path: str, reader: dict[str, str]
) -> dict[tuple[str, str], tuple[str, str]]:
    """Release-check header and file name of version 1's package, by route and extension:
    the download route (`?format=`) and the version's IRI (`Accept`)."""
    labels: dict[tuple[str, str], tuple[str, str]] = {}
    for package_format, media_type, extension in (
        ("nquads", "application/n-quads", "nq"),
        ("trig", "application/trig", "trig"),
    ):
        for route, response in (
            (
                "download",
                client.get(f"{versions}/1/package?format={package_format}", headers=reader),
            ),
            ("iri", client.get(iri_path, headers={**reader, "Accept": media_type})),
        ):
            assert response.status_code == 200, response.text
            assert response.headers["content-type"].startswith(media_type)
            labels[route, extension] = (
                response.headers["dmw-release-checks"],
                response.headers["content-disposition"],
            )
    return labels
