"""Present GTA discovery using explicit installation-owned connections."""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Mapping
from typing import Any

from gta.capabilities import (
    ProviderType, get_model_capabilities, list_registered_model_capabilities,
)
from gta.completion import Credentials
from gta.completion.errors import GTAProviderError

from .model_selection import GENERATION_PROVIDERS
from .settings import (
    DEFAULT_ANNOTATION_MODEL_NAME, DEFAULT_MODEL_NAME, DEFAULT_ONTOLOGY_MODEL_NAME,
    get_default_provider,
)

logger = logging.getLogger(__name__)
ONTOLOGY_TEST_MODEL_NAME = ANNOTATION_TEST_MODEL_NAME = "test"
_KEY_VARIABLES: dict[ProviderType, tuple[str, ...]] = {
    "kisski": ("KISSKI_API_KEY", "OPENAI_API_KEY_KISSKI"),
    "google": ("GOOGLE_API_KEY", "GEMINI_API_KEY"),
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
}


def installation_credentials(
    environ: Mapping[str, str] | None = None,
) -> dict[ProviderType, Credentials]:
    """Capture credentials at the app boundary; never mutate process variables."""
    source = os.environ if environ is None else environ
    result: dict[ProviderType, Credentials] = {}
    for provider, names in _KEY_VARIABLES.items():
        key = next((source[name] for name in names if source.get(name, "").strip()), None)
        if key is not None:
            base_url = (
                source.get("KISSKI_BASE_URL") or source.get("OPENAI_BASE_URL_KISSKI")
            ) if provider == "kisski" else None
            result[provider] = Credentials(api_key=key, base_url=base_url)
    return result


async def get_model_context_window(
    model_name: str, *, provider: str, prefer_live: bool = True,
) -> tuple[int | None, str]:
    if provider == "test":
        return None, "unknown"
    if provider not in _KEY_VARIABLES:
        raise ValueError("Unsupported provider.")
    credentials = installation_credentials().get(provider)
    try:
        caps = await get_model_capabilities(
            model_name, provider=provider, prefer_live=prefer_live,
            credentials=credentials,
        )
        return caps.context_window_tokens, caps.source
    except GTAProviderError as error:
        logger.warning("Model metadata unavailable for %s (%s).", provider, type(error).__name__)
        return None, "unknown"


async def _provider_catalog(
    provider: ProviderType, credentials: Credentials, *, prefer_live: bool,
    text_generation_only: bool,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    try:
        capabilities = await list_registered_model_capabilities(
            credentials_by_provider={provider: credentials}, prefer_live=prefer_live,
            text_generation_only=text_generation_only,
        )
    except GTAProviderError as error:
        # The browser receives an error category, never SDK exceptions or credentials.
        logger.warning("Model discovery failed for %s (%s).", provider, type(error).__name__)
        return [], {"status": "unavailable", "error": type(error).__name__}
    models = [{
        "input_name": caps.model_name,
        "display_name": caps.model_name.removeprefix("models/")
        if caps.provider == "google" else caps.model_name,
        "provider": caps.provider,
        "provider_model_id": caps.model_name,
        "context_window_tokens": caps.context_window_tokens,
        "max_output_tokens": caps.max_output_tokens,
        "supports_tools": caps.supports_tools,
        "capability_source": caps.source,
        "is_available": True,
    } for caps in capabilities]
    return models, {"status": "available"}


async def build_model_catalog(
    *, use_case: str = "general", prefer_live_capabilities: bool = False,
) -> dict[str, Any]:
    use_case = use_case.strip().lower()
    if use_case not in {"general", "ontology", "ner"}:
        use_case = "general"
    connections = installation_credentials()
    supported = set(_KEY_VARIABLES) if use_case == "general" else GENERATION_PROVIDERS
    selected = [provider for provider in connections if provider in supported]
    results = await asyncio.gather(*(
        _provider_catalog(
            provider, connections[provider], prefer_live=prefer_live_capabilities,
            text_generation_only=use_case != "general",
        )
        for provider in selected
    ))
    models: list[dict[str, Any]] = []
    status = {provider: {"status": "not_configured"} for provider in sorted(supported)}
    for provider, (entries, state) in zip(selected, results):
        models.extend(entries)
        status[provider] = state
    if use_case != "general":
        models.append({
            "input_name": "test", "provider_model_id": "test", "provider": "test",
            "display_name": "Test mode (dummy annotations)" if use_case == "ner"
            else "Test mode (dummy ontology)",
            "context_window_tokens": None, "max_output_tokens": None,
            "supports_tools": False, "capability_source": "synthetic", "is_available": True,
        })
    models.sort(key=lambda entry: (entry["provider"], entry["provider_model_id"]))
    default_model: str | None = {
        "general": DEFAULT_MODEL_NAME, "ner": DEFAULT_ANNOTATION_MODEL_NAME,
        "ontology": DEFAULT_ONTOLOGY_MODEL_NAME,
    }[use_case]
    default_provider: str | None = get_default_provider(use_case)
    if not any(
        item["provider"] == default_provider and item["provider_model_id"] == default_model
        for item in models
    ):
        # Missing configuration must not silently select another billable connection.
        default_model = default_provider = "test" if use_case != "general" else None
    return {
        "use_case": use_case, "default_model": default_model,
        "default_provider": default_provider, "models": models, "provider_status": status,
    }
