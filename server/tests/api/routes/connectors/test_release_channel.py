"""The connector's release channel (O-5, CI-9) with fictional releases, without a database."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from dmw.api.problem_responses import register_framework_error_handlers
from dmw.api.request_context import RequestContextMiddleware
from dmw.api.routes.connectors.releases import connector_releases_router
from dmw.kernel.json_forms import readable_json_text

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.config.threads import ConnectorHubSettings

ORIGIN = "https://dmw.example.invalid"


def _publish(folder: Path, version: str) -> None:
    release = folder / version
    release.mkdir(parents=True)
    installer = f"dmw-connector-{version}-windows-x86_64-setup.exe"
    (release / installer).write_bytes(b"fictional installer " + version.encode())
    manifest = {
        "version": version,
        "notes": "",
        "pub_date": "2026-10-27T16:00:00Z",
        "platforms": {"windows-x86_64": {"signature": "c2lnbmF0dXJl", "url": installer}},
    }
    (release / "latest.json").write_text(readable_json_text(manifest), encoding="utf-8")
    entry = {"os": "windows", "arch": "x86_64", "file": installer, "size": 28, "sha256": "ab"}
    downloads = {"version": version, "downloads": [entry]}
    (release / "downloads.json").write_text(readable_json_text(downloads), encoding="utf-8")


def _client(folder: Path | None) -> TestClient:
    app = FastAPI()
    # As the application does: a DmwError becomes a problem response there.
    app.add_middleware(RequestContextMiddleware)
    register_framework_error_handlers(app)
    hub = SimpleNamespace(release_folder=str(folder) if folder else "", public_origin=ORIGIN)
    app.include_router(connector_releases_router(cast("ConnectorHubSettings", hub)), prefix="/api")
    return TestClient(app)


def test_offers_the_current_release_and_204_when_nothing_is_newer(tmp_path: Path) -> None:
    _publish(tmp_path, "0.1.0")
    _publish(tmp_path, "0.2.0")
    (tmp_path / "current").write_text("0.2.0\n", encoding="utf-8")
    client = _client(tmp_path)

    offered = client.get("/api/connectors/releases/latest.json", params={"current": "0.1.0"})
    assert offered.status_code == 200
    url = offered.json()["platforms"]["windows-x86_64"]["url"]
    installer = "dmw-connector-0.2.0-windows-x86_64-setup.exe"
    assert url == f"{ORIGIN}/api/connectors/releases/files/0.2.0/{installer}"
    # A tray that runs, or has downloaded, the offered version gets the updater's "no update".
    for known in ({"current": "0.2.0"}, {"current": "0.1.0", "staged": "0.2.0"}):
        assert client.get("/api/connectors/releases/latest.json", params=known).status_code == 204
    # A cache that holds the manifest gets 304.
    etag = offered.headers["etag"]
    cached = client.get(
        "/api/connectors/releases/latest.json",
        params={"current": "0.1.0"},
        headers={"If-None-Match": etag},
    )
    assert cached.status_code == 304

    assert client.get(url.removeprefix(ORIGIN)).content == b"fictional installer 0.2.0"
    assert client.get("/api/connectors/releases/downloads").json()["downloads"][0]["url"] == url


def test_keeps_older_releases_for_the_recovery_route(tmp_path: Path) -> None:
    _publish(tmp_path, "0.1.0")
    _publish(tmp_path, "0.2.0")
    (tmp_path / "current").write_text("0.2.0", encoding="utf-8")
    earlier = _client(tmp_path).get("/api/connectors/releases/versions/0.1.0/latest.json")
    assert earlier.status_code == 200
    assert earlier.json()["version"] == "0.1.0"


def test_serves_only_release_files_and_nothing_without_a_release(tmp_path: Path) -> None:
    _publish(tmp_path, "0.1.0")
    (tmp_path / "current").write_text("0.1.0", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("not a release", encoding="utf-8")
    client = _client(tmp_path)
    files = "/api/connectors/releases/files"
    for path in (
        f"{files}/0.1.0/latest.json",
        f"{files}/0.1.0/..%2F..%2Fsecret.txt",
        f"{files}/x/a",
    ):
        assert client.get(path).status_code == 404, path
    assert client.get("/api/connectors/releases/versions/9.9.9/latest.json").status_code == 404

    nothing = _client(None)
    assert nothing.get("/api/connectors/releases/latest.json").status_code == 204
    none_offered: dict[str, object] = {"version": None, "downloads": []}
    assert nothing.get("/api/connectors/releases/downloads").json() == none_offered
