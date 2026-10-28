"""External connections (ADR-0035, built provisionally, awaiting acceptance): a person's
connections to outside services such as GitHub, behind the exchangeable `ExternalProvider`
port, kept apart from DMW's own accounts and sessions; their tokens sealed by the server's
vault; and the leases a mirror fetches a bound private repository with."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from dmw.accounts.external_connections.credentials import ConnectionCredentials
from dmw.accounts.external_connections.github import build_github_provider
from dmw.accounts.external_connections.github.adapter import GitHubAppProvider, locate_repository
from dmw.accounts.external_connections.leases import RepositoryLeases
from dmw.accounts.external_connections.model import ProviderOff
from dmw.accounts.external_connections.service import ExternalConnectionService, ProviderSlot

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts.external_connections.github.repository_writes import GitHubRepositoryWriter
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.kernel.config import ExternalConnectionSettings
    from dmw.kernel.secret_vault import KeyVault

_logger: Final = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ExternalConnections:
    service: ExternalConnectionService
    """What a person does with their own connections."""
    leases: RepositoryLeases
    """What a mirror asks before and after it fetches a bound repository."""
    repository_writer: GitHubRepositoryWriter | None
    """Writes a release's files as DMW's GitHub App (ADR-0037 D8); `None` while the GitHub
    connection is off."""


def build_external_connections(  # noqa: PLR0913 - collaborators by keyword
    settings: ExternalConnectionSettings,
    *,
    public_origin: str,
    vault: KeyVault | None,
    records: ExternalConnectionRecords,
    access: AccessControl,
    users: UserRecords,
    clock: Clock,
) -> ExternalConnections:
    """Builds without I/O beyond reading the configured secret files once."""
    slots = _provider_slots(settings, public_origin=public_origin, vault=vault, clock=clock)
    credentials = (
        None if vault is None else ConnectionCredentials(records=records, vault=vault, clock=clock)
    )
    origin = public_origin.rstrip("/")
    github = slots["github"].provider
    return ExternalConnections(
        service=ExternalConnectionService(
            slots=slots,
            records=records,
            credentials=credentials,
            access=access,
            clock=clock,
            callback_url=lambda kind: f"{origin}/connections/{kind}/callback",
            attempt_lifetime=timedelta(seconds=settings.connect_attempt_lifetime_seconds),
        ),
        leases=RepositoryLeases(
            slots=slots, records=records, credentials=credentials, access=access, users=users
        ),
        repository_writer=(
            github.repository_writer() if isinstance(github, GitHubAppProvider) else None
        ),
    )


def _provider_slots(
    settings: ExternalConnectionSettings,
    *,
    public_origin: str,
    vault: KeyVault | None,
    clock: Clock,
) -> Mapping[str, ProviderSlot]:
    github = settings.github
    built = build_github_provider(github, now=clock.now)
    off = built if isinstance(built, ProviderOff) else None
    if off is None and vault is None:
        off = ProviderOff.VAULT_OFF
    if off is None and not public_origin:
        _logger.warning(
            "The GitHub connection is off: threads.connector_hub.public_origin is not set, so "
            "GitHub cannot send people back"
        )
        off = ProviderOff.NOT_CONFIGURED
    return {
        "github": ProviderSlot(
            kind="github",
            locate=lambda remote: locate_repository(github.web_url, remote),
            provider=None if off is not None or isinstance(built, ProviderOff) else built,
            off=off,
        )
    }


__all__ = ["ExternalConnections", "build_external_connections"]
