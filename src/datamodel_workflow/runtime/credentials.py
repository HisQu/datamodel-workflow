"""Translate named installation settings into provider credentials."""

from __future__ import annotations

from collections.abc import Mapping

from gta.capabilities import ProviderType
from gta.completion import Credentials

from datamodel_workflow.runtime.settings.deployment import (
    load_installation_provider_settings,
)
from datamodel_workflow.runtime.settings.deployment import ProviderCredentialSettings


def configured_provider_base_urls(
    environ: Mapping[str, str] | None = None,
) -> dict[ProviderType, str | None]:
    settings = load_installation_provider_settings(environ=environ)
    return {"kisski": settings.kisski.base_url}


def installation_credentials(
    environ: Mapping[str, str] | None = None,
) -> dict[ProviderType, Credentials]:
    """Capture credentials at the app boundary; never mutate process variables."""
    settings = load_installation_provider_settings(environ=environ)
    result: dict[ProviderType, Credentials] = {}
    configured: tuple[tuple[ProviderType, ProviderCredentialSettings], ...] = (
        ("kisski", settings.kisski),
        ("google", settings.google),
        ("openai", settings.openai),
        ("anthropic", settings.anthropic),
    )
    for provider, credential in configured:
        if credential.api_key is not None:
            result[provider] = Credentials(
                api_key=credential.api_key.get_secret_value(),
                base_url=credential.base_url,
            )
    return result
