"""The GitHub App adapter of external connections (ADR-0035 D4): the App's JWT, installation
tokens for one repository each, and a person's user tokens."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Final

from pydantic import SecretStr

from dmw.accounts.external_connections.github.adapter import GitHubAppProvider
from dmw.accounts.external_connections.github.app_jwt import AppJwtSigner
from dmw.accounts.external_connections.http_client import ProviderHttp
from dmw.accounts.external_connections.model import ProviderOff
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from dmw.kernel.config import GitHubAppSettings

_logger: Final = logging.getLogger(__name__)


def build_github_provider(
    settings: GitHubAppSettings, *, now: Callable[[], datetime]
) -> GitHubAppProvider | ProviderOff:
    """The adapter, or why it is off. Reads the two secret files once, at start; a changed
    key or secret takes effect at the next start. Never logs a value."""
    if not settings.configured:
        return ProviderOff.NOT_CONFIGURED
    try:
        private_key = Path(settings.private_key_file).read_bytes()
        client_secret = Path(settings.client_secret_file).read_text(encoding="utf-8").strip()
        signer = AppJwtSigner(app_id=settings.app_id, private_key_pem=private_key)
    except (OSError, UnicodeDecodeError, DmwError):
        _logger.warning("The GitHub connection is off: a secret file cannot be read or is invalid")
        return ProviderOff.SECRET_UNREADABLE
    if not client_secret:
        _logger.warning("The GitHub connection is off: the client secret file is empty")
        return ProviderOff.SECRET_UNREADABLE
    return GitHubAppProvider(
        settings,
        client_secret=SecretStr(client_secret),
        signer=signer,
        http=ProviderHttp(provider="GitHub", timeout_seconds=settings.request_timeout_seconds),
        now=now,
    )


__all__ = ["GitHubAppProvider", "build_github_provider"]
