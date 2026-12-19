"""The connector's release channel (O-5, CI-9) with fictional releases, without a database."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from dmw.api.problem_responses import register_framework_error_handlers
from dmw.api.request_context import RequestContextMiddleware
from dmw.api.routes.connectors.releases import (
    connector_install_router,
    connector_releases_router,
)
from dmw.kernel.json_forms import readable_json_text

if TYPE_CHECKING:
    from dmw.kernel.config.threads import ConnectorHubSettings

ORIGIN = "https://dmw.example.invalid"
# As the release builder writes it: the two head lines, and each blank once.
INSTALL_SCRIPT = (
    "#!/bin/sh\n# dmw-connector-install-script/1\n"
    "server_origin='@DMW_SERVER_ORIGIN@'\nrelease_version='@DMW_CONNECTOR_VERSION@'\n"
)


def _publish(
    folder: Path,
    version: str,
    updates: tuple[str, ...] = ("windows-x86_64",),
    packages: tuple[str, ...] = (),
) -> None:
    """A fictional release: the Windows installer, an update for each of `updates` and an
    install script package for each of `packages`."""
    release = folder / version
    release.mkdir(parents=True)
    installer = f"dmw-connector-{version}-windows-x86_64-setup.exe"
    (release / installer).write_bytes(b"fictional installer " + version.encode())
    for platform in packages:
        (release / f"dmw-connector-{version}-{platform}.tar.gz").write_bytes(b"fictional package")
    platforms = {
        platform: {
            "signature": "c2lnbmF0dXJl",
            "url": installer
            if platform == "windows-x86_64"
            else f"dmw-connector-{version}-{platform}.app.tar.gz",
        }
        for platform in updates
    }
    manifest = {
        "version": version,
        "notes": "",
        "pub_date": "2026-10-27T16:00:00Z",
        "platforms": platforms,
    }
    (release / "latest.json").write_text(readable_json_text(manifest), encoding="utf-8")
    entry = {"os": "windows", "arch": "x86_64", "file": installer, "size": 28, "sha256": "ab"}
    downloads = {"version": version, "downloads": [entry]}
    (release / "downloads.json").write_text(readable_json_text(downloads), encoding="utf-8")


def _publish_install_script(folder: Path, version: str, text: str = INSTALL_SCRIPT) -> None:
    (folder / version / f"dmw-connector-{version}-install.sh").write_text(text, encoding="utf-8")


def _client(folder: Path | None, public_origin: str = ORIGIN) -> TestClient:
    app = FastAPI()
    # As the application does: a DmwError becomes a problem response there.
    app.add_middleware(RequestContextMiddleware)
    register_framework_error_handlers(app)
    hub = cast(
        "ConnectorHubSettings",
        SimpleNamespace(release_folder=str(folder) if folder else "", public_origin=public_origin),
    )
    app.include_router(connector_releases_router(hub), prefix="/api")
    app.include_router(connector_install_router(hub))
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


def _release_without_macos(folder: Path) -> TestClient:
    """0.1.0 has every platform; the offered 0.2.0 lacks macOS's files (another build makes
    them); 0.3.0 above `current` is not offered yet."""
    _publish(
        folder, "0.1.0", ("windows-x86_64", "darwin-aarch64"), ("linux-x86_64", "darwin-aarch64")
    )
    _publish(folder, "0.2.0", ("windows-x86_64",), ("linux-x86_64",))
    _publish(
        folder, "0.3.0", ("windows-x86_64", "darwin-aarch64"), ("linux-x86_64", "darwin-aarch64")
    )
    (folder / "current").write_text("0.2.0", encoding="utf-8")
    return _client(folder)


def test_a_release_that_lacks_a_platform_keeps_that_platforms_tray_on_its_version(
    tmp_path: Path,
) -> None:
    client = _release_without_macos(tmp_path)
    latest = "/api/connectors/releases/latest.json"

    # A macOS tray that names its platform is offered the newest release that has it, never 0.2.0.
    assert (
        client.get(latest, params={"current": "0.1.0", "platform": "darwin-aarch64"}).status_code
        == 204
    )
    earlier = client.get(latest, params={"current": "0.0.9", "platform": "darwin-aarch64"})
    assert earlier.status_code == 200
    assert earlier.json()["version"] == "0.1.0"
    # A platform no offered release has gets "no update"; the one above `current` stays unoffered.
    assert (
        client.get(latest, params={"current": "0.1.0", "platform": "linux-arm64"}).status_code
        == 204
    )
    # A platform the offered release has gets it, as a tray from before 0.1.17 that names none does.
    for asking in ({"current": "0.1.0", "platform": "windows-x86_64"}, {"current": "0.1.0"}):
        offered = client.get(latest, params=asking)
        assert offered.status_code == 200, asking
        assert offered.json()["version"] == "0.2.0", asking
    # A tray newer than the offered release is never offered an older one.
    assert client.get(latest, params={"current": "0.3.0"}).status_code == 204


def test_the_install_script_gets_the_newest_release_with_its_platforms_package(
    tmp_path: Path,
) -> None:
    client = _release_without_macos(tmp_path)
    packages = "/api/connectors/releases/packages"

    assert client.get(f"{packages}/darwin-aarch64").json() == {
        "version": "0.1.0",
        "file": "dmw-connector-0.1.0-darwin-aarch64.tar.gz",
    }
    assert client.get(f"{packages}/linux-x86_64").json()["version"] == "0.2.0"
    # None offered for that system, or no system at all: a plain 404 the script reports.
    for platform in ("linux-aarch64", "windows-x86_64", "x"):
        missing = client.get(f"{packages}/{platform}")
        assert missing.status_code == 404, platform
        assert "no DMW Connector package" in missing.text, platform
    assert client.get(f"{packages}/..%2F0.1.0").status_code == 404
    assert _client(None).get(f"{packages}/linux-x86_64").status_code == 404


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
    none_offered: dict[str, object] = {"version": None, "downloads": [], "install_script": None}
    assert nothing.get("/api/connectors/releases/downloads").json() == none_offered


def test_serves_the_install_script_with_this_server_and_its_release_filled_in(
    tmp_path: Path,
) -> None:
    _publish(tmp_path, "0.2.0")
    _publish_install_script(tmp_path, "0.2.0")
    (tmp_path / "current").write_text("0.2.0", encoding="utf-8")
    client = _client(tmp_path)

    served = client.get("/connector/install.sh")
    assert served.status_code == 200
    assert served.headers["content-type"].startswith("text/x-shellscript")
    assert served.headers["cache-control"] == "no-cache"
    assert served.text == (
        "#!/bin/sh\n# dmw-connector-install-script/1\n"
        f"server_origin='{ORIGIN}'\nrelease_version='0.2.0'\n"
    )
    offered = client.get("/api/connectors/releases/downloads").json()
    assert offered["install_script"] == f"{ORIGIN}/connector/install.sh"


def test_a_connector_path_without_a_script_is_404_never_the_web_app(tmp_path: Path) -> None:
    # `curl -fsSL <origin>/connector/install.sh | sh` once ran the web app's index.html: the
    # web container forwards /connector/ here, and every miss must stop `curl -f`.
    _publish(tmp_path, "0.2.0")
    (tmp_path / "current").write_text("0.2.0", encoding="utf-8")
    without_script = _client(tmp_path)
    (tmp_path / "0.1.0").mkdir()
    _publish_install_script(tmp_path, "0.1.0")
    for client, path in (
        (without_script, "/connector/install.sh"),
        (without_script, "/connector/nothing-here.sh"),
        (without_script, "/connector/"),
        (_client(None), "/connector/install.sh"),
        (_client(tmp_path, public_origin=""), "/connector/install.sh"),
    ):
        missing = client.get(path)
        assert missing.status_code == 404, path
        assert "html" not in missing.headers.get("content-type", ""), path
    assert without_script.get("/api/connectors/releases/downloads").json()["install_script"] is None


def test_serves_only_the_release_builders_install_script(tmp_path: Path) -> None:
    _publish(tmp_path, "0.2.0")
    (tmp_path / "current").write_text("0.2.0", encoding="utf-8")
    client = _client(tmp_path)
    head = "#!/bin/sh\n# dmw-connector-install-script/1\n"
    for text in (
        "<!doctype html><title>DMW</title>",
        "#!/bin/sh\necho not ours\n",
        f"{head}server_origin='@DMW_SERVER_ORIGIN@'\n",
        f"{head}a='@DMW_SERVER_ORIGIN@' b='@DMW_SERVER_ORIGIN@' c='@DMW_CONNECTOR_VERSION@'\n",
    ):
        _publish_install_script(tmp_path, "0.2.0", text)
        assert client.get("/connector/install.sh").status_code == 404, text


def test_the_web_container_forwards_every_connector_path_to_the_server() -> None:
    nginx = (Path(__file__).resolve().parents[5] / "frontend" / "nginx.conf").read_text(
        encoding="utf-8"
    )
    location = re.search(r"location /connector/ \{([^}]*)\}", nginx)
    assert location is not None, "the app's page would answer /connector/..."
    assert location[1].split() == ["proxy_pass", "http://dmw_server;"]
    # The server's own headers there, as on /api/: no second Cache-Control on the script.
    assert re.search(r'map \$uri \$app_cache_control \{\s*~\^/\(api\|id\|connector\)/ "";', nginx)
