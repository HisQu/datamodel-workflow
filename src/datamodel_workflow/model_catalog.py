from __future__ import annotations

import logging
import os
from typing import Any, Optional

from gta.capabilities import get_model_capabilities, list_available_models
from gta.capabilities import ModelCapabilities
from gta.model_definitions import (
    GOOGLE_API_KEY_ENV,
    KISSKI_API_KEY_ENV,
    KISSKI_BASE_URL_ENV,
    OPENAI_API_KEY_ENV,
    SUPPORTED_GEMINI_MODELS,
    SUPPORTED_KISSKI_MODELS,
    SUPPORTED_OPENAI_MODELS,
    resolve_model_api,
)
from .settings import (
    DEFAULT_ANNOTATION_MODEL_NAME,
    DEFAULT_MODEL_NAME,
    DEFAULT_ONTOLOGY_MODEL_NAME,
)
from .kisski_model_overrides import (
    list_kisski_model_overrides,
    resolve_kisski_model_override,
)

logger = logging.getLogger(__name__)

_USE_CASES = {"general", "ontology", "ner"}
_LEGACY_KISSKI_API_KEY_ENV = "OPENAI_API_KEY_KISSKI"
_LEGACY_KISSKI_BASE_URL_ENV = "OPENAI_BASE_URL_KISSKI"
ONTOLOGY_TEST_MODEL_NAME = "test"


def _build_ontology_test_model_entry() -> dict[str, Any]:
    return {
        "input_name": ONTOLOGY_TEST_MODEL_NAME,
        "display_name": "Test mode (dummy ontology)",
        "provider": "test",
        "provider_model_id": ONTOLOGY_TEST_MODEL_NAME,
        "context_window_tokens": None,
        "max_output_tokens": None,
        "supports_tools": False,
        "capability_source": "synthetic",
        "is_available": True,
    }


def _ensure_kisski_env_aliases() -> None:
    if not os.getenv(KISSKI_API_KEY_ENV):
        legacy_key = os.getenv(_LEGACY_KISSKI_API_KEY_ENV)
        if legacy_key:
            os.environ[KISSKI_API_KEY_ENV] = legacy_key
    if not os.getenv(KISSKI_BASE_URL_ENV):
        legacy_base_url = os.getenv(_LEGACY_KISSKI_BASE_URL_ENV)
        if legacy_base_url:
            os.environ[KISSKI_BASE_URL_ENV] = legacy_base_url


def _candidate_input_names() -> list[str]:
    # Build canonical input names from public GTA symbols only.
    seen: set[tuple[str, str]] = set()
    selected: list[str] = []
    for model_name in [
        *SUPPORTED_OPENAI_MODELS,
        *SUPPORTED_GEMINI_MODELS,
        *SUPPORTED_KISSKI_MODELS,
    ]:
        try:
            resolved_model_name, provider = resolve_model_api(model_name)
        except Exception:
            continue
        key = (provider, resolved_model_name)
        if key in seen:
            continue
        seen.add(key)
        selected.append(model_name)
    for override in list_kisski_model_overrides():
        key = ("kisski", override.provider_model_id)
        if key in seen:
            continue
        seen.add(key)
        selected.append(override.input_name)
    return sorted(selected)


def _resolve_model_api(model_name: str) -> tuple[str, str]:
    override = resolve_kisski_model_override(model_name)
    if override is not None:
        return override.provider_model_id, "kisski"
    return resolve_model_api(model_name)


async def _get_model_capabilities(
    model_name: str,
    *,
    prefer_live: bool,
) -> ModelCapabilities:
    override = resolve_kisski_model_override(model_name)
    if override is None:
        return await get_model_capabilities(model_name, prefer_live=prefer_live)
    if prefer_live:
        try:
            live_caps = await get_model_capabilities(
                override.provider_model_id,
                prefer_live=True,
            )
            if live_caps.source != "unknown":
                return live_caps
        except Exception:
            logger.debug(
                "GTA cannot resolve KISSKI override '%s' yet; using DMW static specs.",
                model_name,
                exc_info=True,
            )
    return ModelCapabilities(
        model_name=override.provider_model_id,
        provider="kisski",
        context_window_tokens=override.context_window_tokens,
        max_output_tokens=override.max_output_tokens,
        supports_tools=override.supports_tools,
        source="dmw_static",
    )


