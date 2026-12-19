"""The connector's release channel (O-5, CI-9): the update manifest for the tray, the downloads
for the web app's button, the files, and the Linux and macOS install script. Public: a tray asks
before anyone signs in, and the files are signed releases, not secrets. Nothing is served while
no release folder is set.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse

from dmw.api.etag_responses import json_with_etag
from dmw.api.paths import API_PATH_PREFIX
from dmw.kernel.config.threads import ConnectorHubSettings
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads import ReleaseChannel, is_release_version, nothing_newer

_PREFIX = "/connectors/releases"

CONNECTOR_PATH: str = "/connector"
"""The install script's own path, outside the API (`curl -fsSL <origin>/connector/install.sh |
sh`). The web container forwards all of `/connector/` here (frontend/nginx.conf), so a path
this server doesn't know answers 404, never the web app's page."""

_INSTALL_SCRIPT = "/install.sh"


def connector_releases_router(hub: ConnectorHubSettings) -> APIRouter:
    """The routes under `/api/connectors/releases`, reading `hub.release_folder` (empty: none)."""
    router = APIRouter(prefix=_PREFIX, tags=["connectors"])
    channel = _channel(hub)
    public_origin = hub.public_origin

    def file_url_for(request: Request) -> Callable[[str, str], str]:
        origin = public_origin or str(request.base_url).rstrip("/")
        return lambda version, name: f"{origin}{API_PATH_PREFIX}{_PREFIX}/files/{version}/{name}"

    @router.get(
        "/latest.json",
        summary="The offered connector release's update manifest; 204 when nothing is newer",
    )
    async def latest_manifest(
        request: Request,
        current: str | None = None,
        staged: str | None = None,
        platform: str | None = None,
    ) -> Response:
        version = channel.current_version() if channel is not None else None
        # A tray that names its platform (`<os>-<arch>`) and the offered release lacks it keeps
        # its version; one that names none, from before 0.1.17, gets the offered release.
        if (
            channel is not None
            and version is not None
            and platform is not None
            and not channel.has_update_for(version, platform)
        ):
            version = None
        # No release, or none newer than what the tray runs or has downloaded: "no update".
        if channel is None or version is None or nothing_newer(version, current, staged):
            return Response(status_code=204)
        manifest = channel.manifest(version, file_url_for(request))
        if manifest is None:
            return Response(status_code=204)
        return json_with_etag(request, manifest)

    @router.get("/versions/{version}/latest.json", summary="One release's update manifest")
    async def version_manifest(request: Request, version: str) -> Response:
        manifest = channel.manifest(version, file_url_for(request)) if channel is not None else None
        if manifest is None:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No such connector release here.")
        return json_with_etag(request, manifest)

    @router.get(
        "/downloads",
        summary="The offered release's installers and packages per system, and its install script",
    )
    async def downloads(request: Request) -> dict[str, object]:
        version = channel.current_version() if channel is not None else None
        if channel is None or version is None:
            return {"version": None, "downloads": [], "install_script": None}
        # Only with a public origin: the script pairs with it, as every connector must.
        has_script = public_origin != "" and channel.install_script(public_origin) is not None
        script_url = f"{public_origin}{CONNECTOR_PATH}{_INSTALL_SCRIPT}"
        return {
            "version": version,
            "downloads": channel.downloads(version, file_url_for(request)),
            "install_script": script_url if has_script else None,
        }

    @router.get(
        "/packages/{platform}",
        summary="The newest offered release with the package the install script installs here",
    )
    async def package(platform: str) -> dict[str, str]:
        # The install script asks once it knows its platform, so a release that lacks that
        # platform's package installs the newest one that has it.
        version = channel.newest_package_for(platform) if channel is not None else None
        if version is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This server offers no DMW Connector package for that system.",
            )
        return {"version": version, "file": f"dmw-connector-{version}-{platform}.tar.gz"}

    @router.get(
        "/files/{version}/{name}",
        summary="A release file: installer, update, package, install script or SHA256SUMS",
    )
    async def release_file(version: str, name: str) -> FileResponse:
        path = (
            channel.file(version, name)
            if channel is not None and is_release_version(version)
            else None
        )
        if path is None:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "This server offers no such release file.")
        # A version's files never change, so caches may keep them.
        immutable = {"Cache-Control": "public, max-age=31536000, immutable"}
        return FileResponse(path, filename=name, headers=immutable)

    return router


def connector_install_router(hub: ConnectorHubSettings) -> APIRouter:
    """`/connector/install.sh`: the offered release's install script for Linux and macOS, with
    this server's public origin in it. 404 without a release that has one, or without a public
    origin, so `curl -f` stops and `sh` is given nothing."""
    router = APIRouter(prefix=CONNECTOR_PATH, tags=["connectors"])
    channel = _channel(hub)
    public_origin = hub.public_origin

    @router.get(
        _INSTALL_SCRIPT,
        summary="The connector's install script for Linux and macOS",
        response_class=Response,
    )
    async def install_script() -> Response:
        script = (
            channel.install_script(public_origin)
            if channel is not None and public_origin != ""
            else None
        )
        if script is None:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "This server offers no install script.")
        # Never cached: the script follows the offered release.
        return Response(
            content=script,
            media_type="text/x-shellscript; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    return router


def _channel(hub: ConnectorHubSettings) -> ReleaseChannel | None:
    return ReleaseChannel(Path(hub.release_folder)) if hub.release_folder else None
