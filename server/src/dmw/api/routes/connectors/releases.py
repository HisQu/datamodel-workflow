"""The connector's release channel (O-5, CI-9): the update manifest for the tray, the downloads
for the web app's button, and the files. Public: a tray asks before anyone signs in, and the
files are signed releases, not secrets. Nothing is served while no release folder is set.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

import hashlib
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse

from dmw.api.paths import API_PATH_PREFIX
from dmw.kernel.config.threads import ConnectorHubSettings
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import ReleaseChannel, is_release_version, nothing_newer

_PREFIX = "/connectors/releases"


def connector_releases_router(hub: ConnectorHubSettings) -> APIRouter:
    """The routes under `/api/connectors/releases`, reading `hub.release_folder` (empty: none)."""
    router = APIRouter(prefix=_PREFIX, tags=["connectors"])
    channel = ReleaseChannel(Path(hub.release_folder)) if hub.release_folder else None
    public_origin = hub.public_origin

    def file_url_for(request: Request) -> Callable[[str, str], str]:
        origin = public_origin or str(request.base_url).rstrip("/")
        return lambda version, name: f"{origin}{API_PATH_PREFIX}{_PREFIX}/files/{version}/{name}"

    @router.get(
        "/latest.json",
        summary="The offered connector release's update manifest; 204 when nothing is newer",
    )
    async def latest_manifest(
        request: Request, current: str | None = None, staged: str | None = None
    ) -> Response:
        version = channel.current_version() if channel is not None else None
        # No release, or none newer than what the tray runs or has downloaded: "no update".
        if channel is None or version is None or nothing_newer(version, current, staged):
            return Response(status_code=204)
        manifest = channel.manifest(version, file_url_for(request))
        if manifest is None:
            return Response(status_code=204)
        return _json_with_etag(request, manifest)

    @router.get("/versions/{version}/latest.json", summary="One release's update manifest")
    async def version_manifest(request: Request, version: str) -> Response:
        manifest = channel.manifest(version, file_url_for(request)) if channel is not None else None
        if manifest is None:
            raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "No such connector release here.")
        return _json_with_etag(request, manifest)

    @router.get("/downloads", summary="The offered release's installers per system")
    async def downloads(request: Request) -> dict[str, object]:
        version = channel.current_version() if channel is not None else None
        if channel is None or version is None:
            return {"version": None, "downloads": []}
        return {"version": version, "downloads": channel.downloads(version, file_url_for(request))}

    @router.get(
        "/files/{version}/{name}", summary="A release file: installer, update or SHA256SUMS"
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


def _json_with_etag(request: Request, document: dict[str, object]) -> Response:
    """JSON with an ETag, and 304 for a cache that has it already."""
    body = compact_json_text(document, sort_keys=True).encode("utf-8")
    etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
    headers = {"ETag": etag, "Cache-Control": "no-cache"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json", headers=headers)