async def _load_available_models() -> tuple[dict[str, set[str]], dict[str, bool]]:
    _ensure_kisski_env_aliases()
    provider_has_key = {
        "openai": bool(os.getenv(OPENAI_API_KEY_ENV)),
        "google": bool(os.getenv(GOOGLE_API_KEY_ENV)),
        "kisski": bool(os.getenv(KISSKI_API_KEY_ENV)),
    }
    providers = tuple(provider_has_key)
    available_sets: dict[str, set[str]] = {provider: set() for provider in providers}
    for provider in providers:
        if not provider_has_key.get(provider, False):
            continue
        try:
            available_map = await list_available_models(provider=provider)
        except Exception as exc:
            logger.warning(
                "Failed to load live available %s model IDs from GTA: %s",
                provider,
                exc,
            )
            continue
        ids = available_map.get(provider) or []
        available_sets[provider] = set(str(model_id) for model_id in ids)
    return available_sets, provider_has_key


async def get_model_context_window(
    model_name: str,
    *,
    prefer_live: bool = True,
) -> tuple[Optional[int], str]:
    """Return context window and source for a single GTA model name."""
    _ensure_kisski_env_aliases()
    try:
        model_caps = await _get_model_capabilities(
            model_name,
            prefer_live=prefer_live,
        )
    except Exception:
        logger.exception(
            "Failed to resolve GTA model capabilities for '%s'.", model_name
        )
        return None, "unknown"

    source = str(getattr(model_caps, "source", "unknown") or "unknown")
    return getattr(model_caps, "context_window_tokens", None), source


async def build_model_catalog(
    *,
    use_case: str = "general",
    prefer_live_capabilities: bool = False,
) -> dict[str, Any]:
    _ensure_kisski_env_aliases()
    normalized_use_case = (use_case or "general").strip().lower()
    if normalized_use_case not in _USE_CASES:
        normalized_use_case = "general"

    available_sets, provider_has_key = await _load_available_models()

    should_exclude_image_models = normalized_use_case in {"ontology", "ner"}
    models: list[dict[str, Any]] = []
    for input_name in _candidate_input_names():
        try:
            provider_model_id, provider = _resolve_model_api(input_name)
        except Exception:
            continue

        if should_exclude_image_models and "image" in provider_model_id.lower():
            continue

        try:
            model_caps = await _get_model_capabilities(
                input_name,
                prefer_live=prefer_live_capabilities,
            )
        except Exception:
            logger.exception("Failed to build capabilities entry for '%s'.", input_name)
            continue

        is_available: Optional[bool]
        if provider_has_key.get(provider, False):
            is_available = provider_model_id in available_sets.get(provider, set())
        else:
            is_available = None

        override = resolve_kisski_model_override(input_name)
        models.append(
            {
                "input_name": input_name,
                "display_name": override.display_name if override else input_name,
                "provider": provider,
                "provider_model_id": provider_model_id,
                "context_window_tokens": getattr(
                    model_caps, "context_window_tokens", None
                ),
                "max_output_tokens": getattr(model_caps, "max_output_tokens", None),
                "supports_tools": getattr(model_caps, "supports_tools", None),
                "capability_source": getattr(model_caps, "source", "unknown"),
                "is_available": is_available,
            }
        )

    if normalized_use_case == "ontology":
        models.append(_build_ontology_test_model_entry())

    models.sort(key=lambda item: (item["provider"], item["display_name"]))

    if normalized_use_case == "ner":
        default_model = DEFAULT_ANNOTATION_MODEL_NAME
    elif normalized_use_case == "ontology":
        default_model = DEFAULT_ONTOLOGY_MODEL_NAME
    else:
        default_model = DEFAULT_MODEL_NAME
    if not any(item["input_name"] == default_model for item in models):
        available_defaults = [
            item["input_name"] for item in models if item.get("is_available") is True
        ]
        if available_defaults:
            default_model = available_defaults[0]
        elif models:
            default_model = models[0]["input_name"]

    return {
        "use_case": normalized_use_case,
        "default_model": default_model if models else None,
        "models": models,
    }
