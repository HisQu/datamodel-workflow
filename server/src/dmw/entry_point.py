"""Start the DMW server: `dmw-server` (or `python -m dmw.entry_point`).

The composition root: loads the configuration, sets up logging, builds the application
and runs it with uvicorn. The only module that imports `dmw.api`, and the only one besides
tests that imports `dmw.seeding`: `build_application` hands the application the DMW library
this release ships, which every start installs through the API (ADR-0037 D1). Every
launcher, the demo's too, builds the application through it.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

import uvicorn

from dmw.api.application import create_app
from dmw.api.in_process import InProcessApi  # noqa: TC001 - the adapter's signature
from dmw.kernel.config import (
    LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE,
    EmailSenderKind,
    LoggingSettings,
    LogLevel,
    load_settings,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId  # noqa: TC001 - the adapter's signature
from dmw.kernel.structured_logging import configure_logging, log_fields
from dmw.seeding import HttpRequest, HttpResponse, SeedingFailedError
from dmw.seeding.dmw_library import ShippedDmwLibrary

if TYPE_CHECKING:
    from fastapi import FastAPI

    from dmw.kernel.config import DmwSettings

EXIT_CODE_CONFIGURATION_INVALID: Final = 2

_logger: Final = logging.getLogger(__name__)


class _InProcessTransport:
    """Seeding's HTTP transport over the server's own API, in process."""

    __slots__ = ("_api",)

    def __init__(self, api: InProcessApi) -> None:
        self._api = api

    def send(self, request: HttpRequest) -> HttpResponse:
        response = self._api.send(
            request.method, request.path, request.query, request.body, request.content_type
        )
        return HttpResponse(status=response.status, body=response.body)


class InProcessDmwLibrary:
    """`DmwLibrarySeed`: the shipped library seed, loaded through the in-process API."""

    __slots__ = ("_library",)

    def __init__(self, library: ShippedDmwLibrary) -> None:
        self._library = library

    @property
    def declaring_item(self) -> ItemId:
        return self._library.declaring_item

    def load(self, api: InProcessApi, project_id: ProjectId) -> None:
        try:
            self._library.load(_InProcessTransport(api), str(project_id))
        except SeedingFailedError as error:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, error.message) from error


def build_application(settings: DmwSettings) -> FastAPI:
    """The application as every launcher serves it, with the DMW library this release ships
    from `server.dmw_library_seed_directory`. Raises `SeedingFailedError` when that folder
    holds no readable library."""
    library = ShippedDmwLibrary.read(settings.server.dmw_library_seed_directory)
    return create_app(settings, dmw_library=InProcessDmwLibrary(library))


def main() -> int:
    local_configuration_file = os.environ.get(LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE)
    try:
        settings = load_settings(
            local_configuration_file=(
                Path(local_configuration_file) if local_configuration_file is not None else None
            )
        )
    except DmwError as error:
        # Logging is not configured yet, because its settings are part of what failed.
        configure_logging(LoggingSettings(level=LogLevel.ERROR))
        _logger.error(  # noqa: TRY400 - the details name every bad setting; a traceback adds nothing
            "Startup stopped: %s",
            error.message,
            extra=log_fields(error_code=error.code.identifier, error_details=dict(error.details)),
        )
        return EXIT_CODE_CONFIGURATION_INVALID

    configure_logging(settings.logging)
    _logger.info(
        "Email sender: %s (%s)",
        settings.accounts.email.sender.value,
        "mail leaves the server"
        if settings.accounts.email.sender is EmailSenderKind.RESEND
        else "no mail is sent; administrators approve accounts",
        extra=log_fields(setting="accounts.email.sender"),
    )
    if not settings.accounts.session_cookie.secure:
        _logger.warning(
            "Session cookies are not marked secure, so browsers send them over plain HTTP. "
            "Use this for local development only (server/README.md).",
            extra=log_fields(setting="accounts.session_cookie.secure"),
        )
    if "*" in settings.server.trusted_proxy_addresses:
        _logger.warning(
            "Every peer is a trusted proxy, so any client can name its own address and "
            "slip past per-address throttling. Name the proxy's address instead.",
            extra=log_fields(setting="server.trusted_proxy_addresses"),
        )
    try:
        application = build_application(settings)
    except SeedingFailedError as error:
        _logger.error(  # noqa: TRY400 - the message names the folder; a traceback adds nothing
            "Startup stopped: %s",
            error.message,
            extra=log_fields(setting="server.dmw_library_seed_directory"),
        )
        return EXIT_CODE_CONFIGURATION_INVALID
    uvicorn.run(
        application,
        host=settings.server.host,
        port=settings.server.port,
        # Logging is configured above; DMW writes its own request log lines.
        log_config=None,
        access_log=False,
        server_header=False,
        proxy_headers=True,
        forwarded_allow_ips=list(settings.server.trusted_proxy_addresses),
        # A failing startup must stop the server, not be reported and skipped.
        lifespan="on",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
