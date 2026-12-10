"""Dataset versions over HTTP (K-5, K-7, D4): a version freezes an accepted result; its
package is the same bytes every time, through the download route and its IRI, labelled with
its release checks; an export reaches a local Graph Store with provenance; a version made
before the release checks downloads labelled and is not exported. Fictional data only."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import pytest
from pymongo import MongoClient

from tests.api.routes.data.knowledge_world import IRI_BASE, curated, ok
from tests.support import at, each

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.kernel.config import DmwSettings
    from tests.api.threads_setup import ApiWorld
    from tests.data.knowledge.graph_store_stand_in import GraphStoreStandIn

pytestmark = pytest.mark.mongo_integration


def test_a_dataset_version_exports_the_same_bytes_with_provenance_everywhere(
    api_world: ApiWorld, stand_in: GraphStoreStandIn
) -> None:
    world = api_world
    client = world.client
    source, path, reader = curated(world)
    extraction = ok(client.get(path, headers=reader))
    metadata: dict[str, JsonValue] = {
        "title": "Fictional register people",
        "description": "Invented people and places.",
        "licence": "CC-BY-4.0",
        "keywords": ["fictional"],
    }
    releases = f"/api/projects/{world.project_id}/releases"
    release: dict[str, JsonValue] = {
        "metadata": metadata,
        "members": [source],
        "expected_latest_version": 0,
    }
    dataset = ok(client.post(releases, headers=world.headers, json=release), 201)
    versions = f"/api/datasets/{dataset['dataset_id']}/versions"
    version = ok(client.get(f"{versions}/1", headers=world.headers))
    stale = client.post(
        releases, headers=world.headers, json={**release, "expected_latest_version": 3}
    )
    assert stale.json()["code"] == "dataset_version_conflict"
    # D4: the release was checked as a whole and its report is served with it.
    read = ok(client.get(f"{versions}/1", headers=reader))
    assert read["checks"] == version["checks"]
    assert at(version, "checks", "status") == "pass"
    assert at(version, "checks", "members", 0, "status") == "no_instance_data"
    consistency = at(version, "checks", "consistency", "results", 0)
    assert (at(consistency, "kind"), at(consistency, "rule_set", "name")) == (
        "consistency",
        "OWL 2 RL subset",
    )
    listed = ok(client.get(f"/api/datasets/{dataset['dataset_id']}", headers=reader))
    assert at(listed, "versions", 0, "checks_status") == "pass"
    package = client.get(f"{versions}/1/package", headers=reader)
    again = client.get(f"{versions}/1/package", headers=world.headers)
    assert package.status_code == 200, package.text
    assert package.headers["dmw-release-checks"] == "pass"
    assert package.headers["content-type"].startswith("application/n-quads")
    assert package.content == again.content
    assert package.headers["etag"] == f'"{version["package_digest"]}"'
    # Spec: Sol re-check 4 (session isolation, 30 Nov): a project's package is asked for again
    # every time, so a kept copy never skips the session check.
    assert package.headers["cache-control"] == "private, no-cache"

    iri = str(version["iri"])
    assert iri == f"{IRI_BASE}/datasets/{dataset['dataset_id']}/versions/1"
    resolved = client.get(
        iri.removeprefix("http://dmw.example.invalid"),
        headers={**reader, "Accept": "application/n-quads"},
    )
    assert resolved.content == package.content
    _standard_publications(client, reader, str(dataset["dataset_id"]), version, package.content)
    described = ok(
        client.get(
            str(at(extraction, "iri")).removeprefix("http://dmw.example.invalid"), headers=reader
        )
    )
    assert (described["kind"], described["api_path"]) == ("extraction_graph", path)

    exported = ok(
        client.post(
            f"{versions}/1/exports", headers=world.headers, json={"target_id": "nrese-stand-in"}
        ),
        201,
    )
    assert exported["state"] == "succeeded", exported
    assert len(stand_in.puts) == 4  # two graphs, metadata and the source graph (K-10)

    answer = ok(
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


def _standard_publications(
    client: TestClient,
    reader: dict[str, str],
    dataset_id: str,
    version: dict[str, JsonValue],
    package: bytes,
) -> None:
    """The DCAT catalogue (F38) and the nanopublication export of a released version, through
    their routes and IRIs; the package keeps its bytes."""
    versions = f"/api/datasets/{dataset_id}/versions"
    iri = str(version["iri"])
    # F38: the catalogue beside the package names the stored digest as the package's
    # checksum, through its route and the dataset's IRI; the package keeps its bytes.
    catalogue = client.get(f"/api/datasets/{dataset_id}/catalogue", headers=reader)
    assert catalogue.status_code == 200, catalogue.text
    checksum = str(version["package_digest"]).removeprefix("sha256:")
    assert f'"{checksum}"^^<http://www.w3.org/2001/XMLSchema#hexBinary>'.encode() in (
        catalogue.content
    )
    by_iri = client.get(
        iri.removeprefix("http://dmw.example.invalid").rsplit("/versions/", 1)[0],
        headers={**reader, "Accept": "application/n-quads"},
    )
    assert by_iri.content == catalogue.content
    # Option (a) of the nanopublication investigation: the accepted result as a nanopublication
    # with its index, the same bytes every time, through its route and its IRI, listed in the
    # catalogue with its own checksum.
    nanopublications = client.get(f"{versions}/1/nanopublications", headers=reader)
    assert nanopublications.status_code == 200, nanopublications.text
    assert nanopublications.headers["content-type"].startswith("application/trig")
    assert nanopublications.headers["dmw-left-out-without-statements"] == "0"
    assert b"<http://www.nanopub.org/nschema#Nanopublication>" in nanopublications.content
    again_exported = client.get(f"{versions}/1/nanopublications", headers=reader)
    assert again_exported.content == nanopublications.content
    export_digest = nanopublications.headers["etag"].strip('"').removeprefix("sha256:")
    assert (
        export_digest.encode()
        in client.get(f"/api/datasets/{dataset_id}/catalogue", headers=reader).content
    )
    by_export_iri = client.get(
        f"{iri.removeprefix('http://dmw.example.invalid')}/nanopublications",
        headers={**reader, "Accept": "application/trig"},
    )
    assert by_export_iri.content == nanopublications.content
    assert client.get(f"{versions}/1/package", headers=reader).content == package


def test_a_version_made_before_release_checks_downloads_labelled_and_is_not_exported(
    api_world: ApiWorld, settings: DmwSettings
) -> None:
    """D4: a version stored without a check report stays valid and readable; both package
    routes, in both RDF formats, label it `unchecked` in the header and the file name, and
    sending it to a target is refused with nothing written. A checked one says `pass`."""
    world = api_world
    client = world.client
    source, _path, reader = curated(world)
    dataset = ok(
        client.post(
            f"/api/projects/{world.project_id}/releases",
            headers=world.headers,
            json={
                "metadata": {"title": "Fictional", "licence": "CC0-1.0"},
                "members": [source],
                "expected_latest_version": 0,
            },
        ),
        201,
    )
    versions = f"/api/datasets/{dataset['dataset_id']}/versions"
    iri_path = str(at(dataset, "version", "iri")).removeprefix("http://dmw.example.invalid")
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
    assert ok(client.get(f"{versions}/1", headers=reader))["checks"] is None
    listed = ok(client.get(f"/api/datasets/{dataset['dataset_id']}", headers=reader))
    assert at(listed, "versions", 0, "checks_status") is None
    assert (exported.status_code, exported.json()["code"]) == (409, "dataset_version_unchecked")
    assert ok(client.get(f"{versions}/1/exports", headers=reader))["items"] == []


def _package_labels(
    client: TestClient, versions: str, iri_path: str, reader: dict[str, str]
) -> dict[tuple[str, str], tuple[str, str]]:
    """Release-check header and file name of version 1's package, by route and extension:
    the download route (`?format=`) and the version's IRI (`Accept`). On the way, each
    strong ETag is the digest of the bytes sent: the same on both routes for the same
    bytes, different for N-Quads and TriG (Sol review, round 3)."""
    labels: dict[tuple[str, str], tuple[str, str]] = {}
    tags: dict[str, set[str]] = {}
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
            digest = hashlib.sha256(response.content).hexdigest()
            assert response.headers["etag"] == f'"sha256:{digest}"'
            tags.setdefault(extension, set()).add(response.headers["etag"])
            labels[route, extension] = (
                response.headers["dmw-release-checks"],
                response.headers["content-disposition"],
            )
    assert [len(same) for same in tags.values()] == [1, 1], "one tag per format, both routes"
    assert tags["nq"] != tags["trig"], "different bytes, different strong tags"
    return labels
