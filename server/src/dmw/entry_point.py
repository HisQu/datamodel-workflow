"""Start the DMW server: `dmw-server` (or `python -m dmw.entry_point`).

The composition root: loads the configuration, sets up logging, builds the application
and runs it with uvicorn. The only module that imports `dmw.api`.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Final

import uvicorn

from dmw.api.application import create_app
from dmw.kernel.config import (
    LOCAL_CONFIGURATION_FILE_ENVIRONMENT_VARIABLE,
    EmailSenderKind,
    LoggingSettings,
    LogLevel,
    load_settings,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.structured_logging import configure_logging, log_fields

EXIT_CODE_CONFIGURATION_INVALID: Final = 2

_logger: Final = logging.getLogger(__name__)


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
    uvicorn.run(
        create_app(settings),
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
