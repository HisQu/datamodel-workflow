"""Installation credential names and provider endpoint configuration."""

from __future__ import annotations

import os
from collections.abc import Mapping

from gta.capabilities import ProviderType
from gta.completion import Credentials

KEY_VARIABLES: dict[ProviderType, tuple[str, ...]] = {
    "kisski": ("KISSKI_API_KEY", "OPENAI_API_KEY_KISSKI"),
    "google": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
}


def configured_provider_base_urls(
    environ: Mapping[str, str] | None = None,
) -> dict[ProviderType, str | None]:
    source = os.environ if environ is None else environ
    return {"kisski": source.get("KISSKI_BASE_URL") or source.get("OPENAI_BASE_URL_KISSKI")}


def installation_credentials(
    environ: Mapping[str, str] | None = None,
) -> dict[ProviderType, Credentials]:
    """Capture credentials at the app boundary; never mutate process variables."""
    source = os.environ if environ is None else environ
    base_urls = configured_provider_base_urls(source)
    result: dict[ProviderType, Credentials] = {}
    for provider, names in KEY_VARIABLES.items():
        key = next((source[name] for name in names if source.get(name, "").strip()), None)
        if key is not None:
            result[provider] = Credentials(api_key=key, base_url=base_urls.get(provider))
    return result
