from __future__ import annotations

import logging
import os
from typing import Any, Optional

from gta.capabilities import get_model_capabilities, list_available_models
from gta.model_definitions import (
    GOOGLE_API_KEY_ENV,
    KISSKI_API_KEY_ENV,
    KISSKI_BASE_URL_ENV,
    OPENAI_API_KEY_ENV,
    SUPPORTED_GEMINI_MODELS,
    SUPPORTED_KISSKI_MODELS,
    SUPPORTED_OPENAI_MODELS,
    get_kisski_chat_completion_params,
    resolve_model_api,
)
from .settings import (
    DEFAULT_ANNOTATION_MODEL_NAME,
    DEFAULT_MODEL_NAME,
    DEFAULT_ONTOLOGY_MODEL_NAME,
)
logger = logging.getLogger(__name__)

_USE_CASES = {"general", "ontology", "ner"}
_LEGACY_KISSKI_API_KEY_ENV = "OPENAI_API_KEY_KISSKI"
_LEGACY_KISSKI_BASE_URL_ENV = "OPENAI_BASE_URL_KISSKI"
ONTOLOGY_TEST_MODEL_NAME = "test"


def _build_local_model_entry(model_name: str) -> dict[str, Any]:
    """Describe the model configured on a local OpenAI-compatible endpoint.

    :param model_name: Provider model identifier exposed by the local server.
    :return: Static capability metadata for catalog validation and provenance.
    """
    return {
        "input_name": model_name,
        "display_name": model_name,
        "provider": "kisski",
        "provider_model_id": model_name,
        "context_window_tokens": 262144,
        "max_output_tokens": 65536,
        "supports_tools": True,
        "capability_source": "static",
        "generation_params": {
            "temperature": 0.6,
            "top_p": 0.95,
            "frequency_penalty": 0.0,
            "presence_penalty": 0.0,
            "max_tokens": 20000,
            "extra_body": {"min_p": 0.0, "top_k": 20},
        },
        "is_available": True,
    }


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
        "generation_params": None,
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


def _local_model_configured() -> bool:
    """Return whether DMW is intentionally routed to a local chat server."""
    model_name = os.getenv("HAIU_MODEL_LLM", "").strip()
    base_url = os.getenv(KISSKI_BASE_URL_ENV, "").lower()
    return bool(
        (
            model_name.startswith("qwen/")
            or model_name in {"qwen3.6-27b", "qwen3.6-35b-a3b"}
        )
        and (
            "127.0.0.1" in base_url
            or "localhost" in base_url
            or "172.20." in base_url
        )
    )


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
    return sorted(selected)


async def _load_available_models() -> tuple[dict[str, set[str]], dict[str, bool]]:
    _ensure_kisski_env_aliases()
    if _local_model_configured():
        # A local OpenAI-compatible server is the complete chat provider for
        # this process. Querying unrelated GTA providers here can block on
        # unavailable cloud APIs before the static local catalog entry is
        # returned.
        return {}, {"openai": False, "google": False, "kisski": False}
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
        model_caps = await get_model_capabilities(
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
            provider_model_id, provider = resolve_model_api(input_name)
        except Exception:
            continue

        if should_exclude_image_models and "image" in provider_model_id.lower():
            continue

        try:
            model_caps = await get_model_capabilities(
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

        if is_available is not True:
            continue

        models.append(
            {
                "input_name": input_name,
                "display_name": input_name,
                "provider": provider,
                "provider_model_id": provider_model_id,
                "context_window_tokens": getattr(
                    model_caps, "context_window_tokens", None
                ),
                "max_output_tokens": getattr(model_caps, "max_output_tokens", None),
                "supports_tools": getattr(model_caps, "supports_tools", None),
                "capability_source": getattr(model_caps, "source", "unknown"),
                "generation_params": (
                    get_kisski_chat_completion_params(input_name)
                    if provider == "kisski"
                    else None
                ),
                "is_available": is_available,
            }
        )

    if normalized_use_case == "ontology":
        models.append(_build_ontology_test_model_entry())

    # Local OpenAI-compatible backends (for example LM Studio) are not listed
    # in GTA's static Kisski model definitions. Include the configured model so
    # DMW preflight validation matches the provider split used at runtime.
    local_model = os.getenv("HAIU_MODEL_LLM", "").strip()
    local_provider_model = os.getenv("LMSTUDIO_MODEL_ID", "").strip()
    local_base_url = os.getenv(KISSKI_BASE_URL_ENV, "").lower()
    if local_model and (
        "127.0.0.1" in local_base_url
        or "localhost" in local_base_url
        or "172.20." in local_base_url
        or local_model.startswith("qwen/")
    ):
        if not any(item["input_name"] == local_model for item in models):
            models.append(_build_local_model_entry(local_model))
        if local_provider_model and not any(
            item["input_name"] == local_provider_model for item in models
        ):
            models.append(_build_local_model_entry(local_provider_model))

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
